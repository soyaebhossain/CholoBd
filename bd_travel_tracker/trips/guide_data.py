"""Static travel-guide facts for the 64 districts of Bangladesh.

The location hierarchy in the database stores district names in Bangla, so each
entry carries the Bangla spelling used by the seed data plus a few aliases. The
facts here are general guidance (approximate coordinates of the district town,
typical best season, notable food) and the guide pages tell travelers to check
fares and rules before they go.
"""

import math
import unicodedata

DHAKA_COORDS = (23.8103, 90.4125)

DIVISIONS = {
    "Barishal": "বরিশাল",
    "Chattogram": "চট্টগ্রাম",
    "Dhaka": "ঢাকা",
    "Khulna": "খুলনা",
    "Mymensingh": "ময়মনসিংহ",
    "Rajshahi": "রাজশাহী",
    "Rangpur": "রংপুর",
    "Sylhet": "সিলেট",
}

SEASONS = {
    "winter": (
        "October to March, when it is dry and cool.",
        "অক্টোবর থেকে মার্চ, তখন আবহাওয়া শুষ্ক ও আরামদায়ক।",
    ),
    "haor": (
        "July to October when the haor is full of water; winter for migratory birds.",
        "জুলাই থেকে অক্টোবর, তখন হাওর পানিতে ভরা; শীতে পরিযায়ী পাখি দেখা যায়।",
    ),
    "sylhet": (
        "June to October for waterfalls and swamp forest; winter for tea gardens.",
        "ঝর্ণা ও জলাবন দেখতে জুন থেকে অক্টোবর; চা বাগানের জন্য শীতকাল।",
    ),
    "hills": (
        "October to February. Monsoon waterfalls are beautiful but trails get slippery.",
        "অক্টোবর থেকে ফেব্রুয়ারি। বর্ষায় ঝর্ণা সুন্দর, তবে পাহাড়ি পথ পিচ্ছিল থাকে।",
    ),
    "mango": (
        "May to July for the mango season; winter for sightseeing.",
        "আমের মৌসুম মে থেকে জুলাই; ঘোরাঘুরির জন্য শীতকাল।",
    ),
    "lychee": (
        "May to June for lychee; winter for sightseeing.",
        "লিচুর জন্য মে থেকে জুন; ঘোরাঘুরির জন্য শীতকাল।",
    ),
    "himalaya": (
        "October to December, when the sky is clear enough to see Kanchenjunga.",
        "অক্টোবর থেকে ডিসেম্বর, আকাশ পরিষ্কার থাকলে কাঞ্চনজঙ্ঘা দেখা যায়।",
    ),
    "sea": (
        "November to February, when the sea is calm.",
        "নভেম্বর থেকে ফেব্রুয়ারি, তখন সমুদ্র শান্ত থাকে।",
    ),
    "sundarbans": (
        "November to February. Forest visits are usually closed from June to August.",
        "নভেম্বর থেকে ফেব্রুয়ারি। জুন থেকে আগস্ট সাধারণত বনে প্রবেশ বন্ধ থাকে।",
    ),
    "guava": (
        "July to September for the floating guava market; winter otherwise.",
        "ভাসমান পেয়ারা বাজারের জন্য জুলাই থেকে সেপ্টেম্বর; অন্যথায় শীতকাল।",
    ),
}

NOTES = {
    "sundarbans": (
        "Entering the Sundarbans needs a Forest Department permit. Most people go with a registered tour operator.",
        "সুন্দরবনে ঢুকতে বন বিভাগের অনুমতি লাগে। বেশিরভাগ মানুষ নিবন্ধিত ট্যুর অপারেটরের সাথে যান।",
    ),
    "hills": (
        "Carry your NID. Some hill routes have checkpoints and areas that may be closed at short notice.",
        "সাথে NID রাখুন। কিছু পাহাড়ি পথে চেকপোস্ট আছে, আর কিছু এলাকা হঠাৎ বন্ধ হতে পারে।",
    ),
    "sea": (
        "Swim only where lifeguards are on duty and follow the beach flags.",
        "শুধু লাইফগার্ড থাকা জায়গায় নামুন এবং বিচের পতাকা সংকেত মেনে চলুন।",
    ),
    "haor": (
        "Boats should carry life jackets. Avoid open water in storms.",
        "নৌকায় লাইফ জ্যাকেট রাখুন। ঝড়ের সময় খোলা পানিতে যাবেন না।",
    ),
}

# slug, English name, Bangla name, division, lat, lng, season key,
# flags (air / launch), note key, famous food (en, bn), extra aliases
_RAW = [
    # Dhaka division
    ("dhaka", "Dhaka", "ঢাকা", "Dhaka", 23.8103, 90.4125, "winter", ("air",), "", ("Old Dhaka biryani and bakarkhani", "পুরান ঢাকার বিরিয়ানি ও বাকরখানি"), ()),
    ("gazipur", "Gazipur", "গাজীপুর", "Dhaka", 24.0023, 90.4203, "winter", (), "", ("Jackfruit", "কাঁঠাল"), ()),
    ("narayanganj", "Narayanganj", "নারায়ণগঞ্জ", "Dhaka", 23.6238, 90.5000, "winter", (), "", ("Jamdani saree (handicraft)", "জামদানি শাড়ি (হস্তশিল্প)"), ()),
    ("narsingdi", "Narsingdi", "নরসিংদী", "Dhaka", 23.9322, 90.7154, "winter", (), "", ("Lotkon fruit", "লটকন"), ()),
    ("manikganj", "Manikganj", "মানিকগঞ্জ", "Dhaka", 23.8617, 90.0003, "winter", (), "", ("Jhitka hazari date-palm molasses", "ঝিটকার হাজারী গুড়"), ()),
    ("munshiganj", "Munshiganj", "মুন্সিগঞ্জ", "Dhaka", 23.5422, 90.5305, "winter", (), "", ("Bhagyakul sweets", "ভাগ্যকুলের মিষ্টি"), ()),
    ("tangail", "Tangail", "টাঙ্গাইল", "Dhaka", 24.2513, 89.9167, "winter", (), "", ("Porabari chomchom and Tangail saree", "পোড়াবাড়ির চমচম ও টাঙ্গাইল শাড়ি"), ()),
    ("kishoreganj", "Kishoreganj", "কিশোরগঞ্জ", "Dhaka", 24.4449, 90.7766, "haor", (), "haor", ("Haor fish", "হাওরের মাছ"), ()),
    ("faridpur", "Faridpur", "ফরিদপুর", "Dhaka", 23.6071, 89.8429, "winter", (), "", ("", ""), ()),
    ("rajbari", "Rajbari", "রাজবাড়ী", "Dhaka", 23.7574, 89.6445, "winter", (), "", ("", ""), ()),
    ("gopalganj", "Gopalganj", "গোপালগঞ্জ", "Dhaka", 23.0050, 89.8266, "winter", (), "", ("", ""), ()),
    ("madaripur", "Madaripur", "মাদারীপুর", "Dhaka", 23.1641, 90.1897, "winter", (), "", ("Date-palm molasses", "খেজুরের গুড়"), ("মাদারিপুর",)),
    ("shariatpur", "Shariatpur", "শরীয়তপুর", "Dhaka", 23.2423, 90.4348, "winter", (), "", ("", ""), ()),
    # Chattogram division
    ("chattogram", "Chattogram", "চট্টগ্রাম", "Chattogram", 22.3569, 91.7832, "winter", ("air",), "", ("Mezban beef and kala bhuna", "মেজবানি মাংস ও কালা ভুনা"), ("Chittagong",)),
    ("coxs-bazar", "Cox's Bazar", "কক্সবাজার", "Chattogram", 21.4272, 92.0058, "sea", ("air",), "sea", ("Seafood and dried fish (shutki)", "সামুদ্রিক মাছ ও শুঁটকি"), ("Coxs Bazar",)),
    ("cumilla", "Cumilla", "কুমিল্লা", "Chattogram", 23.4607, 91.1809, "winter", (), "", ("Rasmalai and khadi cloth", "রসমালাই ও খাদি কাপড়"), ("Comilla",)),
    ("brahmanbaria", "Brahmanbaria", "ব্রাহ্মণবাড়িয়া", "Chattogram", 23.9571, 91.1119, "winter", (), "", ("Chhanamukhi sweet", "ছানামুখী"), ()),
    ("chandpur", "Chandpur", "চাঁদপুর", "Chattogram", 23.2333, 90.6713, "winter", ("launch",), "", ("Hilsa (ilish)", "ইলিশ"), ()),
    ("noakhali", "Noakhali", "নোয়াখালী", "Chattogram", 22.8696, 91.0995, "winter", (), "", ("", ""), ()),
    ("feni", "Feni", "ফেনী", "Chattogram", 23.0159, 91.3976, "winter", (), "", ("", ""), ()),
    ("lakshmipur", "Lakshmipur", "লক্ষ্মীপুর", "Chattogram", 22.9447, 90.8282, "winter", (), "", ("Soybean and betel nut", "সয়াবিন ও সুপারি"), ()),
    ("rangamati", "Rangamati", "রাঙ্গামাটি", "Chattogram", 22.6533, 92.1789, "hills", (), "hills", ("Bamboo chicken", "ব্যাম্বু চিকেন"), ("রাঙামাটি",)),
    ("bandarban", "Bandarban", "বান্দরবান", "Chattogram", 22.1953, 92.2184, "hills", (), "hills", ("Bamboo chicken and hill fruits", "ব্যাম্বু চিকেন ও পাহাড়ি ফল"), ()),
    ("khagrachari", "Khagrachari", "খাগড়াছড়ি", "Chattogram", 23.1193, 91.9847, "hills", (), "hills", ("Hill cuisine", "পাহাড়ি খাবার"), ("Khagrachhari",)),
    # Rajshahi division
    ("rajshahi", "Rajshahi", "রাজশাহী", "Rajshahi", 24.3745, 88.6042, "mango", ("air",), "", ("Mangoes and silk", "আম ও সিল্ক"), ()),
    ("chapainawabganj", "Chapainawabganj", "চাঁপাইনবাবগঞ্জ", "Rajshahi", 24.5965, 88.2776, "mango", (), "", ("Mangoes (Khirsapat, Langra)", "আম (খিরসাপাত, ল্যাংড়া)"), ("Nawabganj", "নওয়াবগঞ্জ", "Chapai Nawabganj")),
    ("naogaon", "Naogaon", "নওগাঁ", "Rajshahi", 24.8065, 88.9395, "winter", (), "", ("Fine rice", "চিকন চাল"), ()),
    ("natore", "Natore", "নাটোর", "Rajshahi", 24.4206, 89.0003, "winter", (), "", ("Kacha golla sweet", "কাঁচাগোল্লা"), ()),
    ("bogura", "Bogura", "বগুড়া", "Rajshahi", 24.8466, 89.3770, "winter", (), "", ("Bogura doi (sweet yogurt)", "বগুড়ার দই"), ("Bogra",)),
    ("joypurhat", "Joypurhat", "জয়পুরহাট", "Rajshahi", 25.0968, 89.0227, "winter", (), "", ("", ""), ()),
    ("pabna", "Pabna", "পাবনা", "Rajshahi", 24.0064, 89.2372, "winter", (), "", ("Ghee", "ঘি"), ()),
    ("sirajganj", "Sirajganj", "সিরাজগঞ্জ", "Rajshahi", 24.4534, 89.7007, "winter", (), "", ("Milk sweets and handloom", "দুধের মিষ্টি ও তাঁত"), ()),
    # Khulna division
    ("khulna", "Khulna", "খুলনা", "Khulna", 22.8456, 89.5403, "sundarbans", (), "sundarbans", ("Chui jhal and golda prawn", "চুই ঝাল ও গলদা চিংড়ি"), ()),
    ("bagerhat", "Bagerhat", "বাগেরহাট", "Khulna", 22.6516, 89.7859, "sundarbans", (), "sundarbans", ("Prawn and coconut", "চিংড়ি ও নারকেল"), ()),
    ("satkhira", "Satkhira", "সাতক্ষীরা", "Khulna", 22.7185, 89.0705, "sundarbans", (), "sundarbans", ("Sandesh and Himsagar mango", "সন্দেশ ও হিমসাগর আম"), ()),
    ("jashore", "Jashore", "যশোর", "Khulna", 23.1664, 89.2081, "winter", ("air",), "", ("Date-palm molasses", "খেজুরের গুড়"), ("Jessore",)),
    ("jhenaidah", "Jhenaidah", "ঝিনাইদহ", "Khulna", 23.5450, 89.1726, "winter", (), "", ("", ""), ()),
    ("magura", "Magura", "মাগুরা", "Khulna", 23.4873, 89.4199, "winter", (), "", ("", ""), ()),
    ("narail", "Narail", "নড়াইল", "Khulna", 23.1725, 89.5127, "winter", (), "", ("", ""), ()),
    ("kushtia", "Kushtia", "কুষ্টিয়া", "Khulna", 23.9013, 89.1205, "winter", (), "", ("Tiler khaja (sesame sweet)", "তিলের খাজা"), ()),
    ("chuadanga", "Chuadanga", "চুয়াডাঙ্গা", "Khulna", 23.6402, 88.8418, "winter", (), "", ("", ""), ()),
    ("meherpur", "Meherpur", "মেহেরপুর", "Khulna", 23.7622, 88.6318, "winter", (), "", ("", ""), ()),
    # Barishal division
    ("barishal", "Barishal", "বরিশাল", "Barishal", 22.7010, 90.3535, "guava", ("air", "launch"), "", ("River fish and amra", "নদীর মাছ ও আমড়া"), ("Barisal",)),
    ("bhola", "Bhola", "ভোলা", "Barishal", 22.6859, 90.6482, "winter", ("launch",), "", ("Buffalo-milk yogurt", "মহিষের দই"), ()),
    ("patuakhali", "Patuakhali", "পটুয়াখালী", "Barishal", 22.3596, 90.3299, "sea", ("launch",), "sea", ("Seafood at Kuakata", "কুয়াকাটার সামুদ্রিক মাছ"), ()),
    ("pirojpur", "Pirojpur", "পিরোজপুর", "Barishal", 22.5841, 89.9720, "guava", ("launch",), "", ("Guava", "পেয়ারা"), ()),
    ("jhalokati", "Jhalokati", "ঝালকাঠি", "Barishal", 22.6406, 90.1987, "guava", ("launch",), "", ("Guava from the floating market", "ভাসমান বাজারের পেয়ারা"), ("Jhalokathi",)),
    ("barguna", "Barguna", "বরগুনা", "Barishal", 22.1591, 90.1262, "sea", ("launch",), "", ("Sea fish", "সামুদ্রিক মাছ"), ()),
    # Sylhet division
    ("sylhet", "Sylhet", "সিলেট", "Sylhet", 24.8949, 91.8687, "sylhet", ("air",), "", ("Satkora curry and tea", "সাতকরা ও চা"), ()),
    ("moulvibazar", "Moulvibazar", "মৌলভীবাজার", "Sylhet", 24.4829, 91.7774, "sylhet", (), "", ("Seven-layer tea at Sreemangal", "শ্রীমঙ্গলের সাত রঙের চা"), ()),
    ("habiganj", "Habiganj", "হবিগঞ্জ", "Sylhet", 24.3749, 91.4155, "sylhet", (), "", ("Tea", "চা"), ()),
    ("sunamganj", "Sunamganj", "সুনামগঞ্জ", "Sylhet", 25.0658, 91.3950, "haor", (), "haor", ("Haor fish", "হাওরের মাছ"), ()),
    # Rangpur division
    ("rangpur", "Rangpur", "রংপুর", "Rangpur", 25.7439, 89.2752, "mango", (), "", ("Haribhanga mango", "হাড়িভাঙ্গা আম"), ()),
    ("dinajpur", "Dinajpur", "দিনাজপুর", "Rangpur", 25.6217, 88.6355, "lychee", (), "", ("Lychee and katari rice", "লিচু ও কাটারিভোগ চাল"), ()),
    ("thakurgaon", "Thakurgaon", "ঠাকুরগাঁও", "Rangpur", 26.0337, 88.4617, "winter", (), "", ("Suryapuri mango", "সূর্যপুরী আম"), ()),
    ("panchagarh", "Panchagarh", "পঞ্চগড়", "Rangpur", 26.3411, 88.5541, "himalaya", (), "", ("Tea from the northern gardens", "উত্তরের বাগানের চা"), ()),
    ("nilphamari", "Nilphamari", "নীলফামারী", "Rangpur", 25.9317, 88.8560, "winter", ("air",), "", ("", ""), ()),
    ("lalmonirhat", "Lalmonirhat", "লালমনিরহাট", "Rangpur", 25.9125, 89.4459, "winter", (), "", ("", ""), ()),
    ("kurigram", "Kurigram", "কুড়িগ্রাম", "Rangpur", 25.8054, 89.6362, "winter", (), "", ("", ""), ()),
    ("gaibandha", "Gaibandha", "গাইবান্ধা", "Rangpur", 25.3287, 89.5280, "winter", (), "", ("Rasmanjari sweet", "রসমঞ্জরী"), ()),
    # Mymensingh division
    ("mymensingh", "Mymensingh", "ময়মনসিংহ", "Mymensingh", 24.7471, 90.4203, "winter", (), "", ("Muktagachha monda", "মুক্তাগাছার মণ্ডা"), ()),
    ("jamalpur", "Jamalpur", "জামালপুর", "Mymensingh", 24.9375, 89.9378, "winter", (), "", ("Nakshi kantha (handicraft)", "নকশিকাঁথা (হস্তশিল্প)"), ()),
    ("sherpur", "Sherpur", "শেরপুর", "Mymensingh", 25.0205, 90.0153, "winter", (), "", ("Tulshimala rice", "তুলসীমালা চাল"), ()),
    ("netrokona", "Netrokona", "নেত্রকোণা", "Mymensingh", 24.8835, 90.7279, "haor", (), "haor", ("Balish misti", "বালিশ মিষ্টি"), ("নেত্রকোনা",)),
]


def _normalize(value):
    value = unicodedata.normalize("NFC", str(value or "")).strip().lower()
    return value.replace("'", "").replace("’", "").replace(" ", "").replace("-", "")


def haversine_km(lat1, lng1, lat2, lng2):
    radius = 6371.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    d_phi = math.radians(lat2 - lat1)
    d_lambda = math.radians(lng2 - lng1)
    a = math.sin(d_phi / 2) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(d_lambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def _build():
    guides = []
    for slug, en, bn, division, lat, lng, season, flags, note, food, aliases in _RAW:
        distance = round(haversine_km(DHAKA_COORDS[0], DHAKA_COORDS[1], lat, lng))
        guides.append(
            {
                "slug": slug,
                "name_en": en,
                "name_bn": bn,
                "division_en": division,
                "division_bn": DIVISIONS[division],
                "lat": lat,
                "lng": lng,
                "season_en": SEASONS[season][0],
                "season_bn": SEASONS[season][1],
                "has_air": "air" in flags,
                "has_launch": "launch" in flags,
                "note_en": NOTES[note][0] if note else "",
                "note_bn": NOTES[note][1] if note else "",
                "food_en": food[0],
                "food_bn": food[1],
                "distance_from_dhaka_km": distance,
                "aliases": {_normalize(name) for name in (en, bn, slug, *aliases)},
            }
        )
    return guides


DISTRICT_GUIDES = _build()
GUIDES_BY_SLUG = {guide["slug"]: guide for guide in DISTRICT_GUIDES}


def find_guide(name):
    """Return the guide entry for a district name in English or Bangla."""
    key = _normalize(name)
    if not key:
        return None
    for guide in DISTRICT_GUIDES:
        if key in guide["aliases"]:
            return guide
    return None


def division_name_variants(division_en):
    return {_normalize(division_en), _normalize(DIVISIONS.get(division_en, ""))}


def estimate_road_travel(distance_km):
    """Rough road distance and hours from a straight-line distance."""
    road_km = round(distance_km * 1.35)
    hours = road_km / 40 if road_km else 0
    return road_km, round(hours * 2) / 2
