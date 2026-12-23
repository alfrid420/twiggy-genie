"""Core search and menu logic for Twiggy Genie (Task 1).

Plain Python + standard library only. The API and MCP server (later tasks)
will call these same functions, so every surface follows the same rules.
"""

import json
import math
import re
import os

try:  # Works both as `app.core` and when run inside the app folder.
    from .guardrails import (budget_warning, dish_is_safe,
                             normalise_allergens, safe_description,
                             safe_name)
    from .images import dish_image_url, restaurant_image_url
except ImportError:  # pragma: no cover
    from guardrails import (budget_warning, dish_is_safe,
                            normalise_allergens, safe_description,
                            safe_name)
    from images import dish_image_url, restaurant_image_url

_AREAS = {"bengaluru": ("Indiranagar","Koramangala","HSR Layout"), "mumbai": ("Andheri West","Bandra","Powai"), "delhi": ("Connaught Place","Hauz Khas","Karol Bagh"), "hyderabad": ("Banjara Hills","Jubilee Hills","Madhapur"), "chennai": ("Anna Nagar","Velachery","T Nagar"), "pune": ("Koregaon Park","Baner","Aundh")}
def display_restaurant_name(restaurant):
    """Realistic display name: official seed names end in a fake
    number (Tiffin Express 76); strip it and add a locality so
    same-named places stay distinct. Seed data itself untouched."""
    clean = safe_name(restaurant.get("name"), f"Restaurant {restaurant.get('id')}")
    if clean.startswith("Restaurant R"):
        return clean  # poisoned-name fallback stays exact
    base = re.sub(r"\s+\d+$", "", clean).strip() or clean
    digits = re.sub(r"\D", "", str(restaurant.get("id") or "0"))
    areas = _AREAS.get(str(restaurant.get("city") or "").lower(), ("City Centre",))
    area = areas[(int(digits or 0) * 7) % len(areas)]
    return f"{base}, {area}"

def _rs(value):
    return int(value) if float(value).is_integer() else value


BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA_DIR = os.path.join(BASE_DIR, "data")

# Simple city-centre points, used only when a caller gives a city but no
# exact lat/lng. ETA from a city centre is an estimate, and we label it so.
CITY_CENTRES = {
    "bengaluru": (12.9716, 77.5946),
    "mumbai": (19.0760, 72.8777),
    "delhi": (28.6139, 77.2090),
    "hyderabad": (17.3850, 78.4867),
    "chennai": (13.0827, 80.2707),
    "pune": (18.5204, 73.8567),
}

DELIVERY_SPEED_KMH = 25  # Assumed average rider speed for ETA estimates.


def load_json(filename, data_dir=None):
    path = os.path.join(data_dir or DATA_DIR, filename)
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_restaurants(data_dir=None):
    return load_json("restaurants.json", data_dir)


def load_dishes(data_dir=None):
    """Exactly the official seed dishes (D0001-D3000), unmodified."""
    return load_json("dishes.json", data_dir)


def load_supplemental_dishes(data_dir=None):
    """Documented S0001-S0060 dessert/soup extension; see
    data/SUPPLEMENTAL.md. Kept separate so official IDs/counts and
    seed files are never rewritten."""
    path = os.path.join(data_dir or DATA_DIR, "supplemental_dishes.json")
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def load_catalog_dishes(data_dir=None):
    """Orderable catalog: official seed + labelled supplemental menu."""
    return load_dishes(data_dir) + load_supplemental_dishes(data_dir)


# Derived groupings over dish names. Official dishes have no category
# field; supplemental dishes carry an explicit category (checked first
# in dish_matches_category). Derived terms cover official names plus
# the documented supplemental dessert/soup names.
_DERIVED_CATEGORY_TERMS = {
    "dessert": ("rasmalai", "gulab jamun", "chocolate brownie",
                "fruit custard", "peanut chikki", "sorbet", "payasam",
                "baked yogurt", "chocolate mousse", "cream cup"),
    "soup": ("soup",),
    "snack": ("chaat", "pav bhaji", "vada pav", "bhel puri",
              "pani puri", "dabeli", "medu vada", "aloo paratha"),
    "breakfast": ("idli", "dosa", "upma", "aloo paratha", "medu vada"),
    "salad": ("salad",),
    "biryani": ("biryani",),
    "chinese": ("noodles", "fried rice", "manchurian", "kung pao"),
}


def dish_matches_category(dish, category, cuisine=None):
    wanted = str(category or "").strip().lower()
    if not wanted:
        return True
    if str(dish.get("category") or "").strip().lower() == wanted:
        return True
    if cuisine and cuisine.strip().lower() == wanted:
        return True
    name = str(dish.get("name") or "").lower()
    terms = _DERIVED_CATEGORY_TERMS.get(wanted)
    if terms:
        return any(term in name for term in terms)
    return wanted in name


def load_intents(data_dir=None):
    return load_json("intents.json", data_dir)


def haversine_km(lat1, lng1, lat2, lng2):
    """Straight-line distance in km between two lat/lng points."""
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    d_lat = math.radians(lat2 - lat1)
    d_lng = math.radians(lng2 - lng1)
    a = math.sin(d_lat / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(d_lng / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def estimate_eta_minutes(restaurant, prep_minutes, user_lat=None, user_lng=None):
    """ETA = dish prep time + travel time, as the dataset README states.

    Returns (eta_minutes, distance_km). Both are None when we do not know
    where the user is; we do not invent an ETA.
    """
    if user_lat is None or user_lng is None:
        return None, None
    distance = haversine_km(restaurant["lat"], restaurant["lng"], user_lat, user_lng)
    travel = distance / DELIVERY_SPEED_KMH * 60
    return int(math.ceil(prep_minutes + travel)), round(distance, 2)


def _validate_limit(limit):
    """limit must be a positive whole number, or None for 'all results'."""
    if limit is None:
        return None
    if isinstance(limit, bool) or not isinstance(limit, int) or limit <= 0:
        raise ValueError("limit must be a positive whole number")
    return limit


def _validate_non_negative(value, field):
    if value is not None and (isinstance(value, bool)
                              or not isinstance(value, (int, float))
                              or not math.isfinite(value) or value < 0):
        raise ValueError(f"{field} must be a non-negative number")


def _validate_rating(value):
    if value is not None and (isinstance(value, bool)
                              or not isinstance(value, (int, float))
                              or not math.isfinite(value)
                              or not 0 <= value <= 5):
        raise ValueError("min_rating must be between 0 and 5")


def _validate_text(value, field):
    if value is not None and not isinstance(value, str):
        raise ValueError(f"{field} must be a string")


def _validate_lat_lng(user_lat, user_lng):
    if (user_lat is None) != (user_lng is None):
        raise ValueError("user_lat and user_lng must be given together")
    for value, field, limit in ((user_lat, "user_lat", 90),
                                (user_lng, "user_lng", 180)):
        if value is not None and (isinstance(value, bool)
                                  or not isinstance(value, (int, float))
                                  or not math.isfinite(value)
                                  or not -limit <= value <= limit):
            raise ValueError(f"{field} must be between {-limit} and {limit}")


def _matching_dishes(dishes, diet=None, allergens=None, max_dish_price=None):
    """Dishes that pass diet, allergen, and per-dish budget checks."""
    result = []
    for dish in dishes:
        if max_dish_price is not None and dish["price"] > max_dish_price:
            continue
        if dish_is_safe(dish, diet=diet, allergens=allergens)[0]:
            result.append(dish)
    return result


def search_restaurants(
    query=None,
    city=None,
    cuisine=None,
    diet=None,
    allergens=None,
    max_dish_price=None,
    max_price_band=None,
    min_rating=None,
    open_only=True,
    user_lat=None,
    user_lng=None,
    limit=10,
    restaurants=None,
    dishes=None,
):
    """Search restaurants with real filters from the dataset.

    - query: matches restaurant name or cuisine (case-insensitive)
    - city / cuisine: exact match, case-insensitive
    - diet / allergens / max_dish_price: restaurant must have at least one
      dish that passes those checks, so results are actually orderable
    - max_price_band: dataset price_band (real values in v1: 1 to 3)
    - min_rating: restaurant rating floor
    - open_only: closed restaurants (is_open=false) are hidden by default
    - user_lat/user_lng: enables distance + ETA; if only city is given, the
      city centre is used and eta_is_estimate is True

    Results are sorted by rating (high first), then distance (near first).
    limit must be positive (or None for all). Each result carries can_order
    and a budget_warning (None when there is nothing to warn about).
    """
    limit = _validate_limit(limit)
    _validate_non_negative(max_dish_price, "max_dish_price")
    _validate_non_negative(max_price_band, "max_price_band")
    _validate_rating(min_rating)
    _validate_lat_lng(user_lat, user_lng)
    for value, field in ((query, "query"), (city, "city"),
                         (cuisine, "cuisine"), (diet, "diet")):
        _validate_text(value, field)
    if not isinstance(open_only, bool):
        raise ValueError("open_only must be true or false")
    # Invalid allergen input is a caller error here; dish_is_safe
    # itself fails closed when called directly.
    try:
        normalise_allergens(allergens)
    except (ValueError, TypeError) as exc:
        raise ValueError(str(exc))
    restaurants = restaurants if restaurants is not None else load_restaurants()
    dishes = dishes if dishes is not None else load_catalog_dishes()

    dishes_by_restaurant = {}
    for dish in dishes:
        dishes_by_restaurant.setdefault(dish["restaurant_id"], []).append(dish)

    eta_is_estimate = False
    if (user_lat is None or user_lng is None) and city:
        centre = CITY_CENTRES.get(str(city).strip().lower())
        if centre:
            user_lat, user_lng = centre
            eta_is_estimate = True

    results = []
    for r in restaurants:
        if open_only and not r.get("is_open"):
            continue
        if city and r["city"].lower() != str(city).strip().lower():
            continue
        if cuisine and r["cuisine"].lower() != str(cuisine).strip().lower():
            continue
        query_dish_match = False
        if query:
            q = str(query).strip().lower()
            # Match on the filtered name, so poisoned name text is not searchable.
            clean_name = safe_name(r["name"], f"Restaurant {r['id']}")
            query_dish_match = q not in clean_name.lower() and q not in r["cuisine"].lower()
        if max_price_band is not None and r["price_band"] > max_price_band:
            continue
        if min_rating is not None and r["rating"] < min_rating:
            continue

        menu = dishes_by_restaurant.get(r["id"], [])
        matching = _matching_dishes(menu, diet, allergens, max_dish_price)
        if query_dish_match:
            q = str(query).strip().lower()
            matching = [d for d in matching if q in d["name"].lower()
                        or dish_matches_category(d, q, r.get("cuisine"))]
            if not matching:
                continue
        # If the user gave food constraints, a restaurant with zero safe
        # dishes is not a useful result.
        if (diet or allergens or max_dish_price is not None) and not matching:
            continue

        prep = min((d["prep_minutes"] for d in matching), default=None)
        eta, distance = (None, None)
        # Closed restaurant: no ETA. It cannot deliver, so an ETA would lie.
        if prep is not None and r.get("is_open"):
            eta, distance = estimate_eta_minutes(r, prep, user_lat, user_lng)

        cheapest = min((d["price"] for d in matching), default=None)
        results.append({
            "id": r["id"],
            # Untrusted text: name and description are both filtered.
            "name": display_restaurant_name(r),
            "city": r["city"],
            "cuisine": r["cuisine"],
            "description": safe_description(r.get("description", "")),
            "rating": r["rating"],
            "price_band": r["price_band"],
            "is_open": bool(r.get("is_open")),
            "can_order": bool(r.get("is_open")),
            "open_hours": r.get("open_hours"),
            "lat": r["lat"],
            "lng": r["lng"],
            "matching_dish_count": len(matching),
            "cheapest_matching_dish_price": cheapest,
            "budget_warning": budget_warning(cheapest, max_dish_price),
            "min_prep_minutes": prep,
            "distance_km": distance,
            "eta_minutes": eta,
            "eta_is_estimate": eta_is_estimate if eta is not None else False,
            # Category visual, not a photo of this exact restaurant.
            "image_url": restaurant_image_url(r),
        })

    results.sort(key=lambda x: (-x["rating"], x["distance_km"] if x["distance_km"] is not None else 9999))
    return results[:limit] if limit is not None else results


def get_menu(
    restaurant_id,
    diet=None,
    allergens=None,
    max_price=None,
    min_rating=None,
    max_spice_level=None,
    category=None,
    restaurants=None,
    dishes=None,
):
    """Return one restaurant plus its filtered menu.

    Raises ValueError for an unknown restaurant id, so callers cannot
    silently show an empty menu for a wrong id. The id is stripped and
    upper-cased, so " r001 " works. A closed restaurant still returns its
    menu, but can_order is False. Dish names are injection-filtered too.
    """
    _validate_non_negative(max_price, "max_price")
    _validate_rating(min_rating)
    _validate_text(diet, "diet")
    _validate_text(category, "category")
    if max_spice_level is not None and (
            isinstance(max_spice_level, bool)
            or not isinstance(max_spice_level, int)
            or not 1 <= max_spice_level <= 5):
        raise ValueError("max_spice_level must be a whole number between 1 and 5")
    restaurant_id = str(restaurant_id).strip().upper()
    restaurants = restaurants if restaurants is not None else load_restaurants()
    dishes = dishes if dishes is not None else load_catalog_dishes()

    restaurant = next((r for r in restaurants if r["id"] == restaurant_id), None)
    if restaurant is None:
        raise ValueError(f"restaurant not found: {restaurant_id}")

    menu = [d for d in dishes if d["restaurant_id"] == restaurant_id]
    filtered = []
    hidden_above_budget = 0
    for dish in menu:
        if max_price is not None and dish["price"] > max_price:
            hidden_above_budget += 1
            continue
        if min_rating is not None and dish["rating"] < min_rating:
            continue
        if max_spice_level is not None and dish["spice_level"] > max_spice_level:
            continue
        if category and not dish_matches_category(
                dish, category, restaurant.get("cuisine")):
            continue
        if not dish_is_safe(dish, diet=diet, allergens=allergens)[0]:
            continue
        clean = dict(dish)
        clean["name"] = safe_name(dish["name"], f"Dish {dish['id']}")
        clean["allergens"] = list(dish.get("allergens") or [])  # null -> []
        # Category visual, not a photo of this exact dish.
        clean["image_url"] = dish_image_url(dish, restaurant.get("cuisine"))
        filtered.append(clean)

    filtered.sort(key=lambda d: (-d["rating"], d["price"]))
    cheapest = min((d["price"] for d in filtered), default=None)
    warning = budget_warning(cheapest, max_price)
    if warning is None and hidden_above_budget:
        warning = f"{hidden_above_budget} dishes hidden above your budget Rs {_rs(max_price)}"
    return {
        "restaurant": {
            "id": restaurant["id"],
            "name": display_restaurant_name(restaurant),
            "city": restaurant["city"],
            "cuisine": restaurant["cuisine"],
            "description": safe_description(restaurant.get("description", "")),
            "rating": restaurant["rating"],
            "price_band": restaurant["price_band"],
            "is_open": bool(restaurant.get("is_open")),
            "open_hours": restaurant.get("open_hours"),
            "can_order": bool(restaurant.get("is_open")),
        },
        "dishes": filtered,
        "dish_count": len(filtered),
        "total_dishes_in_dataset": len(menu),
        "budget_warning": warning,
    }
