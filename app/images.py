"""Cooked-food category photos for dish/restaurant cards.

The dataset has no images, so each base dish maps to a cooked, plated
photo category (never raw fish/crab or raw ingredients), with several
variants picked by a stable hash of base dish + dish id + restaurant,
so adjacent cards do not repeat the same photo. Sources are curated
Unsplash photos plus a few Wikimedia Commons cooked-dish photos
(crab curry, fish fry, prawn curry, dosa, paneer butter masala),
all verified reachable when added. These are CATEGORY visuals -
appetising photos of that kind of cooked food - not photos of the
exact dish from that restaurant, and the UI says so. Every dish gets
an image; there is always a cooked fallback.
"""
import hashlib
import re

_WIKI = "https://upload.wikimedia.org/wikipedia/commons/"
_COOKED_WIKI = {
    "crab": _WIKI + "thumb/3/39/Tamilnadu_Naddu_Kolambhu.jpg/"
                    "1280px-Tamilnadu_Naddu_Kolambhu.jpg",
    "fish1": _WIKI + "thumb/7/77/Amritsari_Fried_Fish.JPG/"
                     "1280px-Amritsari_Fried_Fish.JPG",
    "fish2": _WIKI + "thumb/a/ae/Traditional_Fish_Fry.JPG/"
                     "1280px-Traditional_Fish_Fry.JPG",
    "prawn1": _WIKI + "thumb/3/3f/Bangladeshi_Prawn_Curry.jpg/"
                      "500px-Bangladeshi_Prawn_Curry.jpg",
    "prawn2": _WIKI + "4/4d/Shrimp_curry_on_plate.jpg",
    "dosa1": _WIKI + "thumb/5/5b/Masaale_dose_Ananda_Bhavan_Lalbagh_"
                     "bengaluru.jpg/1280px-Masaale_dose_Ananda_Bhavan_"
                     "Lalbagh_bengaluru.jpg",
    "dosa2": _WIKI + "thumb/4/49/Masala_Dosa_as_served_in_Tamil_Nadu%2C"
                     "India.JPG/960px-Masala_Dosa_as_served_in_Tamil_"
                     "Nadu%2CIndia.JPG",
    "paneer": _WIKI + "thumb/9/9a/An_aesthetic_Panner_Butter_Masala.jpg/"
                      "500px-An_aesthetic_Panner_Butter_Masala.jpg",
    # Exact-dish Commons photos (Tina: sorbet=cookies, soup=salad/egg,
    # yogurt=pizza, dosa=idli). Special:FilePath serves a thumbnail.
    "sorbet": "https://commons.wikimedia.org/wiki/Special:FilePath/"
              "Mango%20sticky%20rice%20with%20mango%20pudding%20and%20"
              "mango%20ice%20cream.jpg?width=800",
    "yogurt": "https://commons.wikimedia.org/wiki/Special:FilePath/"
              "Yogurt%2C%20fruit%2C%20granola%20bowl%20(34999358091).jpg?width=800",
    "mousse": "https://commons.wikimedia.org/wiki/Special:FilePath/"
              "Chocolate%20mousse.jpg?width=800",
    "tomato_soup": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                   "Tomato%20soup%20(12840946455).jpg?width=800",
    "veg_soup": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                "Wintermelonsoup.jpg?width=800",
    "corn_soup": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                 "Vegan%20Garden%20Corn%20Chowder%20with%20Chives%20"
                 "(14293935184).jpg?width=800",
    "khichdi": "https://commons.wikimedia.org/wiki/Special:FilePath/"
               "Khichdi%20with%20papad%20and%20pickle.jpg?width=800",
    "millet_khichdi": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                      "Kodo%20millet%20khichdi.jpg?width=800",
    "upma": "https://commons.wikimedia.org/wiki/Special:FilePath/"
            "Bowl%20of%20delicious%20upma%20(6005013773).jpg?width=800",
    "idli": "https://commons.wikimedia.org/wiki/Special:FilePath/"
            "Idli%20with%20sambar.jpg?width=800",
    "quinoa_salad": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                    "Quinoa%20Salad%20(5045982815).jpg?width=800",
    "paneer_salad": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                    "Indigo%20Delhi%20to%20Dibrugarh%20flight%20diabetic%20"
                    "meal%20-%20Paneer%20tikka%20and%20salad.jpg?width=800",
    "sprouts_salad": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                     "Sprouts%20salad.jpg?width=800",
    "bean_soup": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                 "Veg-bean%20soup.jpg?width=800",
    "lentil_soup": "https://commons.wikimedia.org/wiki/Special:FilePath/"
                   "Red%20lentil%20%26%20preserved%20lemon%20soup%20"
                   "bowl.jpg?width=800",
    "chicken_soup": "https://images.unsplash.com/photo-"
                    "1547592166-23ac45744acd?auto=format&fit=crop"
                    "&w=800&h=520&q=72&crop=entropy",
}

# category -> cooked photo ids/URLs (all verified reachable)
_CATEGORY_PHOTOS = {
    # No 1603133872878 here: it reads as noodles/fried-rice, and
    # Paneer Biryani cards showed it (Tina browser FAIL).
    "biryani": ["1563379091339-03b21ab4a4f8", "1596560548464-f010549b84d7",
                "1589302168068-964664d93dc0", "1565557623262-b51c2513a641",
                "1631452180519-c014fe946bc7", "1585937421612-70a008356fbe",
                "1546833999-b9f581a1996d"],
    "dosa": [_COOKED_WIKI["dosa1"], _COOKED_WIKI["dosa2"]],
    "south_indian": [_COOKED_WIKI["idli"], _COOKED_WIKI["upma"],
                     _COOKED_WIKI["dosa1"], _COOKED_WIKI["dosa2"]],
    "pizza": ["1513104890138-7c749659a591", "1574071318508-1cdbab80d002",
              "1565299624946-b28f40a0ae38", "1593560708920-61dd98c46a4e"],
    "burger": ["1568901346375-23c9450c58cd", "1553979459-d2229ba7433b",
               "1571091718767-18b5b1457add"],
    "noodles": ["1585032226651-759b368d7246", "1552611052-33e04de081de",
                "1569718212165-3a8278d5f624"],
    "chinese": ["1585032226651-759b368d7246", "1569718212165-3a8278d5f624",
                "1552611052-33e04de081de", "1603133872878-684f208fb84b"],
    "pasta": ["1621996346565-e3dbc646d9a9", "1473093295043-cdd812d0e601",
              "1551183053-bf91a1d81141"],
    "wrap": ["1528735602780-2552fd46c7af", "1509722747041-616f39b57569",
             "1565299624946-b28f40a0ae38"],
    # Prepared bowls only - no raw-ingredient flat-lays.
    "healthy_cooked": ["1512621776951-a57141f2eefd",
                       "1546069901-ba9599a7e63c",
                       _COOKED_WIKI["quinoa_salad"]],
    "grilled": ["1546833999-b9f581a1996d", "1546069901-ba9599a7e63c",
                "1512621776951-a57141f2eefd"],
    "soup": [_COOKED_WIKI["tomato_soup"], _COOKED_WIKI["veg_soup"],
             _COOKED_WIKI["bean_soup"], _COOKED_WIKI["lentil_soup"],
             "1547592166-23ac45744acd"],
    "shake": ["1577805947697-89e18249d767", "1579954115545-a95591f28bfc"],
    "dessert": [_COOKED_WIKI["sorbet"], _COOKED_WIKI["yogurt"],
                _COOKED_WIKI["mousse"], "1563805042-7684c019e1cb",
                "1488477181946-6428a0291777"],
    "street": ["1601050690597-df0568f70950", "1567188040759-fb8a883dc6d8",
               "1528735602780-2552fd46c7af", "1585937421612-70a008356fbe"],
    # No biryani photo (1563379091339) in curry/thali pools: Veg
    # Thali cards showed biryani (Tina browser FAIL).
    "curry": ["1585937421612-70a008356fbe", "1631452180519-c014fe946bc7",
              "1565557623262-b51c2513a641", "1546833999-b9f581a1996d"],
    "thali": ["1585937421612-70a008356fbe", "1631452180519-c014fe946bc7",
              "1567188040759-fb8a883dc6d8", "1546833999-b9f581a1996d"],
    "paneer": [_COOKED_WIKI["paneer"], "1585937421612-70a008356fbe",
               "1631452180519-c014fe946bc7", "1565557623262-b51c2513a641"],
    "chicken_curry": ["1585937421612-70a008356fbe",
                      "1631452180519-c014fe946bc7",
                      "1546833999-b9f581a1996d"],
    # Cooked seafood only: crab curry / fish fry / prawn curry plates.
    # The old raw-fish-market photo is deliberately gone.
    "seafood_crab": [_COOKED_WIKI["crab"], "1606491956689-2ea866880c84",
                     "1546833999-b9f581a1996d"],
    "seafood_fish": [_COOKED_WIKI["fish1"], _COOKED_WIKI["fish2"],
                     "1606491956689-2ea866880c84"],
    "seafood_prawn": [_COOKED_WIKI["prawn1"], _COOKED_WIKI["prawn2"],
                      "1606491956689-2ea866880c84"],
    "rice": ["1603133872878-684f208fb84b", "1596560548464-f010549b84d7",
             "1589302168068-964664d93dc0"],
    "bread": ["1567188040759-fb8a883dc6d8", "1585937421612-70a008356fbe",
              "1528735602780-2552fd46c7af"],
    "cake": ["1558961363-fa8fdf82db35", "1488477181946-6428a0291777",
             "1551024506-0bccd828d307", "1563805042-7684c019e1cb"],
    "juice": ["1577805947697-89e18249d767", "1579954115545-a95591f28bfc",
              "1551024506-0bccd828d307"],
    "salad": ["1512621776951-a57141f2eefd", "1546069901-ba9599a7e63c",
              _COOKED_WIKI["quinoa_salad"], _COOKED_WIKI["sprouts_salad"]],
    "breakfast": ["1567188040759-fb8a883dc6d8", "1630383249896-424e482df921",
                  "1528735602780-2552fd46c7af", "1589301760014-d929f3979dbc"],
    "continental": ["1621996346565-e3dbc646d9a9", "1513104890138-7c749659a591",
                    "1568901346375-23c9450c58cd", "1528735602780-2552fd46c7af"],
    "snack": ["1601050690597-df0568f70950", "1567188040759-fb8a883dc6d8",
              "1528735602780-2552fd46c7af", "1585937421612-70a008356fbe"],
    "fallback": ["1585937421612-70a008356fbe", "1565557623262-b51c2513a641",
                 "1563379091339-03b21ab4a4f8", "1603133872878-684f208fb84b"],
}

# keyword in dish name -> category (specific first, dataset dishes first)
_KEYWORD_CATEGORY = [
    ("crab", "seafood_crab"), ("fish fry", "seafood_fish"),
    ("prawn", "seafood_prawn"), ("fish", "seafood_fish"),
    ("seafood", "seafood_prawn"),
    ("grilled chicken", "grilled"), ("kathi roll", "wrap"),
    ("paneer tikka salad", "salad"), ("khichdi", "rice"),
    ("quinoa", "salad"), ("millet", "rice"),
    ("sprouts", "salad"), ("salad", "salad"),
    ("dosa", "dosa"), ("idli", "south_indian"),
    ("uttapam", "south_indian"), ("upma", "south_indian"),
    ("medu vada", "south_indian"),
    ("biryani", "biryani"),
    ("chilli paneer", "chinese"), ("manchurian", "chinese"),
    ("kung pao", "chinese"), ("noodle", "noodles"),
    ("hakka", "noodles"), ("fried rice", "rice"),
    ("pav bhaji", "street"), ("bhel", "street"),
    ("pani puri", "street"), ("vada pav", "street"),
    ("dabeli", "street"), ("samosa", "street"), ("chaat", "street"),
    ("peanut chikki", "dessert"), ("gulab jamun", "dessert"),
    ("rasmalai", "dessert"), ("fruit custard", "dessert"),
    ("sorbet", "dessert"), ("payasam", "dessert"),
    ("baked yogurt", "dessert"), ("chocolate mousse", "dessert"),
    ("cream cup", "dessert"),
    ("brownie", "dessert"), ("cake", "dessert"),
    ("ice cream", "dessert"), ("dessert", "dessert"),
    ("paneer butter", "paneer"), ("kadai paneer", "paneer"),
    ("paneer", "paneer"), ("dal makhani", "curry"),
    ("chole", "curry"), ("butter chicken", "chicken_curry"),
    ("chettinad chicken", "chicken_curry"),
    ("rogan josh", "curry"), ("thali", "thali"),
    ("aloo paratha", "bread"), ("paratha", "bread"),
    ("naan", "bread"), ("roti", "bread"),
    ("jeera rice", "rice"), ("lemon rice", "rice"),
    ("pizza", "pizza"), ("burger", "burger"), ("pasta", "pasta"),
    ("sandwich", "wrap"), ("soup", "soup"), ("shake", "shake"),
    ("smoothie", "shake"), ("juice", "shake"),
    ("chicken", "chicken_curry"), ("mutton", "curry"),
    ("curry", "curry"), ("dal", "curry"), ("egg", "rice"),
    ("rice", "rice"),
]

_CUISINE_CATEGORY = {
    "biryani": "biryani", "south indian": "south_indian",
    "north indian": "curry", "chinese": "chinese",
    "healthy": "healthy_cooked", "street food": "street",
    "seafood": "seafood_prawn", "desserts": "dessert",
}

_CROPS = ["crop=entropy", "crop=top", "crop=bottom", "crop=left",
          "crop=right", "crop=focalpoint"]


def _pick(category, seed):
    photos = _CATEGORY_PHOTOS.get(category) or _CATEGORY_PHOTOS["fallback"]
    digest = int(hashlib.md5(str(seed).encode()).hexdigest(), 16)
    photo = photos[digest % len(photos)]
    if photo.startswith("https://"):
        return photo
    crop = _CROPS[digest % len(_CROPS)]
    return ("https://images.unsplash.com/photo-{}"
            "?auto=format&fit=crop&w=800&h=520&q=72&{}").format(photo, crop)


def dish_image_url(dish, cuisine=None):
    """Cooked category photo for a dish. Always returns a URL."""
    # Supplemental dessert/soup cards in one city must not collapse to
    # two cards through photo-hash collisions: their consecutive S IDs
    # rotate deterministically through the category photo pool.
    category = str(dish.get("category") or "").strip().lower()
    name_lower = str(dish.get("name") or "").lower()
    exact = (
        ("millet khichdi", "millet_khichdi"), ("khichdi", "khichdi"),
        ("paneer tikka salad", "paneer_salad"),
        ("quinoa", "quinoa_salad"), ("sprouts", "sprouts_salad"),
        ("upma", "upma"), ("idli", "idli"),
        ("sorbet", "sorbet"), ("baked yogurt", "yogurt"),
        ("chocolate mousse", "mousse"),
        ("tomato basil soup", "tomato_soup"),
        ("clear vegetable soup", "veg_soup"),
        ("sweet corn soup", "corn_soup"),
        ("egg drop soup", "bean_soup"),
        ("chicken clear soup", "chicken_soup"),
    )
    for term, key in exact:
        if term in name_lower:
            return _COOKED_WIKI[key]
    if dish.get("source") == "supplemental" and category in _CATEGORY_PHOTOS:
        photos = _CATEGORY_PHOTOS[category]
        try:
            index = int(str(dish.get("id") or "S0")[1:]) % len(photos)
        except ValueError:
            index = 0
        photo = photos[index]
        if photo.startswith("https://"):
            return photo
        return ("https://images.unsplash.com/photo-{}"
                "?auto=format&fit=crop&w=800&h=520&q=72&crop=entropy"
                ).format(photo)
    name = str(dish.get("name") or "").lower()
    base = re.sub(r"\s*\(.*", "", name).strip()
    category = None
    for keyword, cat in _KEYWORD_CATEGORY:
        if keyword in name:
            category = cat
            break
    if category is None:
        category = _CUISINE_CATEGORY.get(
            str(cuisine or "").strip().lower(), "fallback")
    seed = "{}|{}|{}".format(base, dish.get("id") or "",
                             dish.get("restaurant_id") or "")
    return _pick(category, seed)


def restaurant_image_url(restaurant):
    """Cooked category photo for a restaurant, by cuisine."""
    category = _CUISINE_CATEGORY.get(
        str(restaurant.get("cuisine") or "").strip().lower(), "fallback")
    return _pick(category, "{}|{}".format(
        restaurant.get("id") or "", restaurant.get("name") or ""))
