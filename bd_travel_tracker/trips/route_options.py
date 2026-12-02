"""Compare ways to travel between two districts: bus, train, launch and flight.

All numbers are rough estimates from distance (fares and times change often),
so pages that show them tell travelers to check before booking.
"""


from .guide_data import GUIDES_BY_SLUG, estimate_road_travel, haversine_km

# District towns with intercity passenger train service.
RAIL_DISTRICTS = {
    "dhaka", "gazipur", "narayanganj", "narsingdi", "tangail", "kishoreganj", "munshiganj", "faridpur", "rajbari",
    "chattogram", "coxs-bazar", "cumilla", "brahmanbaria", "chandpur", "noakhali", "feni",
    "rajshahi", "chapainawabganj", "natore", "bogura", "joypurhat", "pabna", "sirajganj",
    "khulna", "jashore", "narail", "jhenaidah", "kushtia", "chuadanga",
    "sylhet", "moulvibazar", "habiganj",
    "rangpur", "dinajpur", "thakurgaon", "panchagarh", "nilphamari", "lalmonirhat", "kurigram", "gaibandha",
    "mymensingh", "jamalpur", "netrokona",
}

# River launch hubs (overnight launches run between Dhaka Sadarghat and the south).
LAUNCH_HUBS = {"dhaka", "narayanganj"}


def _round_to(value, step):
    return int(step * round(value / step))


def _hours_label(hours):
    hours = max(0.5, round(hours * 2) / 2)
    return hours


def route_options(origin_slug, target_slug):
    """Return a list of travel options between two districts, best tags marked."""
    origin = GUIDES_BY_SLUG.get(origin_slug)
    target = GUIDES_BY_SLUG.get(target_slug)
    if not origin or not target or origin_slug == target_slug:
        return []
    straight = haversine_km(origin["lat"], origin["lng"], target["lat"], target["lng"])
    road_km, road_hours = estimate_road_travel(straight)
    options = []

    options.append(
        {
            "key": "bus",
            "icon": "bi-bus-front",
            "label_en": "Bus (AC or non-AC)",
            "label_bn": "বাস (এসি বা নন-এসি)",
            "hours": road_hours,
            "cost_low": _round_to(road_km * 2.3, 50),
            "cost_high": _round_to(road_km * 4.8, 50),
            "comfort": 2,
            "facilities_en": ["Many departures every day", "Drops you in the district town", "AC coaches have reclining seats"],
            "facilities_bn": ["প্রতিদিন অনেক বাস", "জেলা শহরে নামিয়ে দেয়", "এসি কোচে আরামদায়ক সিট"],
            "watch_en": "Traffic jams can add hours, especially before Eid.",
            "watch_bn": "যানজটে কয়েক ঘণ্টা বেশি লাগতে পারে, বিশেষ করে ঈদের আগে।",
        }
    )

    if origin_slug in RAIL_DISTRICTS and target_slug in RAIL_DISTRICTS:
        rail_km = road_km * 1.08
        options.append(
            {
                "key": "train",
                "icon": "bi-train-front",
                "label_en": "Intercity train",
                "label_bn": "আন্তঃনগর ট্রেন",
                "hours": _hours_label(rail_km / 48 + 0.5),
                "cost_low": _round_to(rail_km * 1.25, 10),
                "cost_high": _round_to(rail_km * 2.9, 10),
                "comfort": 3,
                "facilities_en": ["Toilet and space to walk around", "Food on board", "No traffic jams, safest by road accident record"],
                "facilities_bn": ["টয়লেট ও হাঁটার জায়গা", "ট্রেনে খাবার পাওয়া যায়", "যানজট নেই, তুলনামূলক নিরাপদ"],
                "watch_en": "Tickets sell out fast; buy on the Bangladesh Railway app as soon as booking opens.",
                "watch_bn": "টিকিট দ্রুত শেষ হয়; বুকিং খোলার সঙ্গে সঙ্গে রেলের অ্যাপে কিনুন।",
            }
        )

    launch_pair = (origin_slug in LAUNCH_HUBS and target["has_launch"]) or (target_slug in LAUNCH_HUBS and origin["has_launch"])
    if launch_pair:
        water_km = straight * 1.6
        options.append(
            {
                "key": "launch",
                "icon": "bi-water",
                "label_en": "Overnight launch",
                "label_bn": "রাতের লঞ্চ",
                "hours": _hours_label(water_km / 16),
                "cost_low": 350,
                "cost_high": _round_to(1400 + water_km * 6, 100),
                "comfort": 4,
                "facilities_en": ["Sleep in a cabin and save a hotel night", "Food and tea on board", "River views at sunrise"],
                "facilities_bn": ["কেবিনে ঘুমিয়ে যান, হোটেল খরচ বাঁচে", "লঞ্চে খাবার ও চা", "ভোরে নদীর দৃশ্য"],
                "watch_en": "Check the weather; launches stop in storm warnings.",
                "watch_bn": "আবহাওয়া দেখে নিন; ঝড়ের সংকেতে লঞ্চ বন্ধ থাকে।",
            }
        )

    if origin["has_air"] and target["has_air"] and straight > 120:
        options.append(
            {
                "key": "air",
                "icon": "bi-airplane",
                "label_en": "Domestic flight",
                "label_bn": "অভ্যন্তরীণ ফ্লাইট",
                "hours": _hours_label(straight / 450 + 2.5),
                "cost_low": _round_to(3800 + straight * 6, 100),
                "cost_high": _round_to(7000 + straight * 12, 100),
                "comfort": 5,
                "facilities_en": ["Fastest door to door", "Checked bag usually included", "Airport transfer needed at both ends"],
                "facilities_bn": ["সবচেয়ে দ্রুত", "সাধারণত লাগেজ অন্তর্ভুক্ত", "দুই প্রান্তে এয়ারপোর্ট যাতায়াত লাগে"],
                "watch_en": "Be at the airport 1 hour early; fog can delay winter morning flights.",
                "watch_bn": "১ ঘণ্টা আগে এয়ারপোর্টে যান; শীতের সকালে কুয়াশায় দেরি হতে পারে।",
            }
        )

    if len(options) > 1:
        fastest = min(options, key=lambda option: option["hours"])
        cheapest = min(options, key=lambda option: option["cost_low"])
        comfiest = max(options, key=lambda option: option["comfort"])
        for option in options:
            tags = []
            if option is fastest:
                tags.append(("fastest", "Fastest", "সবচেয়ে দ্রুত"))
            if option is cheapest:
                tags.append(("cheapest", "Lowest cost", "সবচেয়ে কম খরচ"))
            if option is comfiest:
                tags.append(("comfort", "Most comfortable", "সবচেয়ে আরামদায়ক"))
            option["tags"] = tags
    else:
        for option in options:
            option["tags"] = [("only", "Best option", "সেরা উপায়")]

    for option in options:
        option["comfort_range"] = range(option["comfort"])
        option["maps_mode"] = {"bus": "driving", "train": "transit", "launch": "transit", "air": "transit"}[option["key"]]
    return sorted(options, key=lambda option: option["hours"])


def nearby_facilities(spot, candidates, limit=4):
    """Facilities near a spot from other spots with coordinates.

    ``candidates`` is an iterable of (name, category, lat, lng). Returns the
    closest places to stay and other attractions within 15 km.
    """
    if spot.latitude is None or spot.longitude is None:
        return {"stays": [], "attractions": [], "has_location": False}
    lat, lng = float(spot.latitude), float(spot.longitude)
    stays, attractions = [], []
    from .guide_views import spot_group

    for name, category, other_lat, other_lng in candidates:
        if other_lat is None or other_lng is None or name == spot.name:
            continue
        distance = haversine_km(lat, lng, float(other_lat), float(other_lng))
        if distance > 15:
            continue
        row = {"name": name, "km": round(distance, 1), "group": spot_group(category, name)}
        (stays if row["group"] == "stay" else attractions).append(row)
    stays.sort(key=lambda row: row["km"])
    attractions.sort(key=lambda row: row["km"])
    return {"stays": stays[:limit], "attractions": attractions[:limit], "has_location": True, "stay_count": len(stays)}


