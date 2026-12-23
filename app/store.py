"""User profiles, carts, and orders for Twiggy Genie (Task 2).

In-memory store for now, with a clean data model so a database can replace
the dictionaries later without changing the rules.

Money rules (documented choices, all in rupees):
- Minimum order: Rs 149 subtotal (before fees/tax).
- Delivery fee: Rs 30, free when subtotal is Rs 499 or more.
- Tax: 5% GST on the subtotal, Decimal ROUND_HALF_UP to the nearest rupee
  (Rs 12.50 tax becomes Rs 13, never banker's rounding).
- Total = subtotal + delivery fee + tax.
- Maximum quantity per item: 20.

Safety rules live here in code, not in a prompt:
- One restaurant per cart. Closed restaurants cannot accept items/orders.
- Diet + allergen guardrails are re-checked on every add, at preview,
  and again at placement (a profile or restaurant can change in between).
- Adding past the profile budget needs explicit confirm_budget=True.
- place_order REQUIRES the confirmation_id from preview_order. It is bound
  to a fingerprint of items (with prices) + restaurant + total + address +
  profile diet/allergens/budget. Missing, wrong, reused, expired, another
  user's, or stale (anything in the fingerprint changed after preview)
  confirmation ids are all rejected; preview again.
- set_profile merges: omitted fields keep current values. Clearing a field
  needs an explicit value (diet=None, allergens=None, budget=None, ...).
- Carts, confirmations, and orders are per-user: one user can never see
  or use another user's cart, confirmation, or order.
"""

import copy
import functools
import math
import threading
import time
import uuid
from decimal import ROUND_HALF_UP, Decimal

try:
    from .core import CITY_CENTRES, estimate_eta_minutes, display_restaurant_name, load_catalog_dishes, load_restaurants
    from .guardrails import (
        KNOWN_ALLERGENS,
        budget_warning,
        dish_is_safe,
        normalise_allergens,
        normalise_diet,
        safe_name,
    )
except ImportError:  # pragma: no cover
    from core import CITY_CENTRES, estimate_eta_minutes, display_restaurant_name, load_catalog_dishes, load_restaurants
    from guardrails import (
        KNOWN_ALLERGENS,
        budget_warning,
        dish_is_safe,
        normalise_allergens,
        normalise_diet,
        safe_name,
    )

MIN_ORDER_RS = 149
DELIVERY_FEE_RS = 30
FREE_DELIVERY_ABOVE_RS = 499
TAX_RATE = Decimal("0.05")
MAX_QUANTITY_PER_ITEM = 20
CONFIRMATION_TTL_SECONDS = 300  # preview confirmation is valid for 5 minutes

# Sentinel for set_profile merge semantics: omitted != explicitly cleared.
UNSET = object()

def _rs(value):
    return int(value) if float(value).is_integer() else value


ORDER_STAGES = ["placed", "accepted", "preparing", "out_for_delivery", "delivered"]


class StoreError(ValueError):
    """Base error for cart/order rule breaks. Message is user-safe."""


class GuardrailError(StoreError):
    """Diet/allergen/budget/closed-restaurant block."""


class ConfirmationError(StoreError):
    """Missing, wrong, reused, expired, or stale confirmation_id."""


class NotFoundError(StoreError):
    """Dish / order / profile / cart item does not exist (HTTP 404)."""


class ConflictError(StoreError):
    """State conflict, e.g. another restaurant in cart (HTTP 409)."""


def _check_bool(value, field):
    if not isinstance(value, bool):
        raise StoreError(f"{field} must be true or false")
    return value


def _clean_id(value, field):
    cleaned = str(value or "").strip()
    if not cleaned:
        raise StoreError(f"{field} is required")
    return cleaned


def _locked(method):
    """Serialise store mutations so parallel calls cannot interleave
    cart/preview/place state (RLock: locked methods call view_cart)."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        with self._lock:
            return method(self, *args, **kwargs)
    return wrapper


class TwiggyStore:
    """Profiles + carts + orders, isolated per user_id."""

    def __init__(self, restaurants=None, dishes=None, now_fn=None,
                 confirmation_ttl_seconds=CONFIRMATION_TTL_SECONDS):
        # Copies, so tests can flip is_open to simulate a restaurant closing
        # without touching the dataset files.
        self.restaurants = {r["id"]: dict(r) for r in (restaurants or load_restaurants())}
        self.dishes = {}
        for dish in (dishes or load_catalog_dishes()):
            clean = dict(dish)
            clean["allergens"] = list(dish.get("allergens") or [])  # null -> []
            self.dishes[clean["id"]] = clean
        self.profiles = {}       # user_id -> profile dict
        self.carts = {}          # user_id -> {"restaurant_id":..., "items":{dish_id:qty}}
        self.orders = {}         # order_id -> order dict (with owner user_id)
        self.confirmations = {}  # confirmation_id -> preview record
        self._order_counter = 0
        self._lock = threading.RLock()  # mutations atomic; place included
        self._now = now_fn or time.time
        self.confirmation_ttl_seconds = confirmation_ttl_seconds

    # --- Profiles ---------------------------------------------------------
    @_locked
    def set_profile(self, user_id, name=UNSET, address=UNSET, city=UNSET,
                    lat=UNSET, lng=UNSET, diet=UNSET, allergens=UNSET, budget=UNSET):
        """Create or update a user profile, MERGING with current values.

        Omitted fields keep their current value: a diet-only update preserves
        allergens, budget, and address. Clearing needs an explicit value:
        diet=None, allergens=None (or []), budget=None, name=None,
        address=None. An address dict merges key by key.
        Unknown diet/allergen words are rejected instead of guessed.
        Returns a deep copy; changing it cannot change the stored profile.
        """
        user_id = _clean_id(user_id, "user_id")
        existing = self.profiles.get(user_id) or {
            "user_id": user_id, "name": None,
            "address": {"line": "", "city": None, "lat": None, "lng": None},
            "diet": None, "allergens": [], "budget": None,
        }
        new_name = existing["name"] if name is UNSET else name
        new_diet = existing["diet"] if diet is UNSET else diet
        new_budget = existing["budget"] if budget is UNSET else budget

        if allergens is UNSET:
            clean_allergens = list(existing["allergens"])
        else:
            try:
                clean_allergens = normalise_allergens(allergens)
            except ValueError as exc:
                raise StoreError(str(exc))
        unknown = [a for a in clean_allergens if a not in KNOWN_ALLERGENS]
        if unknown:
            raise StoreError(f"unknown allergen '{unknown[0]}' - cannot verify safety")
        if new_name is not None:
            if not isinstance(new_name, str):
                raise StoreError("name must be a string")
            new_name = new_name.strip() or None
            if new_name and len(new_name) > 100:
                raise StoreError("name must be at most 100 characters")
        if new_diet is not None:
            if not isinstance(new_diet, str) or normalise_diet(new_diet) is None:
                raise StoreError(f"unknown diet '{new_diet}' - cannot verify safety")
            new_diet = new_diet.strip().lower()
        if new_budget is not None:
            if (isinstance(new_budget, bool)
                    or not isinstance(new_budget, (int, float))
                    or not math.isfinite(new_budget) or new_budget <= 0):
                raise StoreError("budget must be a positive number of rupees")
            if new_budget > 100000:
                raise StoreError("budget must be at most Rs 100000")
            if float(new_budget).is_integer():
                new_budget = int(new_budget)

        new_address = dict(existing["address"])
        if address is None:  # explicit clear
            new_address = {"line": "", "city": None, "lat": None, "lng": None}
        elif isinstance(address, dict):
            if "line" in address or "address" in address:
                new_address["line"] = address.get("line") or address.get("address") or ""
            for key in ("city", "lat", "lng"):
                if key in address:
                    new_address[key] = address[key]
        elif address is not UNSET:  # plain string line
            new_address["line"] = address
        if city is not UNSET:
            new_address["city"] = city
        if lat is not UNSET:
            new_address["lat"] = lat
        if lng is not UNSET:
            new_address["lng"] = lng
        if address is not UNSET and address is not None \
                and not isinstance(address, (str, dict)):
            raise StoreError("address must be a string or an object")
        for field in ("line", "city"):
            value = new_address.get(field)
            if value is not None and not isinstance(value, str):
                raise StoreError(f"address {field} must be a string")
            if isinstance(value, str):
                new_address[field] = value.strip() if field == "city" else value
                if field == "city" and not new_address[field]:
                    new_address[field] = None
                elif field == "city":
                    new_address[field] = new_address[field].title()
        if new_address.get("city") and new_address["city"].strip().lower() not in CITY_CENTRES:
            raise StoreError("city must be one of Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune")
        if new_address.get("line") and len(new_address["line"]) > 300:
            raise StoreError("address line must be at most 300 characters")
        if (new_address["lat"] is None) != (new_address["lng"] is None):
            raise StoreError("lat and lng must be given together")
        for field, limit in (("lat", 90), ("lng", 180)):
            value = new_address[field]
            if value is not None and (isinstance(value, bool)
                                      or not isinstance(value, (int, float))
                                      or not math.isfinite(value)
                                      or not -limit <= value <= limit):
                raise StoreError(f"{field} must be a number between {-limit} and {limit}")

        profile = {
            "user_id": user_id,
            "name": new_name,
            "address": new_address,
            "diet": new_diet,
            "allergens": clean_allergens,
            "budget": new_budget,
        }
        self.profiles[user_id] = profile
        return copy.deepcopy(profile)

    def get_profile(self, user_id):
        """Deep copy: callers can never mutate the stored profile."""
        user_id = _clean_id(user_id, "user_id")
        profile = self.profiles.get(user_id)
        if profile is None:
            raise NotFoundError(f"profile not found for user '{user_id}'; create a profile first")
        return copy.deepcopy(profile)

    # --- Cart -------------------------------------------------------------
    def _cart_for(self, user_id):
        return self.carts.setdefault(user_id, {"restaurant_id": None, "items": {}})

    def _check_dish_allowed(self, profile, dish):
        """Guardrail re-check used on add, preview, and placement."""
        restaurant = self.restaurants[dish["restaurant_id"]]
        if not restaurant.get("is_open"):
            raise GuardrailError(
                f"restaurant {restaurant['id']} is closed and cannot accept orders")
        safe, reasons = dish_is_safe(dish, diet=profile["diet"],
                                     allergens=profile["allergens"])
        if not safe:
            human = "; ".join(r.replace("_", " ") for r in reasons)
            raise GuardrailError(
                f"{dish['name']} is not safe for your profile: {human}")

    def _subtotal(self, cart):
        return sum(self.dishes[dish_id]["price"] * qty
                   for dish_id, qty in cart["items"].items())

    @_locked
    def add_to_cart(self, user_id, dish_id, quantity=1, confirm_budget=False,
                    replace_cart=False):
        """Add a dish. Every rule is checked here, every time.

        replace_cart=True is the ONLY way to switch restaurant. ALL checks
        (guardrails, quantity cap, budget on the NEW cart) run BEFORE the
        old cart is touched, so a failed replace leaves the old cart
        identical. Maximum 20 per item.
        """
        _check_bool(confirm_budget, "confirm_budget")
        _check_bool(replace_cart, "replace_cart")
        user_id = _clean_id(user_id, "user_id")
        profile = self.get_profile(user_id)
        dish_id = str(dish_id or "").strip().upper()
        dish = self.dishes.get(dish_id)
        if dish is None:
            raise NotFoundError(f"dish not found: {dish_id}")
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
            raise StoreError("quantity must be a positive whole number")
        if quantity > MAX_QUANTITY_PER_ITEM:
            raise StoreError(f"maximum {MAX_QUANTITY_PER_ITEM} per item")
        self._check_dish_allowed(profile, dish)

        cart = self._cart_for(user_id)
        switching = bool(cart["restaurant_id"]
                         and cart["restaurant_id"] != dish["restaurant_id"])
        if switching and not replace_cart:
            raise ConflictError(
                "cart already has items from another restaurant "
                f"({cart['restaurant_id']}); clear the cart or use replace_cart")
        # Validate against the cart as it WOULD be, before mutating anything.
        base_items = {} if switching else cart["items"]
        if base_items.get(dish_id, 0) + quantity > MAX_QUANTITY_PER_ITEM:
            raise StoreError(f"maximum {MAX_QUANTITY_PER_ITEM} per item")
        base_subtotal = 0 if switching else self._subtotal(cart)
        new_subtotal = base_subtotal + dish["price"] * quantity
        if profile["budget"] is not None and new_subtotal > profile["budget"] \
                and not confirm_budget:
            raise GuardrailError(
                f"adding this takes the cart to Rs {new_subtotal}, above your "
                f"budget Rs {_rs(profile['budget'])}; confirm to continue")
        # All checks passed: only now mutate.
        if switching:
            cart = {"restaurant_id": None, "items": {}}
            self.carts[user_id] = cart
        cart["restaurant_id"] = dish["restaurant_id"]
        cart["items"][dish_id] = cart["items"].get(dish_id, 0) + quantity
        return self.view_cart(user_id)

    @_locked
    def update_cart_item(self, user_id, dish_id, quantity, confirm_budget=False):
        """Set a quantity. quantity=0 removes the item. Maximum 20 per item.

        Same budget gate as add_to_cart: growing the cart past the profile
        budget needs confirm_budget=True, and a blocked update changes
        nothing.
        """
        _check_bool(confirm_budget, "confirm_budget")
        user_id = _clean_id(user_id, "user_id")
        profile = self.get_profile(user_id)
        dish_id = str(dish_id or "").strip().upper()
        if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity < 0:
            raise StoreError("quantity must be a whole number, 0 or more")
        if quantity > MAX_QUANTITY_PER_ITEM:
            raise StoreError(f"maximum {MAX_QUANTITY_PER_ITEM} per item")
        cart = self._cart_for(user_id)
        if dish_id not in cart["items"]:
            raise NotFoundError(f"dish {dish_id} is not in the cart")
        if quantity > 0:
            self._check_dish_allowed(profile, self.dishes[dish_id])
            new_subtotal = (self._subtotal(cart)
                            + self.dishes[dish_id]["price"] * (quantity - cart["items"][dish_id]))
            if profile["budget"] is not None and new_subtotal > profile["budget"] \
                    and not confirm_budget:
                raise GuardrailError(
                    f"this takes the cart to Rs {new_subtotal}, above your "
                    f"budget Rs {_rs(profile['budget'])}; confirm to continue")
            cart["items"][dish_id] = quantity
        else:
            del cart["items"][dish_id]
        if not cart["items"]:
            cart["restaurant_id"] = None
        return self.view_cart(user_id)

    @_locked
    def remove_from_cart(self, user_id, dish_id):
        return self.update_cart_item(user_id, dish_id, 0)

    @_locked
    def clear_cart(self, user_id):
        user_id = _clean_id(user_id, "user_id")
        self.carts[user_id] = {"restaurant_id": None, "items": {}}
        return self.view_cart(user_id)

    def view_cart(self, user_id):
        user_id = _clean_id(user_id, "user_id")
        profile = self.get_profile(user_id)
        cart = self._cart_for(user_id)
        items = []
        for dish_id, qty in sorted(cart["items"].items()):
            dish = self.dishes[dish_id]
            items.append({
                "dish_id": dish_id,
                # Untrusted name text is filtered, never treated as instruction.
                "name": safe_name(dish["name"], f"Dish {dish_id}"),
                "quantity": qty,
                "unit_price": dish["price"],
                "line_total": dish["price"] * qty,
                "allergens": list(dish.get("allergens") or []),
            })
        subtotal = self._subtotal(cart)
        restaurant = self.restaurants.get(cart["restaurant_id"]) if cart["restaurant_id"] else None
        reasons = []
        if not items:
            reasons.append("cart is empty")
        if items and subtotal < MIN_ORDER_RS:
            reasons.append(f"minimum order is Rs {MIN_ORDER_RS}; add Rs {MIN_ORDER_RS - subtotal} more")
        if restaurant is not None and not restaurant.get("is_open"):
            reasons.append("restaurant is closed and cannot accept orders")
        # Profile switch: items added under an old profile may now be
        # unsafe. Checkout blocks with a human reason, never silently.
        for dish_id in cart["items"]:
            dish = self.dishes[dish_id]
            safe, why = dish_is_safe(
                dish, diet=profile["diet"],
                allergens=profile["allergens"])
            if not safe:
                human = "; ".join(r.replace("_", " ") for r in why)
                reasons.append(
                    f"{dish['name']} is no longer safe for your "
                    f"profile ({human}); remove it before checkout")
        return {
            "user_id": user_id,
            "restaurant_id": cart["restaurant_id"],
            "restaurant_name": display_restaurant_name(restaurant)
                               if restaurant else None,
            "can_order": bool(restaurant and restaurant.get("is_open")),
            "items": items,
            "item_count": sum(cart["items"].values()),
            "subtotal": subtotal,
            "min_order_rs": MIN_ORDER_RS,
            "min_order_remaining": max(0, MIN_ORDER_RS - subtotal) if items else MIN_ORDER_RS,
            "budget": profile["budget"],
            "budget_warning": (f"cart subtotal Rs {_rs(subtotal)} is above "
                               f"your budget Rs {_rs(profile['budget'])}"
                               if items and profile["budget"] is not None
                               and subtotal > profile["budget"] else None),
            "can_checkout": not reasons,
            "checkout_blockers": reasons,
        }

    # --- Preview + place ----------------------------------------------------
    def _totals(self, subtotal):
        delivery = 0 if subtotal >= FREE_DELIVERY_ABOVE_RS else DELIVERY_FEE_RS
        # Decimal ROUND_HALF_UP: Rs 12.50 tax -> Rs 13 (not banker's 12).
        tax = int((Decimal(subtotal) * TAX_RATE).quantize(
            Decimal("1"), rounding=ROUND_HALF_UP))
        return delivery, tax, subtotal + delivery + tax

    def _fingerprint(self, profile, cart, total):
        """Everything the user confirmed at preview, as one comparable dict.

        Items include unit prices, so a price change breaks the fingerprint
        even if the cart contents look the same.
        """
        return {
            "restaurant_id": cart["restaurant_id"],
            "items": sorted((dish_id, qty, self.dishes[dish_id]["price"])
                            for dish_id, qty in cart["items"].items()),
            "total": total,
            "address": dict(profile["address"]),
            "diet": profile["diet"],
            "allergens": sorted(profile["allergens"]),
            "budget": profile["budget"],
        }

    def _eta(self, profile, restaurant, cart):
        """ETA from slowest dish prep + travel. Closed -> no ETA at all."""
        if not restaurant.get("is_open"):
            return None, None, False
        prep = max(self.dishes[d]["prep_minutes"] for d in cart["items"])
        lat, lng = profile["address"]["lat"], profile["address"]["lng"]
        is_estimate = False
        if lat is None and profile["address"]["city"]:
            centre = CITY_CENTRES.get(str(profile["address"]["city"]).strip().lower())
            if centre:
                lat, lng = centre
                is_estimate = True
        eta, distance = estimate_eta_minutes(restaurant, prep, lat, lng)
        return eta, distance, is_estimate and eta is not None

    @_locked
    def preview_order(self, user_id):
        """Full summary + a one-time confirmation_id (valid 5 minutes).

        Nothing is ordered yet. The user must confirm this exact summary.
        """
        user_id = _clean_id(user_id, "user_id")
        profile = self.get_profile(user_id)
        cart = self._cart_for(user_id)
        view = self.view_cart(user_id)
        if not view["can_checkout"]:
            raise ConflictError("cannot preview order: " + "; ".join(view["checkout_blockers"]))
        # Re-check every item: profile/restaurant may have changed since add.
        for dish_id in cart["items"]:
            self._check_dish_allowed(profile, self.dishes[dish_id])
        restaurant = self.restaurants[cart["restaurant_id"]]
        subtotal = view["subtotal"]
        delivery, tax, total = self._totals(subtotal)
        eta, distance, eta_is_estimate = self._eta(profile, restaurant, cart)
        over_budget = profile["budget"] is not None and total > profile["budget"]
        confirmation_id = uuid.uuid4().hex
        self.confirmations[confirmation_id] = {
            "user_id": user_id,
            "fingerprint": self._fingerprint(profile, cart, total),
            "expires_at": self._now() + self.confirmation_ttl_seconds,
            "used": False,
        }
        return {
            "confirmation_id": confirmation_id,
            "expires_in_seconds": self.confirmation_ttl_seconds,
            "user_id": user_id,
            "restaurant_id": cart["restaurant_id"],
            "restaurant_name": view["restaurant_name"],
            "can_order": True,
            "items": view["items"],
            "subtotal": subtotal,
            "delivery_fee": delivery,
            "tax": tax,
            "total": total,
            "budget": profile["budget"],
            "budget_warning": (f"total Rs {total} is above your budget Rs {_rs(profile['budget'])}"
                               if over_budget else view["budget_warning"]),
            "requires_budget_confirmation": over_budget,
            "eta_minutes": eta,
            "distance_km": distance,
            "eta_is_estimate": eta_is_estimate,
            "address": dict(profile["address"]),
        }

    def place_order(self, user_id, confirmation_id=None, confirm_budget=False):
        """Place the previewed order. confirmation_id is REQUIRED.

        Rejects missing/wrong/reused/expired/another user's/stale ids, and
        re-checks guardrails + can_order at placement time. A lock makes
        the check-and-place step atomic: the same confirmation_id can
        never place two orders, even from parallel calls.
        """
        with self._lock:
            return self._place_order_locked(user_id, confirmation_id, confirm_budget)

    def _place_order_locked(self, user_id, confirmation_id, confirm_budget):
        _check_bool(confirm_budget, "confirm_budget")
        user_id = _clean_id(user_id, "user_id")
        profile = self.get_profile(user_id)
        if not confirmation_id or not str(confirmation_id).strip():
            raise ConfirmationError(
                "confirmation_id is required; preview the order and confirm it first")
        record = self.confirmations.get(str(confirmation_id).strip())
        if record is None or record["user_id"] != user_id:
            raise ConfirmationError("confirmation_id is not valid for this user")
        if record["used"]:
            raise ConfirmationError("confirmation_id was already used; preview again")
        if self._now() > record["expires_at"]:
            raise ConfirmationError("confirmation_id expired; preview the order again")
        cart = self._cart_for(user_id)
        subtotal = self._subtotal(cart)
        delivery, tax, total = self._totals(subtotal)
        # Fingerprint: items+prices, restaurant, total, address, and profile
        # diet/allergens/budget must all match what the user previewed.
        current = self._fingerprint(profile, cart, total)
        if current != record["fingerprint"]:
            changed = [key for key in current
                       if current[key] != record["fingerprint"].get(key)]
            raise ConfirmationError(
                f"{', '.join(changed)} changed after preview; preview the order again")
        # Final re-checks at placement: closed restaurant, diet, allergens.
        for dish_id in cart["items"]:
            self._check_dish_allowed(profile, self.dishes[dish_id])
        if subtotal < MIN_ORDER_RS:
            raise StoreError(f"minimum order is Rs {MIN_ORDER_RS}")
        if profile["budget"] is not None and total > profile["budget"] and not confirm_budget:
            raise GuardrailError(
                f"total Rs {total} is above your budget Rs {_rs(profile['budget'])}; "
                "confirm the budget to place this order")

        record["used"] = True
        self._order_counter += 1
        order_id = f"ORD-{self._order_counter:04d}"
        view = self.view_cart(user_id)
        restaurant = self.restaurants[cart["restaurant_id"]]
        eta, distance, eta_is_estimate = self._eta(profile, restaurant, cart)
        order = {
            "order_id": order_id,
            "user_id": user_id,
            "restaurant_id": cart["restaurant_id"],
            "restaurant_name": view["restaurant_name"],
            "items": view["items"],
            "subtotal": subtotal,
            "delivery_fee": delivery,
            "tax": tax,
            "total": total,
            "eta_minutes": eta,
            "eta_is_estimate": eta_is_estimate,
            "address": dict(profile["address"]),
            "status": "placed",
            "status_history": [{"status": "placed", "at": self._now()}],
        }
        self.orders[order_id] = order
        self.carts[user_id] = {"restaurant_id": None, "items": {}}  # cart cleared
        return self._public_order(order)

    # --- Order lifecycle ----------------------------------------------------
    def _public_order(self, order):
        # Deep copy: items, address, and history cannot mutate stored state.
        return copy.deepcopy(order)

    def _owned_order(self, user_id, order_id):
        order = self.orders.get(str(order_id or "").strip().upper())
        # Another user's order looks exactly like a missing order: no leaking.
        if order is None or order["user_id"] != user_id:
            raise NotFoundError(f"order not found: {order_id}")
        return order

    def get_order_status(self, user_id, order_id):
        user_id = _clean_id(user_id, "user_id")
        order = self._owned_order(user_id, order_id)
        return {
            "order_id": order["order_id"],
            "status": order["status"],
            "restaurant_id": order["restaurant_id"],
            "restaurant_name": order["restaurant_name"],
            "total": order["total"],
            "eta_minutes": order["eta_minutes"],
            "eta_is_estimate": order["eta_is_estimate"],
            "status_history": [dict(h) for h in order["status_history"]],
        }

    @_locked
    def advance_order(self, user_id, order_id):
        """Owner-checked advance: only the order's owner can move it.

        (In production the restaurant/rider system would do this; here the
        owner check stops one user advancing another user's order.)
        """
        user_id = _clean_id(user_id, "user_id")
        order = self._owned_order(user_id, order_id)
        return self._advance(order)

    def _advance(self, order):
        index = ORDER_STAGES.index(order["status"])
        if index < len(ORDER_STAGES) - 1:
            order["status"] = ORDER_STAGES[index + 1]
            order["status_history"].append({"status": order["status"], "at": self._now()})
        return self.get_order_status(order["user_id"], order["order_id"])

    @_locked
    def simulate_tick(self):
        """Internal simulator: advance every undelivered order by one stage.

        Not exposed as a tool; only the server/simulator calls this.
        """
        return [self._advance(order) for order in list(self.orders.values())
                if order["status"] != "delivered"]
