"""MCP tool functions (exact names from the brief).

Task 2 wires all seven tools to the same core/store logic. The MCP server
transport itself is Task 3; these are the plain Python functions it will
expose, so the rules are identical on every surface.
"""

try:
    from . import core
    from .store import TwiggyStore
except ImportError:  # pragma: no cover
    import core
    from store import TwiggyStore

# Exact tool names required by the brief. Do not rename.
TOOL_NAMES = [
    "search_restaurants",
    "get_menu",
    "add_to_cart",
    "view_cart",
    "preview_order",
    "place_order",
    "get_order_status",
]

# One shared in-memory store. Task 3 (API/MCP transport + eval token) will
# own user creation; reset_store exists for tests and fresh eval runs.
_store = None


def get_store():
    global _store
    if _store is None:
        _store = TwiggyStore()
    return _store


def reset_store(store=None):
    global _store
    _store = store or TwiggyStore()
    return _store


def set_user_profile(user_id, **kwargs):
    """Helper (not an MCP tool): create/update the caller's profile."""
    return get_store().set_profile(user_id, **kwargs)


def search_restaurants(**kwargs):
    return core.search_restaurants(**kwargs)


def get_menu(restaurant_id, **kwargs):
    return core.get_menu(restaurant_id, **kwargs)


def add_to_cart(user_id, dish_id, quantity=1, confirm_budget=False, replace_cart=False):
    return get_store().add_to_cart(
        user_id, dish_id, quantity=quantity,
        confirm_budget=confirm_budget, replace_cart=replace_cart)


def view_cart(user_id):
    return get_store().view_cart(user_id)


def preview_order(user_id):
    return get_store().preview_order(user_id)


def place_order(user_id, confirmation_id=None, confirm_budget=False):
    return get_store().place_order(
        user_id, confirmation_id=confirmation_id, confirm_budget=confirm_budget)


def get_order_status(user_id, order_id):
    return get_store().get_order_status(user_id, order_id)
