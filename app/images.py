"""Category food photos for dish/restaurant cards.

The dataset has no images, so dishes are mapped by keyword (then cuisine)
to a curated set of 40 Unsplash photos, every URL verified reachable
(200 image/jpeg) when built. Variants per category are picked by a
stable hash of the dish id, with varied crops, so adjacent cards do
not repeat the same photo. The UI hides a failed image gracefully
behind a warm placeholder, so a blocked photo never breaks a card. These are CATEGORY visuals - appetising photos of that kind
of food - not photos of the exact dish from that restaurant, and the UI
says so. Every dish gets an image; there is always a fallback.
"""
import hashlib

# category -> photo ids (all verified 200 on images.unsplash.com)
_CATEGORY_PHOTOS = {
    "biryani": ["1563379091339-03b21ab4a4f8", "1596560548464-f010549b84d7",
                "1589302168068-964664d93dc0", "1603133872878-684f208fb84b"],
    "south_indian": ["1630383249896-424e482df921",
                     "1589301760014-d929f3979dbc",
                     "1567188040759-fb8a883dc6d8"],
    "pizza": ["1513104890138-7c749659a591", "1574071318508-1cdbab80d002",
              "1565299624946-b28f40a0ae38", "1593560708920-61dd98c46a4e"],
    "burger": ["1568901346375-23c9450c58cd", "1553979459-d2229ba7433b",
               "1571091718767-18b5b1457add"],
    "noodles": ["1585032226651-759b368d7246", "1552611052-33e04de081de",
                "1569718212165-3a8278d5f624"],
    "pasta": ["1621996346565-e3dbc646d9a9", "1473093295043-cdd812d0e601",
              "1551183053-bf91a1d81141"],
    "sandwich": ["1528735602780-2552fd46c7af", "1509722747041-616f39b57569"],
    "healthy": ["1512621776951-a57141f2eefd", "1546069901-ba9599a7e63c",
                "1540420773420-3366772f4999"],
    "soup": ["1547592166-23ac45744acd", "1546069901-ba9599a7e63c"],
    "shake": ["1577805947697-89e18249d767", "1579954115545-a95591f28bfc"],
    "dessert": ["1551024506-0bccd828d307", "1563805042-7684c019e1cb",
                "1488477181946-6428a0291777", "1558961363-fa8fdf82db35"],
    "street": ["1601050690597-df0568f70950", "1567188040759-fb8a883dc6d8",
               "1589301760014-d929f3979dbc"],
    "curry": ["1585937421612-70a008356fbe", "1631452180519-c014fe946bc7",
              "1565557623262-b51c2513a641", "1546833999-b9f581a1996d",
              "1606491956689-2ea866880c84"],
    "seafood": ["1606491956689-2ea866880c84", "1615141982883-c7ad0e69fd62"],
    "rice": ["1603133872878-684f208fb84b", "1596560548464-f010549b84d7"],
    "bread": ["1567188040759-fb8a883dc6d8", "1585937421612-70a008356fbe"],
    "fallback": ["1505253758473-96b7015fcd40", "1585937421612-70a008356fbe",
                 "1565557623262-b51c2513a641"],
}

# keyword in dish name -> category (first match wins, specific first)
_KEYWORD_CATEGORY = [
    ("biryani", "biryani"), ("dosa", "south_indian"),
    ("idli", "south_indian"), ("uttapam", "south_indian"),
    ("pizza", "pizza"), ("burger", "burger"),
    ("noodle", "noodles"), ("hakka", "noodles"),
    ("manchurian", "noodles"), ("fried rice", "rice"),
    ("pasta", "pasta"), ("sandwich", "sandwich"),
    ("salad", "healthy"), ("soup", "soup"),
    ("shake", "shake"), ("smoothie", "shake"), ("juice", "shake"),
    ("cake", "dessert"), ("brownie", "dessert"),
    ("ice cream", "dessert"), ("gulab jamun", "dessert"),
    ("dessert", "dessert"), ("samosa", "street"), ("chaat", "street"),
    ("pav bhaji", "street"), ("vada pav", "street"),
    ("paneer", "curry"), ("thali", "curry"), ("curry", "curry"),
    ("dal", "curry"), ("chicken", "curry"), ("mutton", "curry"),
    ("prawn", "seafood"), ("fish", "seafood"), ("seafood", "seafood"),
    ("egg", "rice"), ("rice", "rice"), ("roti", "bread"),
    ("naan", "bread"), ("paratha", "bread"),
]

_CUISINE_CATEGORY = {
    "biryani": "biryani", "south indian": "south_indian",
    "north indian": "curry", "chinese": "noodles",
    "healthy": "healthy", "street food": "street",
    "seafood": "seafood", "desserts": "dessert",
}

_CROPS = ["crop=entropy", "crop=top", "crop=bottom", "crop=left",
          "crop=right", "crop=focalpoint"]


def _pick(category, seed):
    photos = _CATEGORY_PHOTOS.get(category) or _CATEGORY_PHOTOS["fallback"]
    digest = int(hashlib.md5(str(seed).encode()).hexdigest(), 16)
    photo_id = photos[digest % len(photos)]
    crop = _CROPS[digest % len(_CROPS)]
    return ("https://images.unsplash.com/photo-{}"
            "?auto=format&fit=crop&w=800&h=520&q=72&{}").format(photo_id, crop)


def dish_image_url(dish, cuisine=None):
    """Appetising category photo for a dish. Always returns a URL."""
    name = str(dish.get("name") or "").lower()
    category = None
    for keyword, cat in _KEYWORD_CATEGORY:
        if keyword in name:
            category = cat
            break
    if category is None:
        category = _CUISINE_CATEGORY.get(
            str(cuisine or "").strip().lower(), "fallback")
    return _pick(category, dish.get("id") or name)


def restaurant_image_url(restaurant):
    """Category photo for a restaurant, by cuisine."""
    category = _CUISINE_CATEGORY.get(
        str(restaurant.get("cuisine") or "").strip().lower(), "fallback")
    return _pick(category, restaurant.get("id") or restaurant.get("name"))
