"""Public travel-guide pages: district guides, visited map, trip planner, language."""

import json
import math
from collections import OrderedDict

from django.db import OperationalError, ProgrammingError
from django.db.models import Avg, Count
from django.http import Http404, JsonResponse
from django.shortcuts import redirect, render
from django.templatetags.static import static
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.gzip import gzip_page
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
from .route_options import route_options
from .models import (
    CommunityPost,
    District,
    DistrictMark,
    TourSpot,
    TravelMap,
    Trip,
    Upazila,
    UserPrivacySettings,
    UserProfile,
)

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
    """Map guide slug -> list of District ids, matched by English or Bangla name.

    Imported location data can hold the same district more than once (for
    example once in Bangla and once in English), so every matching row counts.
    """
    mapping = {}
    try:
        rows = list(District.objects.values_list("id", "name"))
    except (OperationalError, ProgrammingError):
        return mapping
    for district_id, name in rows:
        guide = find_guide(name)
        if guide:
            mapping.setdefault(guide["slug"], []).append(district_id)
    return mapping


def _dedupe_spots(spots, limit):
    seen, unique = set(), []
    for spot in spots:
        key = spot.name.strip().lower()
        if key in seen:
            continue
        seen.add(key)
        unique.append(spot)
        if len(unique) >= limit:
            break
    return unique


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
    counts = _spot_counts([district_id for ids in db_map.values() for district_id in ids])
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
        ids = db_map.get(guide["slug"], [])
        grouped[guide["division_en"]].append(
            {
                "guide": guide,
                "spot_count": sum(counts.get(district_id, 0) for district_id in ids),
                "visited": any(district_id in visited for district_id in ids),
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


def _origin_choices(exclude=""):
    return sorted((guide for guide in DISTRICT_GUIDES if guide["slug"] != exclude), key=lambda guide: guide["name_en"])


def district_detail(request, slug):
    guide = GUIDES_BY_SLUG.get(slug)
    if guide is None:
        raise Http404("Unknown district")

    district_ids = _db_district_map().get(slug, [])
    spots = []
    upazila_count = 0
    trip_stats = {"total": 0, "avg_cost": 0}
    visited = False
    if district_ids:
        spots = _dedupe_spots(
            TourSpot.objects.filter(upazila__district_id__in=district_ids)
            .select_related("upazila")
            .annotate(total_visits=Count("trips"))
            .order_by("-total_visits", "name")[:180],
            60,
        )
        upazila_count = len(
            {name.strip().lower() for name in Upazila.objects.filter(district_id__in=district_ids).values_list("name", flat=True)}
        )
        stats = Trip.objects.filter(district_id__in=district_ids).aggregate(total=Count("id"), avg_cost=Avg("total_cost"))
        trip_stats = {"total": stats["total"] or 0, "avg_cost": round(float(stats["avg_cost"] or 0))}
        visited = bool(set(district_ids) & _visited_district_ids(request.user))

    community_posts = []
    if district_ids:
        community_posts = list(
            CommunityPost.objects.filter(district_id__in=district_ids, is_hidden=False)
            .select_related("user", "user__profile")
            .annotate(reply_count=Count("comments", distinct=True))
            .order_by("-created_at")[:4]
        )

    road_km, road_hours = estimate_road_travel(guide["distance_from_dhaka_km"])
    route_from = GUIDES_BY_SLUG.get(request.GET.get("from", "")) or GUIDES_BY_SLUG["dhaka"]
    if route_from["slug"] == slug and slug != "dhaka":
        route_from = GUIDES_BY_SLUG["dhaka"]
    nearby = sorted(
        (other for other in DISTRICT_GUIDES if other["slug"] != slug),
        key=lambda other: haversine_km(guide["lat"], guide["lng"], other["lat"], other["lng"]),
    )[:6]

    return render(
        request,
        "guides/district_detail.html",
        {
            "guide": guide,
            "district": bool(district_ids),
            "spots": spots,
            "upazila_count": upazila_count,
            "trip_stats": trip_stats,
            "visited": visited,
            "road_km": road_km,
            "road_hours": road_hours,
            "nearby": nearby,
            "emergency_contacts": EMERGENCY_CONTACTS,
            "routes": route_options(route_from["slug"], slug),
            "route_from": route_from,
            "route_origin_choices": _origin_choices(exclude=slug),
            "route_form_action": reverse("district_detail", args=[slug]),
            "community_posts": community_posts,
            "community_district_id": district_ids[0] if district_ids else "",
        },
    )


MAP_STATUSES = OrderedDict(
    [
        # key: English label, Bangla label, fill colour, travel score
        ("lived", {"label_en": "Lived here", "label_bn": "এখানে থেকেছি", "color": "#0b5d3b", "score": 5}),
        ("stayed", {"label_en": "Stayed overnight", "label_bn": "রাত কাটিয়েছি", "color": "#1f8a4c", "score": 4}),
        ("visited", {"label_en": "Day visit", "label_bn": "ঘুরে এসেছি", "color": "#6cc38f", "score": 3}),
        ("passed", {"label_en": "Passed through", "label_bn": "পথে পড়েছে", "color": "#f0b44c", "score": 1}),
        ("wish", {"label_en": "Want to go", "label_bn": "যেতে চাই", "color": "#7aa7f0", "score": 0}),
    ]
)
BEEN_STATUSES = ("lived", "stayed", "visited", "passed")


def _map_statuses_for_template():
    return [{"key": key, **meta} for key, meta in MAP_STATUSES.items()]


def _user_map_state(user):
    """slug -> status. Districts with a logged trip count as a visit unless marked otherwise."""
    if not user.is_authenticated:
        return {}, set()
    state = {}
    db_map = _db_district_map()
    visited_ids = _visited_district_ids(user)
    from_trips = set()
    for slug, ids in db_map.items():
        if any(district_id in visited_ids for district_id in ids):
            state[slug] = "visited"
            from_trips.add(slug)
    try:
        for slug, status in DistrictMark.objects.filter(user=user).values_list("district_slug", "status"):
            if slug in GUIDES_BY_SLUG and status in MAP_STATUSES:
                state[slug] = status
    except (OperationalError, ProgrammingError):
        pass
    return state, from_trips


def _map_summary(state):
    counts = {key: 0 for key in MAP_STATUSES}
    for status in state.values():
        counts[status] = counts.get(status, 0) + 1
    been = {slug for slug, status in state.items() if status in BEEN_STATUSES}
    division_progress = OrderedDict(
        (name, {"name_en": name, "name_bn": bn, "total": 0, "visited": 0}) for name, bn in sorted(DIVISIONS.items())
    )
    for guide in DISTRICT_GUIDES:
        row = division_progress[guide["division_en"]]
        row["total"] += 1
        row["visited"] += int(guide["slug"] in been)
    divisions_list = list(division_progress.values())
    for row in divisions_list:
        row["percent"] = round(100 * row["visited"] / row["total"]) if row["total"] else 0
    total = len(DISTRICT_GUIDES)
    return {
        "status_counts": counts,
        "visited_count": len(been),
        "wish_count": counts.get("wish", 0),
        "travel_score": sum(MAP_STATUSES[status]["score"] for status in state.values()),
        "total_districts": total,
        "visited_percent": round(100 * len(been) / total) if total else 0,
        "division_progress": divisions_list,
        "divisions_touched": sum(1 for row in divisions_list if row["visited"]),
        "total_divisions": len(DIVISIONS),
    }


def _district_names():
    return {guide["slug"]: [guide["name_en"], guide["name_bn"]] for guide in DISTRICT_GUIDES}


def _get_travel_map(user, create=False):
    try:
        if create:
            return TravelMap.objects.get_or_create(user=user)[0]
        return TravelMap.objects.filter(user=user).first()
    except (OperationalError, ProgrammingError):
        return None


def my_bangladesh(request):
    state, from_trips = _user_map_state(request.user)
    summary = _map_summary(state)
    points = [
        {
            "slug": guide["slug"],
            "name_en": guide["name_en"],
            "name_bn": guide["name_bn"],
            "visited": state.get(guide["slug"]) in BEEN_STATUSES,
            "status": state.get(guide["slug"], ""),
        }
        for guide in DISTRICT_GUIDES
    ]
    travel_map = _get_travel_map(request.user) if request.user.is_authenticated else None
    share_url = ""
    if travel_map and travel_map.is_public:
        share_url = request.build_absolute_uri(reverse("shared_map", args=[travel_map.share_code]))
    return render(
        request,
        "guides/my_bangladesh.html",
        {
            **summary,
            "map_points": points,
            "map_config": {
                "editable": True,
                "saveUrl": reverse("my_map_marks") if request.user.is_authenticated else "",
                "state": state,
                "fromTrips": sorted(from_trips),
                "names": _district_names(),
                "statuses": {key: {"en": m["label_en"], "bn": m["label_bn"], "color": m["color"], "score": m["score"]} for key, m in MAP_STATUSES.items()},
                "shapes": static("data/bd-districts.json"),
            },
            "map_statuses": _map_statuses_for_template(),
            "travel_map": travel_map,
            "share_url": share_url,
        },
    )


MAX_MARKS_PER_REQUEST = 64


@require_POST
def my_map_marks(request):
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login_required"}, status=401)
    try:
        payload = json.loads(request.body or b"{}")
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False, "error": "invalid_json"}, status=400)
    marks = payload.get("marks") if isinstance(payload, dict) else None
    if not isinstance(marks, dict) or len(marks) > MAX_MARKS_PER_REQUEST:
        return JsonResponse({"ok": False, "error": "invalid_marks"}, status=400)
    for slug, status in marks.items():
        if slug not in GUIDES_BY_SLUG or (status and status not in MAP_STATUSES):
            return JsonResponse({"ok": False, "error": "invalid_marks"}, status=400)
    for slug, status in marks.items():
        if status:
            DistrictMark.objects.update_or_create(user=request.user, district_slug=slug, defaults={"status": status})
        else:
            DistrictMark.objects.filter(user=request.user, district_slug=slug).delete()
    state, from_trips = _user_map_state(request.user)
    summary = _map_summary(state)
    return JsonResponse(
        {
            "ok": True,
            "state": state,
            "fromTrips": sorted(from_trips),
            "visited_count": summary["visited_count"],
            "travel_score": summary["travel_score"],
        }
    )


@require_POST
def my_map_share(request):
    if not request.user.is_authenticated:
        return JsonResponse({"ok": False, "error": "login_required"}, status=401)
    travel_map = _get_travel_map(request.user, create=True)
    travel_map.is_public = request.POST.get("is_public") == "1"
    travel_map.title = (request.POST.get("title") or "").strip()[:80]
    travel_map.save(update_fields=["is_public", "title", "updated_at"])
    url = request.build_absolute_uri(reverse("shared_map", args=[travel_map.share_code]))
    return JsonResponse({"ok": True, "is_public": travel_map.is_public, "share_url": url if travel_map.is_public else ""})


def shared_map(request, code):
    travel_map = TravelMap.objects.filter(share_code=code, is_public=True).select_related("user").first()
    if travel_map is None:
        raise Http404("Map not found")
    state, _ = _user_map_state(travel_map.user)
    summary = _map_summary(state)
    return render(
        request,
        "guides/shared_map.html",
        {
            **summary,
            "travel_map": travel_map,
            "map_config": {
                "editable": False,
                "saveUrl": "",
                "state": state,
                "fromTrips": [],
                "names": _district_names(),
                "statuses": {key: {"en": m["label_en"], "bn": m["label_bn"], "color": m["color"], "score": m["score"]} for key, m in MAP_STATUSES.items()},
                "shapes": static("data/bd-districts.json"),
                "title": travel_map.title,
            },
            "map_statuses": _map_statuses_for_template(),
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
            district_ids = db_map.get(slug, [])
            if not district_ids:
                spots_by_slug[slug] = []
                continue
            spots_by_slug[slug] = _dedupe_spots(
                TourSpot.objects.filter(upazila__district_id__in=district_ids)
                .annotate(total_visits=Count("trips"))
                .order_by("-total_visits", "name")[:36],
                12,
            )
            stats = Trip.objects.filter(district_id__in=district_ids).aggregate(total=Count("id"), avg_cost=Avg("total_cost"))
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
        if plan["ordered"]:
            plan["first_leg_routes"] = route_options(start["slug"], plan["ordered"][0]["slug"])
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


# ---------- Spot map ----------
SPOT_GROUPS = OrderedDict(
    [
        ("nature", {"label_en": "Nature", "label_bn": "প্রকৃতি", "icon": "bi-tree", "color": "#1f8a4c"}),
        ("water", {"label_en": "Beach and water", "label_bn": "সৈকত ও জলাশয়", "icon": "bi-water", "color": "#2b7bd6"}),
        ("history", {"label_en": "History", "label_bn": "ইতিহাস", "icon": "bi-bank", "color": "#b5651d"}),
        ("culture", {"label_en": "Culture and faith", "label_bn": "সংস্কৃতি ও ধর্ম", "icon": "bi-building", "color": "#8e44ad"}),
        ("stay", {"label_en": "Hotels and stays", "label_bn": "হোটেল ও থাকার জায়গা", "icon": "bi-house", "color": "#c98a12"}),
        ("leisure", {"label_en": "Parks and leisure", "label_bn": "পার্ক ও বিনোদন", "icon": "bi-balloon", "color": "#d6336c"}),
        ("other", {"label_en": "Other places", "label_bn": "অন্যান্য", "icon": "bi-geo-alt", "color": "#5b6b60"}),
    ]
)

_GROUP_KEYWORDS = [
    ("water", ("beach", "water", "lake", "river", "bay", "coast", "waterfall", "haor", "spring", "wetland", "সৈকত", "বিচ", "লেক", "নদী", "ঝর্ণা", "জলপ্রপাত", "হাওর", "দ্বীপ")),
    ("history", ("historic", "ruins", "monument", "memorial", "fort", "castle", "archaeolog", "palace", "manor", "tomb", "কেল্লা", "দুর্গ", "প্রাসাদ", "জমিদার", "মঞ্জিল", "রাজবাড়ি", "বিহার", "স্মৃতি", "ধ্বংসাবশেষ")),
    ("culture", ("museum", "gallery", "artwork", "worship", "mosque", "temple", "church", "shrine", "mazar", "মসজিদ", "মন্দির", "জাদুঘর", "মাজার", "গির্জা")),
    ("leisure", ("park", "garden", "zoo", "theme", "picnic", "resort", "amusement", "playground", "পার্ক", "উদ্যান", "চিড়িয়াখানা", "রিসোর্ট")),
    ("nature", ("natural", "peak", "hill", "wood", "forest", "tea", "cave", "viewpoint", "valley", "পাহাড়", "বন", "চা বাগান", "গুহা", "টিলা", "ভ্যালি", "জাতীয় উদ্যান")),
]


_CATEGORY_GROUPS = {
    "hotel": "stay", "hostel": "stay", "guest_house": "stay", "motel": "stay", "apartment": "stay",
    "chalet": "stay", "camp_site": "stay", "camp_pitch": "stay", "caravan_site": "stay", "alpine_hut": "stay",
    "garden": "leisure", "park": "leisure", "theme_park": "leisure", "zoo": "leisure", "aquarium": "leisure",
    "water_park": "leisure", "picnic_site": "leisure", "dog_park": "leisure",
    "monument": "history", "memorial": "history", "archaeological_site": "history", "castle": "history",
    "ruins": "history", "fort": "history",
    "museum": "culture", "artwork": "culture", "gallery": "culture",
    "beach": "water", "bay": "water", "waterfall": "water",
    "nature_reserve": "nature", "peak": "nature", "viewpoint": "nature", "cliff": "nature",
}


def spot_group(category, name=""):
    mapped = _CATEGORY_GROUPS.get((category or "").strip().lower())
    if mapped:
        return mapped
    text = f"{category} {name}".lower()
    for key, words in _GROUP_KEYWORDS:
        if any(word in text for word in words):
            return key
    return "other"


def _normalize_spot_name(name):
    return " ".join((name or "").lower().split())


@gzip_page
def spot_map_data(request):
    """Compact list of tour spots for the spot map, merged across duplicate districts."""
    db_map = _db_district_map()
    slug_by_district = {district_id: slug for slug, ids in db_map.items() for district_id in ids}
    mine = set()
    if request.user.is_authenticated:
        mine = set(Trip.objects.filter(user=request.user).values_list("spot_id", flat=True))
    rows = (
        TourSpot.objects.values("id", "name", "category", "latitude", "longitude", "upazila__district_id", "upazila__name")
        .annotate(visits=Count("trips"))
        .order_by("name", "id")
    )
    merged = OrderedDict()
    for row in rows:
        slug = slug_by_district.get(row["upazila__district_id"])
        if not slug:
            continue
        key = (slug, _normalize_spot_name(row["name"]))
        lat = round(float(row["latitude"]), 4) if row["latitude"] is not None else None
        lng = round(float(row["longitude"]), 4) if row["longitude"] is not None else None
        if lat is not None and not (20.3 <= lat <= 26.8 and 87.8 <= lng <= 92.8):
            lat = lng = None
        entry = merged.get(key)
        if entry is None:
            merged[key] = [
                row["id"],
                row["name"],
                slug,
                lat,
                lng,
                row["visits"],
                int(row["id"] in mine),
                spot_group(row["category"], row["name"]),
                row["upazila__name"] or "",
            ]
            continue
        entry[5] += row["visits"]
        entry[6] = int(entry[6] or row["id"] in mine)
        if entry[3] is None and lat is not None:
            entry[3], entry[4] = lat, lng
    response = JsonResponse(
        {"spots": list(merged.values())},
        json_dumps_params={"ensure_ascii": False, "separators": (",", ":")},
    )
    response["Cache-Control"] = "private, max-age=120" if request.user.is_authenticated else "public, max-age=600"
    return response


def spot_map(request):
    return render(
        request,
        "trips/map.html",
        {
            "spot_groups": [{"key": key, **meta} for key, meta in SPOT_GROUPS.items()],
            "spot_map_config": {
                "dataUrl": reverse("spot_map_data"),
                "shapes": static("data/bd-districts.json"),
                "names": _district_names(),
                "divisions": {guide["slug"]: guide["division_en"] for guide in DISTRICT_GUIDES},
                "groups": {key: {"en": meta["label_en"], "bn": meta["label_bn"], "color": meta["color"]} for key, meta in SPOT_GROUPS.items()},
                "loggedIn": request.user.is_authenticated,
            },
        },
    )


# ---- Spot cost finder (trip planner) ---------------------------------------

SPOT_FINDER_LIMIT = 40


def _twin_spot_ids(spot, district_ids):
    """Ids of the same spot stored again under a duplicate district row."""
    key = _normalize_spot_name(spot.name)
    rows = TourSpot.objects.filter(upazila__district_id__in=district_ids).values_list("id", "name")
    return [spot_id for spot_id, name in rows if _normalize_spot_name(name) == key] or [spot.id]


def planner_spot_search(request):
    """Search all tour spots by name, optionally inside one district guide."""
    term = (request.GET.get("q") or "").strip()[:60]
    slug = request.GET.get("district") or ""
    db_map = _db_district_map()
    if slug and slug not in db_map:
        return JsonResponse({"results": []})
    if len(term) < 2 and not slug:
        return JsonResponse({"results": [], "detail": "Type at least 2 letters or pick a district."})
    slug_by_district = {district_id: key for key, ids in db_map.items() for district_id in ids}
    spots = TourSpot.objects.all()
    if slug:
        spots = spots.filter(upazila__district_id__in=db_map[slug])
    if term:
        spots = spots.filter(name__icontains=term)
    rows = (
        spots.values("id", "name", "category", "upazila_id", "upazila__name", "upazila__district_id", "upazila__district__division_id")
        .annotate(visits=Count("trips"))
        .order_by("-visits", "name")[: SPOT_FINDER_LIMIT * 3]
    )
    results, seen = [], {}
    for row in rows:
        guide_slug = slug_by_district.get(row["upazila__district_id"])
        guide = GUIDES_BY_SLUG.get(guide_slug)
        key = (guide_slug, _normalize_spot_name(row["name"]))
        if key in seen:
            seen[key]["visits"] += row["visits"]
            continue
        if len(results) >= SPOT_FINDER_LIMIT:
            continue
        entry = {
            "id": row["id"],
            "name": row["name"],
            "upazila": row["upazila__name"] or "",
            "upazila_id": row["upazila_id"],
            "district_id": row["upazila__district_id"],
            "division_id": row["upazila__district__division_id"],
            "district_en": guide["name_en"] if guide else "",
            "district_bn": guide["name_bn"] if guide else "",
            "visits": row["visits"],
        }
        seen[key] = entry
        results.append(entry)
    return JsonResponse({"results": results}, json_dumps_params={"ensure_ascii": False})


def _visitor_label(trip, public_ids):
    if trip.user_id in public_ids:
        profile = getattr(trip.user, "profile", None)
        return (getattr(profile, "full_name", "") or trip.user.username).strip()
    return ""


def planner_spot_detail(request, spot_id):
    """Plan cost estimate plus real visit history for one spot."""
    try:
        spot = TourSpot.objects.select_related("upazila__district").get(id=spot_id)
    except TourSpot.DoesNotExist:
        raise Http404("Spot not found")
    guide = find_guide(spot.upazila.district.name)
    start = GUIDES_BY_SLUG.get(request.GET.get("from", "dhaka")) or GUIDES_BY_SLUG["dhaka"]
    days = _bounded_int(request.GET.get("days"), 2, 1, MAX_PLANNER_DAYS)
    travelers = _bounded_int(request.GET.get("travelers"), 2, 1, MAX_PLANNER_TRAVELERS)
    style_key = request.GET.get("style", "standard")
    if style_key not in TRAVEL_STYLES:
        style_key = "standard"

    district_ids = _db_district_map().get(guide["slug"], [spot.upazila.district_id]) if guide else [spot.upazila.district_id]
    spot_ids = _twin_spot_ids(spot, district_ids)
    trips = Trip.objects.filter(spot_id__in=spot_ids).select_related("user", "user__profile")
    stats = trips.aggregate(
        total=Count("id"),
        visitors=Count("user", distinct=True),
        avg_cost=Avg("total_cost"),
        avg_transport=Avg("transport_cost"),
        avg_hotel=Avg("hotel_cost"),
        avg_food=Avg("food_cost"),
        avg_ticket=Avg("ticket_cost"),
    )
    recent = list(trips.order_by("-from_date", "-created_at")[:5])
    public_ids = set(
        UserPrivacySettings.objects.filter(user_id__in={t.user_id for t in recent}, trip_visibility="public").values_list(
            "user_id", flat=True
        )
    )
    history = []
    for trip in recent:
        nights = (trip.to_date - trip.from_date).days if trip.to_date else 0
        history.append(
            {
                "visitor": _visitor_label(trip, public_ids),
                "date": trip.from_date.isoformat(),
                "days": max(1, nights + 1),
                "hotel": trip.hotel_name or "",
                "source": trip.trip_source,
                "agency": trip.agency_name if trip.trip_source == "agency" else "",
                "cost": round(float(trip.total_cost)),
            }
        )

    estimate = None
    plan_url = reverse("trip_planner")
    if guide:
        plan = build_trip_plan(start, [guide], days, travelers, style_key, {guide["slug"]: [spot]})
        estimate = plan["budget"]
        plan_url = (
            f"{plan_url}?from={start['slug']}&to={guide['slug']}&days={days}&travelers={travelers}&style={style_key}"
        )

    def money(value):
        return round(float(value)) if value is not None else None

    return JsonResponse(
        {
            "spot": {
                "id": spot.id,
                "name": spot.name,
                "category": spot.category,
                "upazila": spot.upazila.name,
                "district_en": guide["name_en"] if guide else spot.upazila.district.name,
                "district_bn": guide["name_bn"] if guide else spot.upazila.district.name,
                "guide_url": reverse("district_detail", args=[guide["slug"]]) if guide else "",
            },
            "settings": {"from_en": start["name_en"], "from_bn": start["name_bn"], "days": days, "travelers": travelers, "style": style_key},
            "estimate": estimate,
            "plan_url": plan_url,
            "stats": {
                "visits": stats["total"] or 0,
                "visitors": stats["visitors"] or 0,
                "avg_cost": money(stats["avg_cost"]),
                "avg_transport": money(stats["avg_transport"]),
                "avg_hotel": money(stats["avg_hotel"]),
                "avg_food": money(stats["avg_food"]),
                "avg_ticket": money(stats["avg_ticket"]),
                "last_visit": history[0]["date"] if history else None,
            },
            "recent": history,
        },
        json_dumps_params={"ensure_ascii": False},
    )


def spot_cost_finder(request):
    """Trip planner tab: pick any spot, see the plan cost and the latest visits."""
    start_slug = request.GET.get("from", "dhaka")
    start = GUIDES_BY_SLUG.get(start_slug) or GUIDES_BY_SLUG["dhaka"]
    style_key = request.GET.get("style", "standard")
    if style_key not in TRAVEL_STYLES:
        style_key = "standard"
    return render(
        request,
        "guides/spot_cost.html",
        {
            "all_guides": sorted(DISTRICT_GUIDES, key=lambda g: g["name_en"]),
            "start": start,
            "days": _bounded_int(request.GET.get("days"), 2, 1, MAX_PLANNER_DAYS),
            "travelers": _bounded_int(request.GET.get("travelers"), 2, 1, MAX_PLANNER_TRAVELERS),
            "style_key": style_key,
            "styles": TRAVEL_STYLES,
            "max_days": MAX_PLANNER_DAYS,
            "max_travelers": MAX_PLANNER_TRAVELERS,
        },
    )
