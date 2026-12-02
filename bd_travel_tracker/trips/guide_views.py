"""Public travel-guide pages: district guides, visited map, trip planner, language."""

import math
from collections import OrderedDict

from django.db import OperationalError, ProgrammingError
from django.db.models import Avg, Count
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .context_processors import LANGUAGE_SESSION_KEY, SUPPORTED_LANGUAGES
from .guide_data import (
    DISTRICT_GUIDES,
    DIVISIONS,
    GUIDES_BY_SLUG,
    estimate_road_travel,
    find_guide,
    haversine_km,
)
from .models import District, TourSpot, Trip, UserProfile

EMERGENCY_CONTACTS = [
    ("999", "National emergency (police, fire, ambulance)", "জাতীয় জরুরি সেবা (পুলিশ, ফায়ার সার্ভিস, অ্যাম্বুলেন্স)"),
    ("333", "Government information and services", "সরকারি তথ্য ও সেবা"),
    ("16263", "Health advice (Shastho Batayon)", "স্বাস্থ্য পরামর্শ (স্বাস্থ্য বাতায়ন)"),
]

TRAVEL_STYLES = OrderedDict(
    [
        # per km bus/train, hotel per room-night, food per day, local transport + tickets per day
        ("budget", {"label_en": "Budget", "label_bn": "সাশ্রয়ী", "per_km": 2.5, "room": 1200, "food": 500, "local": 400}),
        ("standard", {"label_en": "Standard", "label_bn": "মাঝারি", "per_km": 3.5, "room": 2500, "food": 900, "local": 700}),
        ("comfort", {"label_en": "Comfort", "label_bn": "আরামদায়ক", "per_km": 6.0, "room": 5000, "food": 1600, "local": 1200}),
    ]
)

MAX_PLANNER_DESTINATIONS = 5
MAX_PLANNER_DAYS = 14
MAX_PLANNER_TRAVELERS = 20


def _db_district_map():
    """Map guide slug -> District row, matched by English or Bangla name."""
    mapping = {}
    try:
        districts = list(District.objects.select_related("division"))
    except (OperationalError, ProgrammingError):
        return mapping
    for district in districts:
        guide = find_guide(district.name)
        if guide and guide["slug"] not in mapping:
            mapping[guide["slug"]] = district
    return mapping


def _spot_counts(district_ids):
    if not district_ids:
        return {}
    try:
        rows = (
            TourSpot.objects.filter(upazila__district_id__in=district_ids)
            .values("upazila__district_id")
            .annotate(total=Count("id"))
        )
        return {row["upazila__district_id"]: row["total"] for row in rows}
    except (OperationalError, ProgrammingError):
        return {}


def _visited_district_ids(user):
    if not user.is_authenticated:
        return set()
    return set(Trip.objects.filter(user=user).values_list("district_id", flat=True))


def districts(request):
    query = request.GET.get("q", "").strip()
    selected_division = request.GET.get("division", "").strip()
    if selected_division not in DIVISIONS:
        selected_division = ""

    db_map = _db_district_map()
    counts = _spot_counts([district.id for district in db_map.values()])
    visited = _visited_district_ids(request.user)

    grouped = OrderedDict((name, []) for name in sorted(DIVISIONS))
    total_shown = 0
    for guide in DISTRICT_GUIDES:
        if selected_division and guide["division_en"] != selected_division:
            continue
        if query:
            haystack = " ".join(
                [guide["name_en"], guide["name_bn"], guide["division_en"], guide["division_bn"], guide["food_en"], guide["food_bn"]]
            ).lower()
            if query.lower() not in haystack:
                continue
        district = db_map.get(guide["slug"])
        grouped[guide["division_en"]].append(
            {
                "guide": guide,
                "spot_count": counts.get(district.id, 0) if district else 0,
                "visited": bool(district and district.id in visited),
            }
        )
        total_shown += 1

    division_groups = [
        {"name_en": name, "name_bn": DIVISIONS[name], "rows": rows}
        for name, rows in grouped.items()
        if rows
    ]
    return render(
        request,
        "guides/districts.html",
        {
            "division_groups": division_groups,
            "division_choices": [(name, DIVISIONS[name]) for name in sorted(DIVISIONS)],
            "selected_division": selected_division,
            "query": query,
            "total_shown": total_shown,
            "total_districts": len(DISTRICT_GUIDES),
        },
    )


def district_detail(request, slug):
    guide = GUIDES_BY_SLUG.get(slug)
    if guide is None:
        raise Http404("Unknown district")

    db_map = _db_district_map()
    district = db_map.get(slug)
    spots = []
    upazila_count = 0
    trip_stats = {"total": 0, "avg_cost": 0}
    visited = False
    if district is not None:
        spots = list(
            TourSpot.objects.filter(upazila__district=district)
            .select_related("upazila")
            .annotate(total_visits=Count("trips"))
            .order_by("-total_visits", "name")[:60]
        )
        upazila_count = district.upazilas.count()
        stats = Trip.objects.filter(district=district).aggregate(total=Count("id"), avg_cost=Avg("total_cost"))
        trip_stats = {"total": stats["total"] or 0, "avg_cost": round(float(stats["avg_cost"] or 0))}
        visited = district.id in _visited_district_ids(request.user)

    road_km, road_hours = estimate_road_travel(guide["distance_from_dhaka_km"])
    nearby = sorted(
        (other for other in DISTRICT_GUIDES if other["slug"] != slug),
        key=lambda other: haversine_km(guide["lat"], guide["lng"], other["lat"], other["lng"]),
    )[:6]

    return render(
        request,
        "guides/district_detail.html",
        {
            "guide": guide,
            "district": district,
            "spots": spots,
            "upazila_count": upazila_count,
            "trip_stats": trip_stats,
            "visited": visited,
            "road_km": road_km,
            "road_hours": road_hours,
            "nearby": nearby,
            "emergency_contacts": EMERGENCY_CONTACTS,
        },
    )


def my_bangladesh(request):
    db_map = _db_district_map()
    visited_ids = _visited_district_ids(request.user)

    points = []
    division_progress = OrderedDict(
        (name, {"name_en": name, "name_bn": bn, "total": 0, "visited": 0}) for name, bn in sorted(DIVISIONS.items())
    )
    visited_count = 0
    for guide in DISTRICT_GUIDES:
        district = db_map.get(guide["slug"])
        is_visited = bool(district and district.id in visited_ids)
        visited_count += int(is_visited)
        progress = division_progress[guide["division_en"]]
        progress["total"] += 1
        progress["visited"] += int(is_visited)
        points.append(
            {
                "slug": guide["slug"],
                "name_en": guide["name_en"],
                "name_bn": guide["name_bn"],
                "lat": guide["lat"],
                "lng": guide["lng"],
                "visited": is_visited,
            }
        )

    divisions_list = list(division_progress.values())
    for row in divisions_list:
        row["percent"] = round(100 * row["visited"] / row["total"]) if row["total"] else 0
    divisions_touched = sum(1 for row in divisions_list if row["visited"])
    total = len(DISTRICT_GUIDES)

    return render(
        request,
        "guides/my_bangladesh.html",
        {
            "map_points": points,
            "division_progress": divisions_list,
            "visited_count": visited_count,
            "total_districts": total,
            "visited_percent": round(100 * visited_count / total) if total else 0,
            "divisions_touched": divisions_touched,
            "total_divisions": len(DIVISIONS),
        },
    )


def _bounded_int(raw, default, low, high):
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


def _order_destinations(start, destinations):
    """Greedy nearest-neighbour ordering starting from the start district."""
    remaining = list(destinations)
    ordered = []
    current = start
    while remaining:
        nxt = min(remaining, key=lambda g: haversine_km(current["lat"], current["lng"], g["lat"], g["lng"]))
        ordered.append(nxt)
        remaining.remove(nxt)
        current = nxt
    return ordered


def build_trip_plan(start, destinations, days, travelers, style_key, spots_by_slug):
    """Return a day-by-day plan and a per-person budget estimate."""
    style = TRAVEL_STYLES[style_key]
    warnings = []

    ordered = _order_destinations(start, destinations)
    if len(ordered) > days:
        warnings.append(
            (
                f"{days} day(s) is too short for {len(ordered)} districts, so the plan keeps the first {days}.",
                f"{days} দিনে {len(ordered)}টি জেলা ঘোরা কঠিন, তাই প্রথম {days}টি রাখা হয়েছে।",
            )
        )
        ordered = ordered[:days]

    # Legs: start -> d1 -> ... -> dn -> start
    stops = [start, *ordered, start]
    legs = []
    total_road_km = 0
    for origin, target in zip(stops, stops[1:]):
        straight = haversine_km(origin["lat"], origin["lng"], target["lat"], target["lng"])
        road_km, hours = estimate_road_travel(straight)
        total_road_km += road_km
        legs.append({"from": origin, "to": target, "road_km": road_km, "hours": hours})

    # Split the days across destinations, giving extra days to places with more spots.
    allocation = [1] * len(ordered)
    extra = days - len(ordered)
    weights = [max(1, len(spots_by_slug.get(g["slug"], []))) for g in ordered]
    while extra > 0 and ordered:
        index = max(range(len(ordered)), key=lambda i: weights[i] / allocation[i])
        allocation[index] += 1
        extra -= 1

    plan_days = []
    day_number = 1
    for index, guide in enumerate(ordered):
        spots = list(spots_by_slug.get(guide["slug"], []))
        arrive_leg = legs[index]
        for local_day in range(allocation[index]):
            day = {"number": day_number, "guide": guide, "travel": None, "spots": [], "return_leg": None}
            capacity = 3
            if local_day == 0 and arrive_leg["road_km"] > 0:
                day["travel"] = arrive_leg
                capacity = 1 if arrive_leg["hours"] >= 5 else 2
            day["spots"], spots = spots[:capacity], spots[capacity:]
            plan_days.append(day)
            day_number += 1
    if plan_days:
        plan_days[-1]["return_leg"] = legs[-1]

    nights = max(0, days - 1)
    rooms = math.ceil(travelers / 2)
    hotel_per_person = round(rooms * style["room"] * nights / travelers)
    transport_per_person = round(total_road_km * style["per_km"])
    food_per_person = round(style["food"] * days)
    local_per_person = round(style["local"] * days)
    total_per_person = hotel_per_person + transport_per_person + food_per_person + local_per_person

    budget = {
        "transport": transport_per_person,
        "hotel": hotel_per_person,
        "food": food_per_person,
        "local": local_per_person,
        "per_person": total_per_person,
        "group_total": total_per_person * travelers,
        "nights": nights,
        "rooms": rooms,
        "total_road_km": total_road_km,
    }
    return {"days": plan_days, "legs": legs, "budget": budget, "warnings": warnings, "ordered": ordered}


def trip_planner(request):
    start_slug = request.GET.get("from", "dhaka")
    start = GUIDES_BY_SLUG.get(start_slug) or GUIDES_BY_SLUG["dhaka"]
    selected_slugs = []
    for slug in request.GET.getlist("to"):
        if slug in GUIDES_BY_SLUG and slug not in selected_slugs and slug != start["slug"]:
            selected_slugs.append(slug)
    too_many = len(selected_slugs) > MAX_PLANNER_DESTINATIONS
    selected_slugs = selected_slugs[:MAX_PLANNER_DESTINATIONS]
    days = _bounded_int(request.GET.get("days"), 3, 1, MAX_PLANNER_DAYS)
    travelers = _bounded_int(request.GET.get("travelers"), 2, 1, MAX_PLANNER_TRAVELERS)
    style_key = request.GET.get("style", "standard")
    if style_key not in TRAVEL_STYLES:
        style_key = "standard"

    plan = None
    community = []
    if selected_slugs:
        db_map = _db_district_map()
        spots_by_slug = {}
        for slug in selected_slugs:
            district = db_map.get(slug)
            if district is None:
                spots_by_slug[slug] = []
                continue
            spots_by_slug[slug] = list(
                TourSpot.objects.filter(upazila__district=district)
                .annotate(total_visits=Count("trips"))
                .order_by("-total_visits", "name")[:12]
            )
            stats = Trip.objects.filter(district=district).aggregate(total=Count("id"), avg_cost=Avg("total_cost"))
            if stats["total"]:
                community.append(
                    {"guide": GUIDES_BY_SLUG[slug], "trips": stats["total"], "avg_cost": round(float(stats["avg_cost"] or 0))}
                )
        plan = build_trip_plan(
            start,
            [GUIDES_BY_SLUG[slug] for slug in selected_slugs],
            days,
            travelers,
            style_key,
            spots_by_slug,
        )
        if too_many:
            plan["warnings"].append(
                (
                    f"You can plan up to {MAX_PLANNER_DESTINATIONS} districts at a time.",
                    f"একসাথে সর্বোচ্চ {MAX_PLANNER_DESTINATIONS}টি জেলা নিয়ে পরিকল্পনা করা যায়।",
                )
            )

    return render(
        request,
        "guides/trip_planner.html",
        {
            "all_guides": sorted(DISTRICT_GUIDES, key=lambda g: g["name_en"]),
            "start": start,
            "selected_slugs": selected_slugs,
            "days": days,
            "travelers": travelers,
            "style_key": style_key,
            "styles": TRAVEL_STYLES,
            "plan": plan,
            "community": community,
            "max_destinations": MAX_PLANNER_DESTINATIONS,
            "max_days": MAX_PLANNER_DAYS,
            "max_travelers": MAX_PLANNER_TRAVELERS,
        },
    )


@require_POST
def set_language(request, code):
    if code not in SUPPORTED_LANGUAGES:
        raise Http404("Unsupported language")
    request.session[LANGUAGE_SESSION_KEY] = code
    if request.user.is_authenticated:
        UserProfile.objects.filter(user=request.user).update(preferred_language=code)
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}, require_https=request.is_secure()):
        next_url = "/"
    return redirect(next_url)
