import asyncio
import re
from dataclasses import dataclass, replace
import re

from app.schemas.itinerary import (
    Budget,
    BudgetBreakdown,
    Day,
    DayRoute,
    Destination,
    Itinerary,
    Stop,
    Weather,
    validate_itinerary,
)
from app.services.osrm import haversine_km
from app.services.saved_places import filter_saved_places_for_city, wants_saved_places
from app.services.planning.base import (
    PLAN_STEPS,
    NeedsInput,
    PlanRequest,
    PlanResult,
    Planner,
    PlannerError,
    ProgressReporter,
    Ready,
)
from app.services.travel_profile import (
    describe as describe_travel_profile,
    map_interests_to_categories,
    sanitize_why,
)

_DAYS_RE = re.compile(r"\b(\d+)\s*(?:day|days|night|nights)\b", re.IGNORECASE)
_TRAVELERS_RE = re.compile(
    r"\b(\d+)\s*(?:people|persons|adults|friends|travelers|travellers)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class _SamplePlace:
    name: str
    category: str
    lat: float
    lon: float
    cost: float
    notes: str
    place_id: str | None = None
    is_saved: bool = False


@dataclass(frozen=True)
class _SampleCity:
    name: str
    region: str
    lat: float
    lon: float
    weather_summary: str
    temp_min_c: float
    temp_max_c: float
    rain_chance_pct: float
    places: tuple[_SamplePlace, ...]


_CITIES: dict[str, _SampleCity] = {
    "mysuru": _SampleCity(
        name="Mysuru",
        region="Karnataka",
        lat=12.2958,
        lon=76.6394,
        weather_summary="Warm and pleasant",
        temp_min_c=20.0,
        temp_max_c=29.0,
        rain_chance_pct=15.0,
        places=(
            _SamplePlace("Mysuru Palace", "sights", 12.3052, 76.6552, 100.0, "Royal palace courtyard and museum."),
            _SamplePlace("Devaraja Market", "shopping", 12.3110, 76.6527, 300.0, "Historic flower, spice, and fruit bazaar."),
            _SamplePlace("Vinayaka Mylari", "food", 12.3022, 76.6637, 250.0, "Classic butter masala dosa and filter coffee."),
            _SamplePlace("St. Philomena's Cathedral", "sights", 12.3209, 76.6584, 0.0, "Neo-gothic twin-spired church."),
            _SamplePlace("Chamundi Hills Temple", "temples", 12.2724, 76.6730, 50.0, "Hilltop temple overlooking Mysuru."),
            _SamplePlace("Karanji Lake Nature Park", "nature", 12.3016, 76.6741, 50.0, "Quiet lakeside walk and aviary."),
            _SamplePlace("RRR Mysuru", "food", 12.3075, 76.6531, 450.0, "Traditional South Indian thali and local specials."),
            _SamplePlace("Sand Sculpture Museum", "sights", 12.2974, 76.6852, 60.0, "Large themed sand artworks."),
            _SamplePlace("Brindavan Gardens", "nature", 12.4216, 76.5727, 100.0, "Terraced gardens and evening fountains."),
            _SamplePlace("Railway Museum Mysuru", "sights", 12.3168, 76.6433, 50.0, "Vintage locomotives and royal coaches."),
            _SamplePlace("Jaganmohan Palace Art Gallery", "sights", 12.3055, 76.6500, 75.0, "Traditional South Indian paintings."),
            _SamplePlace("Gufha Restaurant", "food", 12.3130, 76.6462, 650.0, "Family-friendly themed dining spot."),
            _SamplePlace("Cauvery Arts Emporium", "shopping", 12.3092, 76.6538, 800.0, "Sandalwood crafts and Mysuru silk."),
            _SamplePlace("Ranganathittu Bird Sanctuary", "nature", 12.4244, 76.6566, 150.0, "Riverboat birdwatching near Srirangapatna."),
            _SamplePlace("Kukkarahalli Lake", "nature", 12.3113, 76.6345, 0.0, "Peaceful lakeside walking path."),
            _SamplePlace("Folklore Museum Mysuru", "sights", 12.3139, 76.6285, 40.0, "Karnataka folk art and puppets."),
            _SamplePlace("Mylari Refreshments", "food", 12.3025, 76.6640, 200.0, "Quick South Indian snacks and coffee."),
            _SamplePlace("Royal Orchid Metropole", "stays", 12.3130, 76.6420, 4200.0, "Heritage stay with central courtyard."),
        ),
    ),
    "goa": _SampleCity(
        name="Goa",
        region="Goa",
        lat=15.2993,
        lon=74.1240,
        weather_summary="Sunny coastal breeze",
        temp_min_c=24.0,
        temp_max_c=32.0,
        rain_chance_pct=10.0,
        places=(
            _SamplePlace("Fort Aguada", "sights", 15.4924, 73.7737, 50.0, "17th-century coastal fort and lighthouse."),
            _SamplePlace("Candolim Beach", "nature", 15.5180, 73.7626, 0.0, "Long sandy shoreline for morning walks."),
            _SamplePlace("Thalassa Greek Taverna", "food", 15.6126, 73.7495, 1100.0, "Coastal Greek dining overlooking the Chapora estuary."),
            _SamplePlace("Basilica of Bom Jesus", "temples", 15.5009, 73.9116, 0.0, "UNESCO World Heritage church in Old Goa."),
            _SamplePlace("Fontainhas Latin Quarter", "sights", 15.4959, 73.8305, 0.0, "Pastel Portuguese-era lanes in Panaji."),
            _SamplePlace("Viva Panjim", "food", 15.4963, 73.8299, 700.0, "Home-style Goan fish curry and vindaloo."),
            _SamplePlace("Anjuna Flea Market", "shopping", 15.5736, 73.7407, 500.0, "Handicrafts, spices, and coastal wear."),
            _SamplePlace("Chapora Fort", "sights", 15.6063, 73.7367, 0.0, "Hilltop sunset view over Vagator."),
            _SamplePlace("Palolem Beach", "nature", 15.0100, 74.0232, 0.0, "Crescent-shaped southern bay."),
            _SamplePlace("Martin's Corner", "food", 15.3027, 73.9154, 900.0, "Popular South Goa seafood kitchen."),
            _SamplePlace("Dudhsagar Plantation", "nature", 15.3982, 74.1886, 600.0, "Guided spice farm walk and lunch."),
            _SamplePlace("Se Cathedral", "temples", 15.5037, 73.9122, 0.0, "Historic cathedral in Old Goa."),
            _SamplePlace("Mapusa Friday Market", "shopping", 15.5914, 73.8090, 400.0, "Local cashews, pickles, and pottery."),
            _SamplePlace("Baga Beach", "nature", 15.5553, 73.7517, 0.0, "Lively northern beach stretch."),
            _SamplePlace("Reis Magos Fort", "sights", 15.4991, 73.8087, 50.0, "Restored 16th-century riverside fort."),
            _SamplePlace("Aguada Jail Museum", "sights", 15.4918, 73.7760, 100.0, "Coastal heritage complex and gallery."),
            _SamplePlace("Mum's Kitchen", "food", 15.4975, 73.8211, 850.0, "Traditional home-style Goan platters."),
            _SamplePlace("Vinayak Family Restaurant", "food", 15.5880, 73.7810, 600.0, "Classic coastal Goan thalis in Assagao."),
            _SamplePlace("Miramar Beach Promenade", "nature", 15.4820, 73.8074, 0.0, "Breezy sunset walk near Panaji."),
            _SamplePlace("Panjim Inn", "stays", 15.4960, 73.8300, 3800.0, "Heritage mansion hotel in Fontainhas."),
        ),
    ),
    "jaipur": _SampleCity(
        name="Jaipur",
        region="Rajasthan",
        lat=26.9124,
        lon=75.7873,
        weather_summary="Clear dry sunshine",
        temp_min_c=16.0,
        temp_max_c=28.0,
        rain_chance_pct=5.0,
        places=(
            _SamplePlace("Amber Fort", "sights", 26.9855, 75.8513, 500.0, "Hilltop sandstone and marble fort."),
            _SamplePlace("Hawa Mahal", "sights", 26.9239, 75.8267, 200.0, "Iconic honeycomb facade in the Pink City."),
            _SamplePlace("Laxmi Misthan Bhandar", "food", 26.9207, 75.8270, 500.0, "Rajasthani thali and classic sweets."),
            _SamplePlace("City Palace Jaipur", "sights", 26.9258, 75.8237, 300.0, "Royal courtyards and textile museum."),
            _SamplePlace("Jantar Mantar", "sights", 26.9248, 75.8246, 200.0, "Astronomical stone instruments."),
            _SamplePlace("Johari Bazaar", "shopping", 26.9202, 75.8277, 700.0, "Gemstones, bandhani fabrics, and bangles."),
            _SamplePlace("Nahargarh Fort", "sights", 26.9373, 75.8155, 200.0, "Sunset ridge overlooking Jaipur city."),
            _SamplePlace("Birla Mandir Jaipur", "temples", 26.8921, 75.8153, 0.0, "White marble temple at Moti Dungri hill."),
            _SamplePlace("Rawat Mishtan Bhandar", "food", 26.9200, 75.7966, 250.0, "Famous pyaaz kachori and lassi."),
            _SamplePlace("Jal Mahal Viewpoint", "nature", 26.9535, 75.8461, 0.0, "Lakeside promenade facing the water palace."),
            _SamplePlace("Bapu Bazaar", "shopping", 26.9178, 75.8224, 600.0, "Block-printed textiles and mojari shoes."),
            _SamplePlace("Central Park Jaipur", "nature", 26.9056, 75.8091, 0.0, "Morning walking loop and gardens."),
            _SamplePlace("Galtaji Temple", "temples", 26.9163, 75.8878, 50.0, "Ancient cliffside temple and springs."),
            _SamplePlace("Chokhi Dhani", "food", 26.7681, 75.8364, 1000.0, "Village-style Rajasthani platters and hospitality."),
            _SamplePlace("Samode Haveli", "stays", 26.9324, 75.8342, 4800.0, "Restored heritage haveli stay."),
        ),
    ),
    "munnar": _SampleCity(
        name="Munnar",
        region="Kerala",
        lat=10.0889,
        lon=77.0595,
        weather_summary="Cool misty hills",
        temp_min_c=14.0,
        temp_max_c=23.0,
        rain_chance_pct=25.0,
        places=(
            _SamplePlace("Eravikulam National Park", "nature", 10.1972, 77.0462, 200.0, "Rolling shola grasslands and Nilgiri tahr."),
            _SamplePlace("Tata Tea Museum", "sights", 10.0970, 77.0510, 150.0, "History of Munnar tea estates and tasting."),
            _SamplePlace("Saravana Bhavan Munnar", "food", 10.0885, 77.0602, 350.0, "Warm appam, dosa, and filter coffee."),
            _SamplePlace("Mattupetty Dam", "nature", 10.1059, 77.1238, 40.0, "Scenic reservoir surrounded by tea slopes."),
            _SamplePlace("Echo Point Munnar", "nature", 10.1235, 77.1471, 20.0, "Lakeside ridge known for natural echoes."),
            _SamplePlace("Top Station Viewpoint", "nature", 10.1277, 77.2462, 50.0, "High-altitude views into Tamil Nadu valleys."),
            _SamplePlace("Rapsy Restaurant", "food", 10.0894, 77.0604, 400.0, "Popular local Kerala meals and parotta."),
            _SamplePlace("Attukad Waterfalls", "nature", 10.0493, 77.0439, 0.0, "Misty cascade along forest road."),
            _SamplePlace("Kolukkumalai Tea Estate", "sights", 10.0793, 77.2194, 300.0, "High-elevation orthodox tea factory."),
            _SamplePlace("Munnar Spice Market", "shopping", 10.0880, 77.0588, 500.0, "Fresh cardamom, pepper, and tea packs."),
            _SamplePlace("Pothamedu Viewpoint", "nature", 10.0637, 77.0408, 0.0, "Sunrise vista over cardamom hills."),
            _SamplePlace("Kundala Lake", "nature", 10.1436, 77.1986, 100.0, "Quiet pedal-boating lake."),
            _SamplePlace("Mount Carmel Church", "temples", 10.0870, 77.0615, 0.0, "Stone hillside church in town centre."),
            _SamplePlace("Eastend Munnar", "food", 10.0912, 77.0575, 600.0, "Cozy restaurant with Kerala seafood and curries."),
            _SamplePlace("Tea County Munnar", "stays", 10.0950, 77.0540, 4000.0, "Hill resort surrounded by tea gardens."),
        ),
    ),
    "varanasi": _SampleCity(
        name="Varanasi",
        region="Uttar Pradesh",
        lat=25.3176,
        lon=82.9739,
        weather_summary="Mild riverfront breeze",
        temp_min_c=17.0,
        temp_max_c=27.0,
        rain_chance_pct=10.0,
        places=(
            _SamplePlace("Dashashwamedh Ghat", "sights", 25.3067, 83.0104, 0.0, "Main riverfront steps and evening Ganga aarti."),
            _SamplePlace("Kashi Vishwanath Corridor", "temples", 25.3109, 83.0107, 0.0, "Historic riverside temple complex."),
            _SamplePlace("Kashi Chat Bhandar", "food", 25.3093, 83.0063, 200.0, "Tamatar chaat, palak patta, and sweets."),
            _SamplePlace("Assi Ghat", "sights", 25.2889, 83.0067, 0.0, "Dawn boat rides and morning music."),
            _SamplePlace("Sarnath Archaeological Site", "sights", 25.3811, 83.0214, 50.0, "Dhamek Stupa and ancient Buddhist ruins."),
            _SamplePlace("Deena Chaat Bhandar", "food", 25.3118, 83.0038, 200.0, "Iconic Banarasi street snacks and sweets."),
            _SamplePlace("Manikarnika Ghat Walk", "sights", 25.3106, 83.0141, 0.0, "Old riverside heritage stretch."),
            _SamplePlace("Blue Lassi Shop", "food", 25.3102, 83.0121, 150.0, "Traditional clay-cup fruit lassi."),
            _SamplePlace("Ramnagar Fort", "sights", 25.2695, 83.0253, 50.0, "18th-century sandstone fort across the Ganga."),
            _SamplePlace("Tulsi Manas Mandir", "temples", 25.2869, 83.0013, 0.0, "Marble temple inscribed with verses."),
            _SamplePlace("Godowlia Silk Bazaar", "shopping", 25.3084, 83.0067, 1200.0, "Handwoven Banarasi brocade and scarves."),
            _SamplePlace("Sankat Mochan Temple", "temples", 25.2820, 83.0005, 0.0, "Peaceful forested temple complex."),
            _SamplePlace("Kedar Ghat", "sights", 25.2977, 83.0079, 0.0, "Colourful steps popular at sunrise."),
            _SamplePlace("Pizzeria Vaatika Cafe", "food", 25.2884, 83.0065, 500.0, "Riverside courtyard cafe near Assi Ghat."),
            _SamplePlace("BrijRama Palace", "stays", 25.3051, 83.0101, 5500.0, "Historic riverside heritage palace hotel."),
        ),
    ),
    "hampi": _SampleCity(
        name="Hampi",
        region="Karnataka",
        lat=15.3350,
        lon=76.4600,
        weather_summary="Sunny boulder valley",
        temp_min_c=21.0,
        temp_max_c=31.0,
        rain_chance_pct=10.0,
        places=(
            _SamplePlace("Virupaksha Temple", "temples", 15.3350, 76.4584, 50.0, "Living temple tower at Hampi Bazaar."),
            _SamplePlace("Vittala Temple Complex", "sights", 15.3422, 76.4750, 40.0, "Famous stone chariot and musical pillars."),
            _SamplePlace("Mango Tree Restaurant", "food", 15.3367, 76.4614, 400.0, "Relaxed open-air thalis and fresh juices."),
            _SamplePlace("Matanga Hill", "nature", 15.3338, 76.4651, 0.0, "Panoramic sunrise hike over ruins."),
            _SamplePlace("Lotus Mahal", "sights", 15.3176, 76.4718, 40.0, "Symmetrical Indo-Islamic pavilion."),
            _SamplePlace("Elephant Stables", "sights", 15.3189, 76.4728, 40.0, "Domed royal chambers beside Lotus Mahal."),
            _SamplePlace("Hemakuta Hill Temples", "temples", 15.3334, 76.4577, 0.0, "Granite ridge for sunset photography."),
            _SamplePlace("Queen's Bath", "sights", 15.3106, 76.4694, 0.0, "Ornate sunken royal pavilion."),
            _SamplePlace("Laughing Buddha Cafe", "food", 15.3418, 76.4496, 450.0, "River-facing cafe on Virupapur Gadde."),
            _SamplePlace("Sanapur Lake", "nature", 15.3742, 76.4375, 100.0, "Coracle rides surrounded by granite boulders."),
            _SamplePlace("Hazara Rama Temple", "temples", 15.3164, 76.4686, 0.0, "Bas-relief stone carvings in royal centre."),
            _SamplePlace("Hampi Bazaar Craft Stalls", "shopping", 15.3348, 76.4607, 400.0, "Lambani embroidery and stone crafts."),
            _SamplePlace("Mahanavami Dibba", "sights", 15.3145, 76.4712, 0.0, "Stepped ceremonial stone platform."),
            _SamplePlace("Chillout Bamboo Cafe", "food", 15.3360, 76.4600, 350.0, "Light cafe plates and fresh coffee."),
            _SamplePlace("Achyutaraya Temple", "temples", 15.3369, 76.4715, 0.0, "Secluded granite temple courtyard."),
            _SamplePlace("Anjanadri Hill Viewpoint", "nature", 15.3712, 76.4331, 0.0, "Hilltop sunset view across boulder ridges."),
            _SamplePlace("Tungabhadra Dam Park", "nature", 15.2636, 76.3338, 50.0, "Evening reservoir promenade."),
            _SamplePlace("Heritage Resort Hampi", "stays", 15.2768, 76.4337, 3900.0, "Quiet cottages close to the ruins."),
        ),
    ),
}

_CITY_ALIASES = {
    "mysore": "mysuru",
    "mysuru": "mysuru",
    "goa": "goa",
    "jaipur": "jaipur",
    "munnar": "munnar",
    "varanasi": "varanasi",
    "hampi": "hampi",
}

_STOP_TIMES = ("09:00", "10:45", "13:30", "15:30", "17:30", "19:15")
_LATE_STOP_TIMES = ("09:30", "11:15", "14:00", "15:45", "17:30", "19:15")


def _detect_prompt_pace(text: str) -> str | None:
    if re.search(r"\b(?:packed|fast|intense|busy|whirlwind)\b", text, re.IGNORECASE):
        return "packed"
    if re.search(r"\b(?:relaxed|slow|chill|unhurried)\b", text, re.IGNORECASE):
        return "relaxed"
    if re.search(r"\bbalanced\b", text, re.IGNORECASE):
        return "balanced"
    return None


def _detect_prompt_budget(text: str) -> str | None:
    if re.search(r"\b(?:budget|cheap|backpacker|shoestring)\b", text, re.IGNORECASE):
        return "budget"
    if re.search(r"\b(?:premium|luxury|luxurious|upscale)\b", text, re.IGNORECASE):
        return "premium"
    return None


def _pick_non_meal_time(used_times: set[str], avoid_early: bool) -> str:
    candidates = _LATE_STOP_TIMES if avoid_early else _STOP_TIMES
    for slot in candidates:
        if slot not in used_times:
            return slot
    return "18:30"


def _meal_time_for_order(order: int, used_times: set[str], *, avoid_early: bool = False) -> str:
    morning = "09:30" if avoid_early else "08:30"
    if order == 1 and morning not in used_times:
        return morning
    if order in (2, 3) and "13:00" not in used_times:
        return "13:00"
    if "19:30" not in used_times:
        return "19:30"
    if "13:00" not in used_times:
        return "13:00"
    if morning not in used_times:
        return morning
    if "20:15" not in used_times:
        return "20:15"
    return "13:45"


_FOOD_PREF_NOTE = {
    "vegetarian": "Vegetarian options available.",
    "vegan": "Vegan-friendly choices available.",
    "jain": "Jain-friendly options on request.",
    "non_veg_lover": "Known for local non-veg specialties.",
}


def _why_for_sample(
    sample: _SamplePlace,
    *,
    interests: list[str],
    pref_cats: list[str],
    pace: str,
    food_pref: str,
    travel_with: str,
) -> str:
    if sample.category == "food":
        if food_pref == "vegetarian":
            return sanitize_why("Fits your food interest · Vegetarian options available") or "Great local food stop"
        if food_pref == "vegan":
            return sanitize_why("Fits your food interest · Vegan-friendly choices") or "Great local food stop"
        if food_pref == "jain":
            return sanitize_why("Fits your food interest · Jain-friendly options") or "Great local food stop"
        if "food" in interests or "nightlife" in interests:
            return "Fits your love of local food"
        return "Well-rated meal break along your route"

    if sample.category in pref_cats:
        if "culture" in interests and sample.category in {"sights", "temples"}:
            return "Fits your culture & heritage interest"
        return f"Fits your love of {sample.category}"

    if pace == "relaxed":
        return "Easy pace: unhurried visit"
    if pace == "packed":
        return "Matches your packed sightseeing schedule"
    if travel_with == "kids":
        return "Kid-friendly daytime stop"
    return f"Well suited for a {travel_with} trip"


def _detect_city(text: str) -> _SampleCity | None:
    lowered = text.lower()
    best_pos = None
    best_key = None
    for alias, city_key in _CITY_ALIASES.items():
        match = re.search(rf"\b{re.escape(alias)}\b", lowered)
        if match and (best_pos is None or match.start() < best_pos):
            best_pos = match.start()
            best_key = city_key
    return _CITIES[best_key] if best_key else None


def _detect_days(text: str) -> int:
    matches = _DAYS_RE.findall(text)
    if matches:
        val = int(matches[-1])
        return max(1, min(5, val))
    if re.search(r"\bweekend\b", text, re.IGNORECASE):
        return 2
    return 2


def _detect_travelers(text: str) -> int:
    matches = _TRAVELERS_RE.findall(text)
    if matches:
        val = int(matches[-1])
        return max(1, min(20, val))
    if re.search(r"\b(?:for two|couple)\b", text, re.IGNORECASE):
        return 2
    return 2


def _next_free_time(stops: list[Stop]) -> str:
    if not stops:
        return "09:00"
    last = stops[-1]
    if last.start_time:
        hh, mm = (int(p) for p in last.start_time.split(":"))
        total = hh * 60 + mm + (last.duration_min or 90) + 20
        total = min(total, 20 * 60)
        return f"{total // 60:02d}:{total % 60:02d}"
    return "17:00"


def _recompute_day_metrics(day: Day, city_name: str) -> None:
    for order, stop in enumerate(day.stops, start=1):
        stop.order = order
        stop.id = f"d{day.day}s{order}"
        stop.travel_from_prev_min = (
            None if order == 1 else (15 + ((day.day + order) % 4) * 5)
        )
    if len(day.stops) >= 2:
        coords = [[round(s.lon, 5), round(s.lat, 5)] for s in day.stops]
        straight_km = sum(
            haversine_km(
                (day.stops[i - 1].lat, day.stops[i - 1].lon),
                (day.stops[i].lat, day.stops[i].lon),
            )
            for i in range(1, len(day.stops))
        )
        day.route = DayRoute(
            coordinates=coords,
            distance_km=round(straight_km * 1.3, 1),
            duration_min=sum(s.travel_from_prev_min or 0 for s in day.stops),
            source="estimate",
        )
    else:
        day.route = None
    if day.stops:
        day.summary = f"Explore {day.stops[0].name} and nearby highlights in {city_name}."


def _rebuild_budget(
    days: list[Day],
    travelers: int,
    base_budget: Budget | None,
) -> Budget:
    num_days = max(1, len(days))
    stay_total = (
        base_budget.breakdown.stay
        if base_budget is not None
        else float(max(num_days - 1, 1) * 3500)
    )
    food_total = (
        base_budget.breakdown.food
        if base_budget is not None
        else float(num_days * travelers * 800)
    )
    transport_total = (
        base_budget.breakdown.transport
        if base_budget is not None
        else float(num_days * 400 * travelers)
    )
    activities_per_person_sum = sum(
        float(stop.cost_estimate or 0.0)
        for day_item in days
        for stop in day_item.stops
    )
    activities_total = round(activities_per_person_sum * travelers, 2)
    other_total = float(
        round((stay_total + food_total + transport_total + activities_total) * 0.05)
    )
    total_estimate = round(
        stay_total + food_total + transport_total + activities_total + other_total,
        2,
    )
    per_person = round(total_estimate / travelers, 2)
    return Budget(
        total_estimate=total_estimate,
        per_person=per_person,
        breakdown=BudgetBreakdown(
            stay=stay_total,
            food=food_total,
            transport=transport_total,
            activities=activities_total,
            other=other_total,
        ),
        note=(
            base_budget.note
            if base_budget and base_budget.note
            else "Estimated mid-range costs in INR."
        ),
    )


class FakePlanner(Planner):
    """Deterministic, zero-network planner used in tests and Stage 3 Stage W9A."""

    def __init__(self, step_delay_seconds: float = 0.6) -> None:
        self.step_delay_seconds = max(0.0, step_delay_seconds)

    async def plan(
        self,
        request: PlanRequest,
        report: ProgressReporter,
    ) -> PlanResult:
        if request.mode == "edit" and request.current_itinerary is not None:
            return await self._plan_edit(request, report)
        parts = [request.prompt]
        has_answer = False
        for msg in request.messages:
            if msg.content:
                parts.append(msg.content)
            if msg.kind == "answer":
                has_answer = True

        full_text = "\n".join(parts)
        city = _detect_city(full_text)

        if city is None:
            if has_answer:
                raise PlannerError(
                    "destination_unknown",
                    "Sorry, I can only plan trips to Mysuru, Goa, Jaipur, Munnar, Varanasi or Hampi in test mode.",
                )
            return NeedsInput(
                question="Which city would you like to visit, and for how many days?"
            )

        num_days = _detect_days(full_text)
        travelers = _detect_travelers(full_text)

        for step_key, progress in PLAN_STEPS:
            await report(step_key, progress)
            if self.step_delay_seconds > 0:
                await asyncio.sleep(self.step_delay_seconds)

        tp = request.travel_profile
        prompt_pace = _detect_prompt_pace(full_text)
        prompt_budget = _detect_prompt_budget(full_text)

        effective_pace = prompt_pace or (str(tp.get("pace")).lower() if tp else None)
        effective_budget = prompt_budget or (str(tp.get("budget_level")).lower() if tp else "mid")
        if effective_budget not in {"budget", "mid", "premium"}:
            effective_budget = "mid"

        interests = [str(i).lower() for i in (tp.get("interests") or [])] if tp else []
        pref_cats = map_interests_to_categories(interests) if interests else []
        food_pref = str(tp.get("food_pref") or "any").lower() if tp else "any"
        travel_with = str(tp.get("travel_with") or "friends").lower() if tp else "friends"
        avoid_list = [str(a).lower() for a in (tp.get("avoid") or [])] if tp else []
        avoid_early = "early_mornings" in avoid_list
        prefer_cluster = ("long_walks" in avoid_list) or ("long_drives" in avoid_list)

        non_stay_places = [p for p in city.places if p.category != "stays"]

        include_saved = request.saved_places is not None or wants_saved_places(full_text)
        matched_saved = (
            filter_saved_places_for_city(
                request.saved_places,
                city.name,
                city.lat,
                city.lon,
                max_items=20,
            )
            if include_saved
            else []
        )
        saved_samples: list[_SamplePlace] = []
        saved_names_lower: set[str] = set()
        for sp in matched_saved:
            cat = str(sp.get("category") or "sights")
            if cat == "stays":
                continue
            name_clean = str(sp.get("name") or "").strip()
            if not name_clean:
                continue
            norm = name_clean.lower()
            if norm in saved_names_lower:
                continue
            saved_names_lower.add(norm)
            default_cost = 300.0 if cat == "food" else 200.0
            saved_note = str(sp.get("note") or sp.get("address") or "Your saved place.").strip()
            saved_samples.append(
                _SamplePlace(
                    name=name_clean,
                    category=cat,
                    lat=float(sp["lat"]),
                    lon=float(sp["lon"]),
                    cost=default_cost,
                    notes=saved_note,
                    place_id=sp.get("place_id"),
                    is_saved=True,
                )
            )
        deduped_city_places = [
            p for p in non_stay_places if p.name.strip().lower() not in saved_names_lower
        ]

        if effective_pace == "relaxed":
            stops_per_day = 3 if num_days == 1 else 2
        elif effective_pace == "balanced":
            stops_per_day = 4 if num_days <= 2 else 3
        elif effective_pace == "packed":
            stops_per_day = min(5, max(5, len(non_stay_places) // num_days))
            stops_per_day = min(stops_per_day, len(non_stay_places) // num_days)
        else:
            stops_per_day = 4 if num_days <= 2 else 3

        cost_mult = {"budget": 0.6, "mid": 1.0, "premium": 1.8}[effective_budget]
        days: list[Day] = []

        stay_total = round(float(max(num_days - 1, 1) * 3500) * cost_mult, 2)
        food_total = round(float(num_days * travelers * 800) * cost_mult, 2)
        activities_per_person_sum = 0.0
        transport_total = round(float(num_days * 400 * travelers) * cost_mult, 2)

        if tp is not None or prompt_pace is not None:
            likes_food = ("food" in interests) or ("nightlife" in interests)
            max_food_stops = (num_days * 2) if likes_food else max(1, num_days - 1)

            def _sort_key(item: tuple[int, _SamplePlace]) -> tuple[int, float, int]:
                orig_idx, place = item
                if place.category in pref_cats:
                    cat_rank = pref_cats.index(place.category)
                else:
                    cat_rank = len(pref_cats) + 1
                dist = (
                    haversine_km((city.lat, city.lon), (place.lat, place.lon))
                    if prefer_cluster
                    else 0.0
                )
                return (cat_rank, dist, orig_idx)

            ranked = [p for _, p in sorted(enumerate(deduped_city_places), key=_sort_key)]
            needed = num_days * stops_per_day
            chosen_pool: list[_SamplePlace] = list(saved_samples[:needed])
            food_picked = sum(1 for p in chosen_pool if p.category == "food")
            remainder: list[_SamplePlace] = []
            for cand in ranked:
                if len(chosen_pool) >= needed:
                    break
                if cand.category == "food" and food_picked >= max_food_stops:
                    remainder.append(cand)
                    continue
                chosen_pool.append(cand)
                if cand.category == "food":
                    food_picked += 1
            for cand in remainder:
                if len(chosen_pool) >= needed:
                    break
                chosen_pool.append(cand)
        else:
            chosen_pool = [*saved_samples, *deduped_city_places]

        place_idx = 0
        for day_num in range(1, num_days + 1):
            day_candidates: list[_SamplePlace] = []
            for _ in range(stops_per_day):
                if place_idx < len(chosen_pool):
                    day_candidates.append(chosen_pool[place_idx])
                    place_idx += 1

            raw_stops: list[tuple[str, _SamplePlace, float]] = []
            used_times: set[str] = set()
            for order, sample in enumerate(day_candidates, start=1):
                stop_cost = round(float(sample.cost) * cost_mult, 2)
                activities_per_person_sum += stop_cost

                if sample.category == "food":
                    start_time = _meal_time_for_order(
                        order, used_times, avoid_early=avoid_early
                    )
                else:
                    start_time = _pick_non_meal_time(used_times, avoid_early=avoid_early)
                used_times.add(start_time)
                raw_stops.append((start_time, sample, stop_cost))

            raw_stops.sort(key=lambda item: item[0])
            day_stops: list[Stop] = []
            for order, (start_time, sample, stop_cost) in enumerate(raw_stops, start=1):
                travel_min = None if order == 1 else (15 + ((day_num + order) % 4) * 5)
                notes = sample.notes
                if sample.category == "food" and food_pref in _FOOD_PREF_NOTE:
                    notes = f"{sample.notes} {_FOOD_PREF_NOTE[food_pref]}".strip()
                elif "crowds" in avoid_list and sample.category in {"sights", "shopping"}:
                    notes = f"{sample.notes} Less busy outside peak hours.".strip()
                elif "spicy_food" in avoid_list and sample.category == "food":
                    notes = f"{notes} Ask for mild spice.".strip()

                if sample.is_saved:
                    why_text = "You saved this place"
                elif tp is not None:
                    why_text = _why_for_sample(
                        sample,
                        interests=interests,
                        pref_cats=pref_cats,
                        pace=effective_pace or "balanced",
                        food_pref=food_pref,
                        travel_with=travel_with,
                    )
                else:
                    why_text = None

                day_stops.append(
                    Stop(
                        id=f"d{day_num}s{order}",
                        order=order,
                        name=sample.name,
                        category=sample.category,
                        lat=sample.lat,
                        lon=sample.lon,
                        start_time=start_time,
                        duration_min=90 if order != 3 else 120,
                        travel_from_prev_min=travel_min,
                        cost_estimate=stop_cost,
                        cost_kind="estimated",
                        notes=notes[:500],
                        why=why_text,
                        place_id=sample.place_id,
                    )
                )

            day_route: DayRoute | None = None
            if len(day_stops) >= 2:
                coords = [[round(s.lon, 5), round(s.lat, 5)] for s in day_stops]
                straight_km = sum(
                    haversine_km(
                        (day_stops[i - 1].lat, day_stops[i - 1].lon),
                        (day_stops[i].lat, day_stops[i].lon),
                    )
                    for i in range(1, len(day_stops))
                )
                day_route = DayRoute(
                    coordinates=coords,
                    distance_km=round(straight_km * 1.3, 1),
                    duration_min=sum(s.travel_from_prev_min or 0 for s in day_stops),
                    source="estimate",
                )

            days.append(
                Day(
                    day=day_num,
                    date=None,
                    title=f"Day {day_num} in {city.name}",
                    summary=f"Explore {day_stops[0].name} and nearby highlights in {city.name}.",
                    weather=Weather(
                        summary=city.weather_summary,
                        temp_min_c=city.temp_min_c,
                        temp_max_c=city.temp_max_c,
                        rain_chance_pct=city.rain_chance_pct,
                        source="estimate",
                    ),
                    stops=day_stops,
                    route=day_route,
                )
            )

        activities_total = round(activities_per_person_sum * travelers, 2)
        other_total = float(
            round((stay_total + food_total + transport_total + activities_total) * 0.05)
        )

        total_estimate = round(
            stay_total + food_total + transport_total + activities_total + other_total,
            2,
        )
        per_person = round(total_estimate / travelers, 2)

        assumptions_list: list[str] = []
        if tp is not None:
            assumptions_list.append(f"Planned for: {describe_travel_profile(tp)}")
            if prompt_pace and prompt_pace != tp.get("pace"):
                assumptions_list.append(
                    f"Used your travel style with {prompt_pace} pace from your prompt."
                )
            else:
                assumptions_list.append(
                    f"Used your travel style: {effective_pace or 'balanced'} pace."
                )
        else:
            assumptions_list.append("Test mode: sample data, not real AI planning.")
        if include_saved and not matched_saved:
            assumptions_list.append(f"You have no saved places in {city.name} yet.")

        warnings_list: list[str] = []
        if saved_samples:
            used_saved_count = sum(
                1
                for day in days
                for stop in day.stops
                if stop.why == "You saved this place"
            )
            days_had_room = any(len(day.stops) < stops_per_day for day in days)
            if used_saved_count < len(saved_samples) / 2.0 and days_had_room:
                warnings_list.append("Some of your saved places didn't fit this plan.")

        itinerary = Itinerary(
            schema_version=1,
            title=f"{num_days}-day trip to {city.name}",
            destination=Destination(
                name=city.name,
                region=city.region,
                country="India",
                lat=city.lat,
                lon=city.lon,
            ),
            start_date=None,
            num_days=num_days,
            travelers=travelers,
            currency="INR",
            budget=Budget(
                total_estimate=total_estimate,
                per_person=per_person,
                breakdown=BudgetBreakdown(
                    stay=stay_total,
                    food=food_total,
                    transport=transport_total,
                    activities=activities_total,
                    other=other_total,
                ),
                note=f"Estimated {effective_budget} costs in INR.",
            ),
            days=days,
            warnings=warnings_list,
            assumptions=assumptions_list,
        )

        validated = validate_itinerary(itinerary)
        return Ready(
            itinerary=validated,
            note=f"Built a {num_days}-day {city.name} sample itinerary for {travelers} travelers.",
        )

    async def _plan_edit(
        self,
        request: PlanRequest,
        report: ProgressReporter,
    ) -> PlanResult:
        current = validate_itinerary(request.current_itinerary)
        instruction = (request.edit_instruction or "").strip()
        for msg in reversed(request.messages):
            if msg.role == "user" and msg.kind == "answer" and msg.content.strip():
                instruction = msg.content.strip()
                break
            if msg.role == "user" and msg.kind == "edit" and msg.content.strip():
                instruction = msg.content.strip()
                break

        await report(PLAN_STEPS[0][0], PLAN_STEPS[0][1])

        lowered = instruction.lower()
        days = [day.model_copy(deep=True) for day in current.days]
        summary: str | None = None

        swap_match = re.search(
            r"\bswap\s+day\s*(\d+)\s+(?:and|with)\s+(?:day\s*)?(\d+)\b",
            lowered,
        )
        last_stop_match = re.search(
            r"\b(?:remove|drop|delete)\s+(?:the\s+)?last\s+stop\s+(?:on|of|from)\s+day\s*(\d+)\b",
            lowered,
        )
        remove_match = re.search(r"\b(?:remove|drop|delete)\s+(.+)$", instruction, re.IGNORECASE)
        add_match = re.search(r"^\s*add\s+(.+)$", instruction, re.IGNORECASE)

        if swap_match:
            d1, d2 = int(swap_match.group(1)), int(swap_match.group(2))
            if not (1 <= d1 <= len(days) and 1 <= d2 <= len(days) and d1 != d2):
                return NeedsInput(
                    question=f"Please pick two different days between 1 and {len(days)} to swap."
                )
            day_a, day_b = days[d1 - 1], days[d2 - 1]
            day_a.stops, day_b.stops = day_b.stops, day_a.stops
            day_a.title, day_b.title = day_b.title, day_a.title
            _recompute_day_metrics(day_a, current.destination.name)
            _recompute_day_metrics(day_b, current.destination.name)
            summary = f"Swapped day {d1} and day {d2}."

        elif last_stop_match:
            day_num = int(last_stop_match.group(1))
            if not (1 <= day_num <= len(days)):
                return NeedsInput(question=f"Pick a day between 1 and {len(days)}.")
            target_day = days[day_num - 1]
            if len(target_day.stops) <= 1:
                return NeedsInput(question=f"Day {day_num} only has one stop left.")
            removed = target_day.stops.pop()
            _recompute_day_metrics(target_day, current.destination.name)
            summary = f"Removed {removed.name} from day {day_num}."

        elif "relaxed" in lowered:
            day_match = re.search(r"\bday\s*(\d+)\b", lowered)
            if day_match:
                day_num = int(day_match.group(1))
                if not (1 <= day_num <= len(days)):
                    return NeedsInput(question=f"Pick a day between 1 and {len(days)}.")
                target_day = days[day_num - 1]
                if len(target_day.stops) <= 1:
                    return NeedsInput(question=f"Day {day_num} only has one stop left.")
                removed = target_day.stops.pop()
                _recompute_day_metrics(target_day, current.destination.name)
                summary = f"Made day {day_num} more relaxed by removing {removed.name}."
            else:
                changed_any = False
                for day_item in days:
                    if len(day_item.stops) > 2:
                        day_item.stops.pop()
                        _recompute_day_metrics(day_item, current.destination.name)
                        changed_any = True
                if not changed_any:
                    longest = max(days, key=lambda d: len(d.stops))
                    if len(longest.stops) <= 1:
                        return NeedsInput(question="Every day already has only one stop.")
                    longest.stops.pop()
                    _recompute_day_metrics(longest, current.destination.name)
                summary = "Made your itinerary more relaxed."

        elif "vegetarian" in lowered:
            for day_item in days:
                for stop in day_item.stops:
                    if stop.category == "food":
                        stop.notes = "Vegetarian options available."
            summary = "Updated food stops to note vegetarian options."

        elif remove_match:
            raw_target = remove_match.group(1).strip().rstrip(".!?")
            day_filter_match = re.search(r"\s+(?:from|on)\s+day\s*(\d+)\s*$", raw_target, re.IGNORECASE)
            filter_day: int | None = None
            if day_filter_match:
                filter_day = int(day_filter_match.group(1))
                raw_target = raw_target[: day_filter_match.start()].strip()
            needle = raw_target.strip("\"' ").lower()
            needle_no_art = re.sub(r"^(?:the|a|an)\s+", "", needle)

            removed_name: str | None = None
            removed_day: int | None = None
            for day_item in days:
                if filter_day is not None and day_item.day != filter_day:
                    continue
                idx = next(
                    (
                        i
                        for i, s in enumerate(day_item.stops)
                        if needle in s.name.lower() or (needle_no_art and needle_no_art in s.name.lower())
                    ),
                    None,
                )
                if idx is not None:
                    if len(day_item.stops) <= 1:
                        return NeedsInput(
                            question=f"Day {day_item.day} needs at least one stop. Try removing another place."
                        )
                    removed = day_item.stops.pop(idx)
                    removed_name = removed.name
                    removed_day = day_item.day
                    _recompute_day_metrics(day_item, current.destination.name)
                    break

            if removed_name is None:
                return NeedsInput(
                    question="I couldn't find that stop in your plan. Which place would you like to remove?"
                )
            summary = f"Removed {removed_name} from day {removed_day}."

        elif add_match:
            raw_place = add_match.group(1).strip().rstrip(".!?")
            day_target_match = re.search(r"\s+(?:to|on)\s+day\s*(\d+)\s*$", raw_place, re.IGNORECASE)
            target_day_num: int | None = None
            if day_target_match:
                target_day_num = int(day_target_match.group(1))
                raw_place = raw_place[: day_target_match.start()].strip()
            needle = re.sub(r"^(?:a|an|the)\s+", "", raw_place.strip("\"' ").lower())

            city = _detect_city(current.destination.name)
            existing_names = {s.name.lower() for d in days for s in d.stops}
            sample: _SamplePlace | None = None
            saved_pool = filter_saved_places_for_city(
                request.saved_places,
                current.destination.name,
                current.destination.lat,
                current.destination.lon,
                max_items=20,
            )
            picking_any_saved = wants_saved_places(instruction)
            for sp in saved_pool:
                cat = str(sp.get("category") or "sights")
                if cat == "stays":
                    continue
                sp_name = str(sp.get("name") or "").strip()
                if not sp_name or sp_name.lower() in existing_names:
                    continue
                if picking_any_saved or needle in sp_name.lower():
                    sample = _SamplePlace(
                        name=sp_name,
                        category=cat,
                        lat=float(sp["lat"]),
                        lon=float(sp["lon"]),
                        cost=300.0 if cat == "food" else 200.0,
                        notes=str(sp.get("note") or sp.get("address") or "Your saved place."),
                        place_id=sp.get("place_id"),
                        is_saved=True,
                    )
                    break
            if sample is None and city is not None:
                for candidate in city.places:
                    if candidate.category == "stays":
                        continue
                    if candidate.name.lower() in existing_names:
                        continue
                    if needle in candidate.name.lower():
                        sample = candidate
                        break

            if sample is None:
                return NeedsInput(
                    question="In test mode I can: swap days, remove a place, make a day more relaxed, ask for vegetarian food, or add a known place. What would you like?"
                )

            if target_day_num is not None and 1 <= target_day_num <= len(days):
                target_day = days[target_day_num - 1]
            else:
                target_day = min(days, key=lambda d: len(d.stops))

            used_times = {s.start_time for s in target_day.stops if s.start_time}
            if sample.category == "food":
                start_time = _meal_time_for_order(len(target_day.stops) + 1, used_times)
            else:
                start_time = _next_free_time(target_day.stops)

            target_day.stops.append(
                Stop(
                    id=f"d{target_day.day}s{len(target_day.stops) + 1}",
                    order=len(target_day.stops) + 1,
                    name=sample.name,
                    category=sample.category,
                    lat=sample.lat,
                    lon=sample.lon,
                    start_time=start_time,
                    duration_min=90,
                    travel_from_prev_min=None,
                    cost_estimate=float(sample.cost),
                    cost_kind="estimated",
                    notes=sample.notes,
                    why="You saved this place" if sample.is_saved else None,
                    place_id=sample.place_id,
                )
            )
            target_day.stops.sort(key=lambda s: s.start_time or "09:00")
            _recompute_day_metrics(target_day, current.destination.name)
            summary = f"Added {sample.name} to day {target_day.day}."

        else:
            return NeedsInput(
                question="In test mode I can: swap days, remove a place, make a day more relaxed, ask for vegetarian food, or add a known place. What would you like?"
            )

        for step_key, progress in PLAN_STEPS[1:]:
            await report(step_key, progress)
            if self.step_delay_seconds > 0:
                await asyncio.sleep(self.step_delay_seconds)

        new_budget = _rebuild_budget(days, current.travelers, current.budget)
        updated_itinerary = current.model_copy(
            update={"days": days, "budget": new_budget}
        )
        validated = validate_itinerary(updated_itinerary)
        return Ready(
            itinerary=validated,
            summary=summary,
            note=summary,
        )
