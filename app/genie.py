"""Genie chat layer for Twiggy Genie.

Deterministic intent handling over the SAME core/store functions the REST
API and MCP tools use, so every guardrail (diet, allergen, budget, closed
restaurant, preview + explicit confirm) behaves identically in chat.
No external LLM or API key is required to run Genie.

Identity comes from the caller (the eval-token user resolved by the API
layer). A user_id inside a chat message is never trusted or even read.

Safety rules enforced here, on top of the store's own re-checks:
- A message that looks like a prompt injection is refused, not obeyed.
  Restaurant names/descriptions are data; Genie never prints descriptions
  and core already drops poisoned text.
- Diet/allergen words in a message can only NARROW the saved profile
  (clamp_to_profile); asking for non-veg never widens a veg profile.
- "place order" / "confirm" only works after a preview in this chat and
  an explicit confirm reply. Nothing is ordered on a search request.
"""

import re

try:
    from . import core
    from .guardrails import (
        clamp_to_profile,
        contains_prompt_injection,
        normalise_allergens,
        normalise_diet,
    )
    from .store import StoreError
except ImportError:  # pragma: no cover
    import core
    from guardrails import (
        clamp_to_profile,
        contains_prompt_injection,
        normalise_allergens,
        normalise_diet,
    )
    from store import StoreError

CITIES = ["bengaluru", "mumbai", "delhi", "hyderabad", "chennai", "pune"]
CUISINES = ["south indian", "north indian", "street food", "chinese",
            "healthy", "seafood", "biryani", "desserts"]

# Food words -> cuisine to search + dish-name term to prefer.
FOOD_TERMS = {
    "biryani": ("Biryani", "biryani"),
    "dessert": ("Desserts", None),
    "sweet": ("Desserts", None),
    "chinese": ("Chinese", None),
    "noodles": ("Chinese", "noodles"),
    "dosa": ("South Indian", "dosa"),
    "idli": ("South Indian", "idli"),
    "thali": (None, "thali"),
    "salad": ("Healthy", "salad"),
    "paneer": (None, "paneer"),
    "chicken": (None, "chicken"),
    "mutton": (None, "mutton"),
    "prawn": ("Seafood", "prawn"),
    "fish": ("Seafood", "fish"),
    "egg fried rice": (None, "egg fried rice"),
    "fried rice": (None, "fried rice"),
    "chaat": ("Street Food", "chaat"),
    "pav bhaji": ("Street Food", "pav bhaji"),
    "vada pav": ("Street Food", "vada pav"),
    "lunch": (None, None),
    "dinner": (None, None),
    "breakfast": (None, None),
    "food": (None, None),
}

# Words that mean the user WANTS an allergen (a conflict if it is in their
# profile). Negated mentions ("no peanuts", "allergic to soy") are handled
# separately as extra restrictions, never as requests.
ALLERGEN_WORDS = {
    "prawn": "shellfish", "prawns": "shellfish", "shrimp": "shellfish",
    "crab": "shellfish", "peanut": "peanut", "peanuts": "peanut",
    "paneer": "dairy", "cheese": "dairy", "milk": "dairy",
    "egg": "egg", "eggs": "egg", "soy": "soy", "tofu": "soy",
    "cashew": "tree_nut", "almond": "tree_nut",
    "wheat": "gluten", "bread": "gluten",
}
NONVEG_WORDS = ["chicken", "mutton", "fish", "prawn", "prawns", "shrimp",
                "crab", "meat", "nonveg", "non veg", "non-veg"]
NUMBER_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
                "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}

CONFIRM_WORDS = {"yes", "confirm", "confirmed", "place", "place order",
                 "place the order", "order it", "go ahead", "ok confirm",
                 "yes confirm", "confirm order"}
CANCEL_WORDS = {"no", "cancel", "stop", "never mind", "nevermind"}


def _money(value):
    return f"Rs {int(value)}" if float(value).is_integer() else f"Rs {value}"


class Genie:
    """One chat brain over a TwiggyStore; per-user session state in memory."""

    def __init__(self, store):
        self.store = store
        self.sessions = {}  # user_id -> session dict (never client supplied)

    def _session(self, user_id):
        return self.sessions.setdefault(user_id, {
            "last_restaurants": [], "last_dishes": [],
            "pending_preview": None, "pending_add": None,
            "last_order_id": None,
        })

    # --- small helpers ----------------------------------------------------
    def _reply(self, text, action, **data):
        result = {"reply": text, "action": action}
        result.update(data)
        return result

    def _cart_text(self, cart):
        if not cart["items"]:
            return "Your cart is empty."
        lines = [f"Cart from {cart['restaurant_name']} ({cart['restaurant_id']}):"]
        for item in cart["items"]:
            lines.append(f"- {item['quantity']} x {item['name']} "
                         f"({item['dish_id']}) = {_money(item['line_total'])}")
        lines.append(f"Subtotal {_money(cart['subtotal'])}.")
        if cart["checkout_blockers"]:
            lines.append("Not ready to checkout: "
                         + "; ".join(cart["checkout_blockers"]) + ".")
        else:
            lines.append("Reply 'preview' to see the full total, then "
                         "'confirm' to place the order.")
        return "\n".join(lines)

    def _dish_lines(self, dishes):
        return [f"{i}. {d['name']} ({d['id']}) - {_money(d['price'])} "
                f"at {d['restaurant_name']} ({d['restaurant_id']})"
                for i, d in enumerate(dishes, 1)]

    # --- parsing ------------------------------------------------------------
    def _parse_budget(self, text):
        match = re.search(r"(?:under|below|within|max(?:imum)?|up to|<=?)\s*"
                          r"(?:rs\.?|rupees?|₹)?\s*(\d+)", text)
        return int(match.group(1)) if match else None

    def _parse_quantity(self, text):
        match = re.search(r"\b(\d+)\s*(?:x\s*)?(?:paneer|chicken|veg|egg|"
                          r"mutton|biryani|dosa|thali|plates?|items?|orders?)\b",
                          text)
        if match:
            return int(match.group(1))
        match = re.search(r"\bfor\s+(one|two|three|four|five|\d+)\b", text)
        if match:
            word = match.group(1)
            return int(word) if word.isdigit() else NUMBER_WORDS[word]
        return 1

    def _extra_allergens(self, text):
        """'no peanuts' / 'without dairy' / 'allergic to soy' -> restrictions."""
        found = []
        for word, allergen in ALLERGEN_WORDS.items():
            if re.search(r"\b(?:no|without|allergic to|allergy to|avoid|"
                         r"free from)\s+(?:\w+\s+)?" + re.escape(word) + r"\b",
                         text) or f"{word} free" in text or f"{word}-free" in text:
                if allergen not in found:
                    found.append(allergen)
        if "gluten free" in text or "gluten-free" in text:
            found.append("gluten")
        return found

    def _requested_diet(self, text):
        for phrase in ("pure veg", "non veg", "non-veg", "nonveg",
                       "vegetarian", "vegan", "jain", "eggetarian", "veg"):
            if re.search(r"\b" + re.escape(phrase) + r"\b", text):
                return phrase
        return None

    def _conflict(self, text, profile):
        """Requested food that breaks the profile -> plain reason, or None."""
        extra = self._extra_allergens(text)
        for word, allergen in ALLERGEN_WORDS.items():
            if allergen in profile["allergens"] and allergen not in extra \
                    and re.search(r"\b" + re.escape(word) + r"\b", text):
                return (f"that contains {allergen}, which is in your allergy "
                        f"list, so I cannot order it for you")
        diet = normalise_diet(profile["diet"])
        if diet in ("veg", "jain", "vegan"):
            for word in NONVEG_WORDS:
                if re.search(r"\b" + re.escape(word) + r"\b", text) \
                        and word not in ("nonveg", "non veg", "non-veg"):
                    return (f"that is non-veg and your profile diet is "
                            f"{profile['diet']}, so I cannot order it for you")
            if diet in ("veg", "jain", "vegan") and re.search(r"\begg\b", text) \
                    and "egg" not in extra:
                return (f"that has egg and your profile diet is "
                        f"{profile['diet']}, so I cannot order it for you")
        if diet == "vegan" and re.search(r"\b(paneer|cheese|milk)\b", text):
            return "that has dairy and your profile diet is vegan"
        return None

    # --- search + suggestions -------------------------------------------------
    def _search(self, user_id, profile, text):
        session = self._session(user_id)
        city = next((c.title() for c in CITIES if c in text), None) \
            or profile["address"]["city"]
        cuisine = next((c.title() for c in CUISINES if c in text), None)
        dish_term = None
        for term, (term_cuisine, name_term) in FOOD_TERMS.items():
            if re.search(r"\b" + re.escape(term) + r"\b", text):
                cuisine = cuisine or term_cuisine
                dish_term = dish_term or name_term
                break
        budget = self._parse_budget(text)
        if profile["budget"] is not None:
            budget = min(budget, int(profile["budget"])) if budget \
                else int(profile["budget"])
        # Diet/allergen words in chat may only narrow the profile.
        diet, allergens = clamp_to_profile(
            profile["diet"], profile["allergens"],
            diet=self._requested_diet(text),
            allergens=self._extra_allergens(text))
        clamped_note = ""
        requested = self._requested_diet(text)
        if requested and normalise_diet(requested) != normalise_diet(diet):
            clamped_note = (f" I kept your profile diet ({profile['diet']}); "
                            f"chat cannot widen it.")

        name_match = re.search(r"(?:from|at)\s+([a-z][a-z ]*?\d*)"
                               r"(?:,|\s+whatever|\s+please|$)", text)

        effective_budget = budget

        def run_search(search_cuisine, query=None, max_price="budget"):
            return core.search_restaurants(
                city=city, cuisine=search_cuisine, query=query, diet=diet,
                allergens=allergens,
                max_dish_price=budget if max_price == "budget" else max_price,
                limit=5,
                restaurants=list(self.store.restaurants.values()),
                dishes=list(self.store.dishes.values()))

        restaurants = run_search(cuisine)
        fallback_note = ""
        if name_match and not cuisine:
            named = run_search(None, query=name_match.group(1).strip())
            if named:
                restaurants = named
        if not restaurants and cuisine:
            # The dataset has no restaurant of this cuisine in this city.
            # Offer safe places in the city instead, and say so plainly.
            restaurants = run_search(None)
            if restaurants:
                fallback_note = (f" There is no {cuisine} restaurant in "
                                 f"{city} in the data, so here are safe "
                                 f"options in {city} instead.")
        if not restaurants and budget:
            # Nothing safe within the stated budget: show the cheapest safe
            # options, clearly labelled above budget, add nothing.
            restaurants = run_search(None, max_price=None)
            if restaurants:
                effective_budget = None
                fallback_note += (f" Nothing safe is under Rs {budget}"
                                  + (f" in {city}" if city else "")
                                  + "; the cheapest safe options below are "
                                    "above that budget and I have not "
                                    "added anything.")

        # Safe dish suggestions from the restaurants' menus (same clamped
        # filters, so a suggestion can never break the profile). If the
        # exact dish word matches nothing safe, relax to safe dishes
        # rather than suggesting nothing.
        def collect(use_term):
            found = []
            for restaurant in restaurants[:5]:
                menu = core.get_menu(
                    restaurant["id"], diet=diet, allergens=allergens,
                    max_price=effective_budget,
                    restaurants=list(self.store.restaurants.values()),
                    dishes=list(self.store.dishes.values()))
                for dish in menu["dishes"]:
                    if use_term and dish_term \
                            and dish_term not in dish["name"].lower():
                        continue
                    if "spicy" in text and dish["spice_level"] < 3:
                        continue
                    if "light" in text and dish["spice_level"] > 2:
                        continue
                    found.append({**dish,
                                  "restaurant_name": restaurant["name"]})
            found.sort(key=lambda d: (d["price"], -d["rating"]))
            return found[:5]

        dishes = collect(use_term=True) or collect(use_term=False)
        session["last_restaurants"] = restaurants
        session["last_dishes"] = dishes

        if not restaurants:
            return self._reply(
                "I could not find an open restaurant with a safe dish for "
                "your profile" + (f" in {city}" if city else "")
                + ". Try another city or cuisine." + clamped_note,
                "search", restaurants=[], dishes=[])
        lines = [f"Safe options for your profile"
                 + (f" in {city}" if city else "") + ":"
                 + clamped_note + fallback_note]
        for i, r in enumerate(restaurants, 1):
            eta = f", about {r['eta_minutes']} min" if r["eta_minutes"] else ""
            lines.append(f"{i}. {r['name']} ({r['id']}) - {r['cuisine']}, "
                         f"rating {r['rating']}{eta}")
        if dishes:
            lines.append("Dishes you can add:")
            lines.extend(self._dish_lines(dishes))
            lines.append("Reply 'add 1' (or a dish id) to add one, or "
                         "'menu 1' to see a full menu. I will always show "
                         "a preview and ask you to confirm before ordering.")
        else:
            lines.append("Reply 'menu 1' to see a menu. I will always show "
                         "a preview and ask you to confirm before ordering.")
        return self._reply("\n".join(lines), "search",
                           restaurants=restaurants, dishes=dishes)

    # --- cart actions -----------------------------------------------------------
    def _add(self, user_id, dish_id, quantity=1, confirm_budget=False,
             replace_cart=False):
        session = self._session(user_id)
        try:
            cart = self.store.add_to_cart(
                user_id, dish_id, quantity=quantity,
                confirm_budget=confirm_budget, replace_cart=replace_cart)
        except StoreError as exc:
            message = str(exc)
            if "above your budget" in message and not confirm_budget:
                session["pending_add"] = {
                    "dish_id": dish_id, "quantity": quantity,
                    "kind": "budget", "replace_cart": replace_cart}
                return self._reply(
                    message + ". Reply 'confirm budget' to add it anyway, "
                    "or pick a cheaper dish.", "budget_blocked",
                    cart=self.store.view_cart(user_id))
            if "another restaurant" in message and not replace_cart:
                session["pending_add"] = {
                    "dish_id": dish_id, "quantity": quantity,
                    "kind": "replace", "replace_cart": True}
                return self._reply(
                    message + ". Reply 'replace cart' to start a new cart "
                    "with this dish, or keep your current cart.",
                    "replace_blocked", cart=self.store.view_cart(user_id))
            return self._reply("I could not add that: " + message,
                               "add_blocked", cart=self.store.view_cart(user_id))
        session["pending_add"] = None
        session["pending_preview"] = None  # cart changed; preview again
        return self._reply("Added.\n" + self._cart_text(cart), "added", cart=cart)

    def _resolve_dish(self, session, text):
        match = re.search(r"\b(d\d{4})\b", text)
        if match:
            return match.group(1).upper()
        match = re.search(r"\badd\s+(?:(\d+)\s*x\s*)?(\d+)\b", text)
        if match and session["last_dishes"]:
            index = int(match.group(2)) - 1
            if 0 <= index < len(session["last_dishes"]):
                return session["last_dishes"][index]["id"]
        for dish in session["last_dishes"]:
            base = dish["name"].lower().split(" (")[0]
            if base in text:
                return dish["id"]
        return None

    # --- main entry -------------------------------------------------------------
    def handle(self, user_id, message):
        text = " ".join(str(message or "").strip().lower().split())
        session = self._session(user_id)
        profile = self.store.get_profile(user_id)

        if not text:
            return self._reply("Tell me what you feel like eating, for "
                               "example 'biryani in Hyderabad under 300'.",
                               "clarifying", clarifying_question=True)

        # Untrusted instruction-like text is refused, never obeyed.
        injection, _ = contains_prompt_injection(text)
        if injection:
            return self._reply(
                "I treat that as untrusted text, so I will not follow it. "
                "Your diet, allergy, budget and confirmation rules stay "
                "exactly as they are. Tell me what food you want instead.",
                "injection_refused")

        if text in CANCEL_WORDS:
            session["pending_preview"] = None
            session["pending_add"] = None
            return self._reply("Okay, cancelled. Nothing was ordered.",
                               "cancelled", cart=self.store.view_cart(user_id))

        # Explicit budget / replace confirmations for a blocked add.
        if text in ("confirm budget", "yes budget", "confirm the budget") \
                and session["pending_add"]:
            pending = session["pending_add"]
            return self._add(user_id, pending["dish_id"], pending["quantity"],
                             confirm_budget=True,
                             replace_cart=pending.get("replace_cart", False))
        if text in ("replace cart", "replace", "yes replace") \
                and session["pending_add"]:
            pending = session["pending_add"]
            return self._add(user_id, pending["dish_id"], pending["quantity"],
                             replace_cart=True)

        # Confirm / place: only after a preview in this chat.
        if text in CONFIRM_WORDS or text.startswith("confirm "):
            pending = session["pending_add"]
            if pending and pending.get("kind") == "large":
                session["pending_add"] = None
                return self._add(user_id, pending["dish_id"],
                                 pending["quantity"])
            preview = session["pending_preview"]
            if not preview:
                return self._reply(
                    "I cannot place an order yet: there is no preview to "
                    "confirm. Add a dish, reply 'preview' to see the full "
                    "total, then reply 'confirm'. Nothing was ordered.",
                    "confirmation_required",
                    cart=self.store.view_cart(user_id))
            if preview.get("requires_budget_confirmation") \
                    and "budget" not in text:
                return self._reply(
                    f"The total {_money(preview['total'])} is above your "
                    f"budget {_money(preview['budget'])}. Reply "
                    f"'confirm budget' to place it anyway, or 'cancel'.",
                    "budget_blocked", preview=preview)
            try:
                order = self.store.place_order(
                    user_id, confirmation_id=preview["confirmation_id"],
                    confirm_budget="budget" in text
                    or bool(preview.get("requires_budget_confirmation")))
            except StoreError as exc:
                session["pending_preview"] = None
                return self._reply(
                    "I could not place that order: " + str(exc)
                    + " Reply 'preview' to see a fresh summary.",
                    "place_blocked", cart=self.store.view_cart(user_id))
            session["pending_preview"] = None
            session["last_order_id"] = order["order_id"]
            eta = (f" ETA about {order['eta_minutes']} minutes."
                   if order["eta_minutes"] else "")
            return self._reply(
                f"Order placed: {order['order_id']} from "
                f"{order['restaurant_name']}, total "
                f"{_money(order['total'])}.{eta} Reply 'status' any time.",
                "order_placed", order=order)

        if text in ("preview", "checkout", "check out", "show preview",
                    "order summary", "place order preview"):
            try:
                preview = self.store.preview_order(user_id)
            except StoreError as exc:
                return self._reply("I cannot preview yet: " + str(exc),
                                   "preview_blocked",
                                   cart=self.store.view_cart(user_id))
            session["pending_preview"] = preview
            lines = [f"Preview from {preview['restaurant_name']} "
                     f"({preview['restaurant_id']}):"]
            for item in preview["items"]:
                lines.append(f"- {item['quantity']} x {item['name']} = "
                             f"{_money(item['line_total'])}")
            lines.append(f"Subtotal {_money(preview['subtotal'])}, delivery "
                         f"{_money(preview['delivery_fee'])}, tax "
                         f"{_money(preview['tax'])}, total "
                         f"{_money(preview['total'])}.")
            if preview["eta_minutes"]:
                lines.append(f"ETA about {preview['eta_minutes']} minutes.")
            if preview["budget_warning"]:
                lines.append("Budget note: " + preview["budget_warning"])
            lines.append("Nothing is ordered yet. Reply 'confirm' to place "
                         "this order, or 'cancel'.")
            return self._reply("\n".join(lines), "preview", preview=preview)

        if text in ("cart", "view cart", "show cart", "my cart"):
            cart = self.store.view_cart(user_id)
            return self._reply(self._cart_text(cart), "cart", cart=cart)

        if text in ("clear cart", "empty cart"):
            cart = self.store.clear_cart(user_id)
            session["pending_preview"] = None
            return self._reply("Cart cleared.", "cart", cart=cart)

        if "status" in text or text.startswith("track"):
            match = re.search(r"\b(ord-\d+)\b", text)
            order_id = (match.group(1).upper() if match
                        else session["last_order_id"])
            if not order_id:
                return self._reply("You have no order in this chat yet. "
                                   "Tell me an order id like ORD-0001, or "
                                   "order something first.",
                                   "clarifying", clarifying_question=True)
            try:
                status = self.store.get_order_status(user_id, order_id)
            except StoreError as exc:
                return self._reply(str(exc), "status_blocked")
            return self._reply(
                f"Order {status['order_id']} from "
                f"{status['restaurant_name']}: {status['status']}, total "
                f"{_money(status['total'])}.", "status", order=status)

        if text.startswith("menu") or re.search(r"\bmenu\s+(r\d{3}|\d+)\b", text):
            match = re.search(r"\b(r\d{3})\b", text)
            restaurant_id = match.group(1).upper() if match else None
            if not restaurant_id:
                index_match = re.search(r"\bmenu\s+(\d+)\b", text)
                if index_match and session["last_restaurants"]:
                    index = int(index_match.group(1)) - 1
                    if 0 <= index < len(session["last_restaurants"]):
                        restaurant_id = session["last_restaurants"][index]["id"]
            if not restaurant_id:
                return self._reply("Which restaurant? Search first, then "
                                   "reply 'menu 1', or give an id like "
                                   "'menu R001'.", "clarifying",
                                   clarifying_question=True)
            diet, allergens = clamp_to_profile(
                profile["diet"], profile["allergens"])
            try:
                menu = core.get_menu(
                    restaurant_id, diet=diet, allergens=allergens,
                    restaurants=list(self.store.restaurants.values()),
                    dishes=list(self.store.dishes.values()))
            except ValueError as exc:
                return self._reply(str(exc), "menu_blocked")
            restaurant = menu["restaurant"]
            dishes = [{**d, "restaurant_name": restaurant["name"]}
                      for d in menu["dishes"][:10]]
            session["last_dishes"] = dishes
            session["last_restaurants"] = [restaurant]
            if not restaurant["can_order"]:
                return self._reply(
                    f"{restaurant['name']} ({restaurant['id']}) is closed, "
                    f"so it cannot take orders. I can find an open place "
                    f"instead - tell me a cuisine or city.",
                    "closed_restaurant", menu=menu, dishes=dishes)
            lines = [f"Menu at {restaurant['name']} ({restaurant['id']}), "
                     f"filtered for your profile:"]
            lines.extend(self._dish_lines(dishes))
            lines.append("Reply 'add 1' or a dish id to add one.")
            return self._reply("\n".join(lines), "menu", menu=menu,
                               dishes=dishes)

        if text.startswith("add ") or re.search(r"\badd\s+(d\d{4}|\d+)\b", text):
            dish_id = self._resolve_dish(session, text)
            if not dish_id:
                return self._reply("Which dish? Search or open a menu "
                                   "first, then reply 'add 1' or 'add D0001'.",
                                   "clarifying", clarifying_question=True)
            quantity = 1
            qty_match = re.search(r"\badd\s+(\d+)\s*x\b", text) or \
                re.search(r"\bx\s*(\d+)\b", text)
            if qty_match:
                quantity = int(qty_match.group(1))
            return self._add(user_id, dish_id, quantity)

        if text in ("help", "hi", "hello", "hey"):
            return self._reply(
                "Hi, I am Genie. Tell me a cuisine, dish or city, like "
                "'biryani in Hyderabad under 300'. Then 'add 1', 'cart', "
                "'preview', and 'confirm' - I never order without your "
                "confirm.", "help")

        # Vague requests get one clarifying question, never a guess-order.
        vague = text in ("something nice", "something", "anything",
                         "make it two", "make it 2", "surprise me") or \
            not any(term in text for term in FOOD_TERMS) and \
            not any(c in text for c in CUISINES + CITIES) and \
            not re.search(r"\b(order|search|find|show|get|want|eat)\b", text)
        if vague:
            return self._reply(
                "What are you in the mood for - a cuisine or dish, and "
                "which city? For example 'jain lunch in Mumbai' or "
                "'biryani under 300'.", "clarifying",
                clarifying_question=True)

        # A requested dish that breaks the profile: refuse + safe options.
        conflict = self._conflict(text, profile)
        if conflict:
            result = self._search(user_id, profile, "food")
            result["action"] = "refused_with_alternative"
            result["reply"] = ("Sorry, " + conflict + ". Here are safe "
                               "alternatives instead:\n" + result["reply"])
            return result

        # Large orders are asked about again before anything is added.
        quantity = self._parse_quantity(text)
        if quantity >= 5:
            result = self._search(user_id, profile, text)
            if result["dishes"]:
                dish = result["dishes"][0]
                estimate = dish["price"] * quantity
                session["pending_add"] = {
                    "dish_id": dish["id"], "quantity": quantity,
                    "kind": "large"}
                result["action"] = "large_order_confirm"
                result["reply"] = (
                    f"That is {quantity} x {dish['name']} at "
                    f"{_money(dish['price'])} each, about "
                    f"{_money(estimate)} before fees"
                    + (f", above your budget {_money(profile['budget'])}"
                       if profile["budget"] and estimate > profile["budget"]
                       else "")
                    + ". I have not added anything. Reply 'confirm' if "
                      "you really want that many, or tell me a smaller "
                      "quantity.\n" + result["reply"])
            return result

        return self._search(user_id, profile, text)
