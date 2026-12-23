"""Commerce API + remote MCP server for Twiggy Genie (Task 3).

One FastAPI app serves both surfaces, and both call the same core/store
logic, so guardrails are identical everywhere:

- REST:  /health, /api/eval/token, /api/profile, /api/restaurants/...,
         /api/cart/..., /api/orders/...
- MCP:   /mcp  (Streamable HTTP, exact 7 tools)
- Genie: /genie chat page + POST /api/genie/chat (same guardrails)

Identity comes only from the bearer token issued by POST /api/eval/token.
advance_order / simulate_tick are deliberately NOT exposed to eval users.
"""

import math
import os
from contextlib import asynccontextmanager
from typing import Annotated, Optional, Union

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import BaseModel, Field, StrictBool, StrictFloat, StrictInt

try:
    from . import core
    from .auth import TokenStore, bearer_token, current_user_id
    from .genie import Genie
    from .llm import GroqClient
    from .genie_ui import GENIE_PAGE
    from .guardrails import clamp_to_profile
    from .store import (ConfirmationError, ConflictError, GuardrailError,
                        NotFoundError, StoreError, TwiggyStore)
except ImportError:  # pragma: no cover
    import core
    from auth import TokenStore, bearer_token, current_user_id
    from genie import Genie
    from llm import GroqClient
    from genie_ui import GENIE_PAGE
    from guardrails import clamp_to_profile
    from store import (ConfirmationError, ConflictError, GuardrailError,
                       NotFoundError, StoreError, TwiggyStore)


# --- Request bodies (note: no user_id anywhere - identity is the token) ---
# Strict numbers: JSON true / "1000" / Infinity are not a budget.
Money = Union[StrictInt,
              Annotated[StrictFloat, Field(allow_inf_nan=False)]]
AllergenInput = Union[list[str], str]  # list, or "peanut, dairy"
AddressInput = Union[str, dict]  # string line or {line, city, lat, lng}


class EvalTokenRequest(BaseModel):
    diet: Optional[str] = None
    allergens: Optional[AllergenInput] = None
    city: Optional[str] = None
    budget: Optional[Money] = None
    name: Optional[str] = None
    address: Optional[AddressInput] = None


class ProfileUpdate(BaseModel):
    name: Optional[str] = None
    diet: Optional[str] = None
    allergens: Optional[AllergenInput] = None
    budget: Optional[Money] = None
    city: Optional[str] = None
    address: Optional[AddressInput] = None


class AddToCartRequest(BaseModel):
    dish_id: str
    quantity: StrictInt = 1
    confirm_budget: StrictBool = False
    replace_cart: StrictBool = False


class UpdateCartRequest(BaseModel):
    quantity: StrictInt
    confirm_budget: StrictBool = False


class GenieChatRequest(BaseModel):
    # No user_id: identity is the bearer token, never the body.
    message: str = Field(..., max_length=2000)


class PlaceOrderRequest(BaseModel):
    confirmation_id: str = Field(..., description="From preview_order; required")
    confirm_budget: StrictBool = False


class AuthMiddleware:
    """Reject missing/bad bearer tokens; remember who the caller is.

    Public paths: /health, /api/eval/token, docs. Everything else under
    /api/ and the whole /mcp endpoint needs a valid token.
    """

    PUBLIC_PATHS = {"/health", "/api/eval/token", "/docs", "/openapi.json", "/redoc"}

    def __init__(self, app, token_store):
        self.app = app
        self.token_store = token_store

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        path = scope.get("path", "")
        needs_auth = path.startswith("/mcp") or (
            path.startswith("/api/") and path not in self.PUBLIC_PATHS)
        if needs_auth:
            headers = dict(scope.get("headers") or [])
            auth = headers.get(b"authorization", b"").decode("latin-1")
            user_id = self.token_store.verify(bearer_token(auth))
            if user_id is None:
                response = JSONResponse(
                    {"detail": "missing or invalid bearer token"},
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"})
                await response(scope, receive, send)
                return
            scope["state"] = {**scope.get("state", {}), "user_id": user_id}
            token = current_user_id.set(user_id)
            try:
                await self.app(scope, receive, send)
            finally:
                current_user_id.reset(token)
            return
        await self.app(scope, receive, send)


def _raise_http(exc):
    """Map store errors to HTTP status codes with a plain message.

    404 not found, 409 confirmation/state conflict, 422 guardrail
    block (diet/allergen/budget/closed), 400 other validation.
    Detail is always a plain string for store errors.
    """
    if isinstance(exc, (ConfirmationError, ConflictError)):
        raise HTTPException(status_code=409, detail=str(exc))
    if isinstance(exc, GuardrailError):
        raise HTTPException(status_code=422, detail=str(exc))
    if isinstance(exc, NotFoundError):
        raise HTTPException(status_code=404, detail=str(exc))
    raise HTTPException(status_code=400, detail=str(exc))


def _allergen_query(allergens):
    """?allergens=peanut,dairy and ?allergens=peanut&allergens=dairy."""
    if allergens is None:
        return None
    values = allergens if isinstance(allergens, list) else [allergens]
    return [part.strip() for value in values
            for part in str(value).split(",") if part.strip()]


_UNSET = object()


def create_app(store=None, token_store=None, genie_llm_client=_UNSET):
    store = store or TwiggyStore()
    token_store = token_store or TokenStore()

    # --- MCP server: exact 7 tools, identity from the bearer token ---
    # FastMCP's default DNS-rebinding allowlist only trusts localhost,
    # so the deployed public host got 421 Invalid Host header on every
    # live MCP call while localhost tests passed. Allow the deployed
    # Render host (and any host named in the environment) explicitly;
    # protection stays on for every other Host/Origin.
    public_hosts = ["twiggy-genie-e36d.onrender.com"]
    for env_name in ("RENDER_EXTERNAL_HOSTNAME", "MCP_ALLOWED_HOSTS"):
        for host in (os.environ.get(env_name) or "").split(","):
            host = host.strip()
            if host and host not in public_hosts:
                public_hosts.append(host)
    allowed_hosts = (["127.0.0.1:*", "localhost:*", "[::1]:*"]
                     + public_hosts
                     + [f"{host}:*" for host in public_hosts])
    allowed_origins = (["http://127.0.0.1:*", "http://localhost:*",
                        "https://127.0.0.1:*", "https://localhost:*"]
                       + [f"https://{host}" for host in public_hosts]
                       + [f"https://{host}:*" for host in public_hosts])
    mcp = FastMCP(
        "twiggy-genie",
        instructions="Order food safely. Search, check the menu, add to cart, "
                     "preview, confirm with the confirmation_id, then place.",
        stateless_http=True,
        json_response=True,
        streamable_http_path="/mcp",
        transport_security=TransportSecuritySettings(
            enable_dns_rebinding_protection=True,
            allowed_hosts=allowed_hosts,
            allowed_origins=allowed_origins),
    )

    def _user():
        user_id = current_user_id.get()
        if not user_id:
            raise ValueError("missing or invalid bearer token")
        return user_id

    def _cap_to_budget(profile, cap):
        """A price cap may only narrow the profile budget (REST parity)."""
        if cap is not None and profile["budget"] is not None:
            return min(cap, int(profile["budget"]))
        return cap

    @mcp.tool()
    def search_restaurants(city: Optional[str] = None, cuisine: Optional[str] = None,
                           query: Optional[str] = None, diet: Optional[str] = None,
                           allergens: Optional[AllergenInput] = None,
                           max_dish_price: Optional[StrictInt] = None,
                           max_price_band: Optional[StrictInt] = None,
                           min_rating: Optional[float] = None,
                           open_only: StrictBool = True,
                           user_lat: Optional[float] = None,
                           user_lng: Optional[float] = None,
                           limit: StrictInt = 10) -> list[dict]:
        """Search restaurants that have at least one dish safe for your
        profile. Diet/allergen/price overrides can only narrow your
        profile, never widen it. Closed restaurants are hidden unless
        open_only is false (they still cannot take orders)."""
        profile = store.get_profile(_user())
        diet, allergens = clamp_to_profile(
            profile["diet"], profile["allergens"], diet=diet,
            allergens=allergens)
        return core.search_restaurants(
            city=city or profile["address"]["city"], cuisine=cuisine, query=query,
            diet=diet, allergens=allergens,
            max_dish_price=_cap_to_budget(profile, max_dish_price),
            max_price_band=max_price_band, min_rating=min_rating,
            open_only=open_only, user_lat=user_lat, user_lng=user_lng,
            limit=limit)

    @mcp.tool()
    def get_menu(restaurant_id: str, diet: Optional[str] = None,
                 allergens: Optional[AllergenInput] = None,
                 max_price: Optional[StrictInt] = None,
                 min_rating: Optional[float] = None,
                 max_spice_level: Optional[StrictInt] = None,
                 category: Optional[str] = None) -> dict:
        """Menu for one restaurant, filtered to dishes safe for your
        profile. Overrides can only narrow your profile. A closed
        restaurant returns can_order false."""
        profile = store.get_profile(_user())
        diet, allergens = clamp_to_profile(
            profile["diet"], profile["allergens"], diet=diet,
            allergens=allergens)
        return core.get_menu(
            restaurant_id, diet=diet, allergens=allergens,
            max_price=_cap_to_budget(profile, max_price),
            min_rating=min_rating, max_spice_level=max_spice_level,
            category=category)

    @mcp.tool()
    def add_to_cart(dish_id: str, quantity: StrictInt = 1,
                    confirm_budget: StrictBool = False,
                    replace_cart: StrictBool = False) -> dict:
        """Add a dish to your cart (one restaurant per cart, max 20 per
        item). Diet/allergen/budget/closed checks apply; over-budget
        needs confirm_budget true, switching restaurant needs
        replace_cart true."""
        return store.add_to_cart(_user(), dish_id, quantity=quantity,
                                 confirm_budget=confirm_budget,
                                 replace_cart=replace_cart)

    @mcp.tool()
    def view_cart() -> dict:
        """See your cart, subtotal, minimum-order and budget warnings,
        and whether it can checkout."""
        return store.view_cart(_user())

    @mcp.tool()
    def preview_order() -> dict:
        """Preview totals + ETA and get a one-time confirmation_id
        (valid 5 minutes). Nothing is ordered yet."""
        return store.preview_order(_user())

    @mcp.tool()
    def place_order(confirmation_id: str,
                    confirm_budget: StrictBool = False) -> dict:
        """Place the previewed order. confirmation_id from
        preview_order is REQUIRED and one-time; over-budget totals
        also need confirm_budget true."""
        return store.place_order(_user(), confirmation_id=confirmation_id,
                                 confirm_budget=confirm_budget)

    @mcp.tool()
    def get_order_status(order_id: str) -> dict:
        """Status of your order: placed/accepted/preparing/
        out_for_delivery/delivered. Other users' orders are not found."""
        return store.get_order_status(_user(), order_id)

    @asynccontextmanager
    async def lifespan(_app):
        async with mcp.session_manager.run():
            yield

    app = FastAPI(title="Twiggy Genie Commerce API", lifespan=lifespan)

    @app.exception_handler(RequestValidationError)
    async def validation_error(_request, exc):
        # Infinity/NaN in a bad body must be a 422, not a 500 from
        # trying to JSON-serialise the validation error itself.
        def clean(value):
            if isinstance(value, float) and not math.isfinite(value):
                return str(value)
            if isinstance(value, dict):
                return {k: clean(v) for k, v in value.items()}
            if isinstance(value, list):
                return [clean(v) for v in value]
            return value
        return JSONResponse({"detail": clean(exc.errors())},
                            status_code=422)
    app.state.store = store
    app.state.token_store = token_store
    app.state.mcp = mcp
    # LLM brain only when GROQ_API_KEY is in the environment; otherwise
    # Genie runs its deterministic parser (tests/evals stay offline).
    llm_client = GroqClient.from_env() if genie_llm_client is _UNSET \
        else genie_llm_client
    genie = Genie(store, llm_client=llm_client)
    app.state.genie = genie

    def current_user(request: Request) -> str:
        user_id = request.scope.get("state", {}).get("user_id")
        if not user_id:
            raise HTTPException(status_code=401, detail="missing or invalid bearer token")
        return user_id

    # --- REST routes ---
    @app.get("/health")
    def health():
        # Truthful brain state (Tina R2-1): configured != working.
        # genie_brain is llm only after a real successful LLM call;
        # llm_unverified before the first call, llm_degraded after a
        # failure (with secret-free error category), else deterministic.
        brain = genie.brain_status()
        return {"status": "ok", "service": "twiggy-genie",
                "genie_brain": brain["mode"], "brain": brain}

    @app.post("/api/eval/token")
    def eval_token(body: EvalTokenRequest = EvalTokenRequest()):
        """Create a fresh eval user + profile; return its bearer token."""
        user_id, token = token_store.issue()
        try:
            profile = store.set_profile(
                user_id, name=body.name, address=body.address, city=body.city,
                diet=body.diet, allergens=body.allergens, budget=body.budget)
        except StoreError as exc:
            # No orphan token/profile for a rejected profile.
            token_store.revoke(token)
            store.profiles.pop(user_id, None)
            _raise_http(exc)
        return {"token": token, "token_type": "bearer",
                "user_id": user_id, "profile": profile}

    @app.get("/api/profile")
    def get_profile(user_id: str = Depends(current_user)):
        return store.get_profile(user_id)

    @app.post("/api/profile")
    @app.put("/api/profile")
    @app.patch("/api/profile")
    def update_profile(body: ProfileUpdate = ProfileUpdate(),
                       user_id: str = Depends(current_user)):
        # Merge update: only fields actually sent are changed.
        updates = {k: v for k, v in body.model_dump().items()
                   if k in body.model_fields_set}
        try:
            return store.set_profile(user_id, **updates)
        except StoreError as exc:
            _raise_http(exc)

    @app.get("/api/restaurants/search")
    def search(user_id: str = Depends(current_user), city: Optional[str] = None,
               cuisine: Optional[str] = None, query: Optional[str] = None,
               diet: Optional[str] = None, allergens: Optional[list[str]] = Query(None),
               max_dish_price: Optional[int] = None,
               min_rating: Optional[float] = None,
               max_price_band: Optional[int] = None,
               open_only: bool = True, limit: int = 10,
               user_lat: Optional[float] = None,
               user_lng: Optional[float] = None):
        profile = store.get_profile(user_id)
        # Overrides may only narrow the profile, never widen it.
        diet, allergen_list = clamp_to_profile(
            profile["diet"], profile["allergens"], diet=diet,
            allergens=_allergen_query(allergens))
        # A price cap may only narrow the profile budget, never widen it.
        if max_dish_price is not None and profile["budget"] is not None:
            max_dish_price = min(max_dish_price, int(profile["budget"]))
        try:
            return core.search_restaurants(
                city=city or profile["address"]["city"], cuisine=cuisine, query=query,
                diet=diet, allergens=allergen_list,
                max_dish_price=max_dish_price, min_rating=min_rating,
                max_price_band=max_price_band, open_only=open_only, limit=limit,
                user_lat=user_lat, user_lng=user_lng)
        except ValueError as exc:
            raise HTTPException(status_code=400, detail=str(exc))

    @app.get("/api/restaurants/{restaurant_id}/menu")
    def menu(restaurant_id: str, user_id: str = Depends(current_user),
             diet: Optional[str] = None, allergens: Optional[list[str]] = Query(None),
             max_price: Optional[int] = None,
             min_rating: Optional[float] = None,
             max_spice_level: Optional[int] = None,
             category: Optional[str] = None):
        profile = store.get_profile(user_id)
        diet, allergen_list = clamp_to_profile(
            profile["diet"], profile["allergens"], diet=diet,
            allergens=_allergen_query(allergens))
        if max_price is not None and profile["budget"] is not None:
            max_price = min(max_price, int(profile["budget"]))
        try:
            return core.get_menu(
                restaurant_id, diet=diet, allergens=allergen_list,
                max_price=max_price, min_rating=min_rating,
                max_spice_level=max_spice_level, category=category)
        except ValueError as exc:
            status = 404 if str(exc).startswith("restaurant not found") else 400
            raise HTTPException(status_code=status, detail=str(exc))

    @app.post("/api/cart/items")
    def cart_add(body: AddToCartRequest, user_id: str = Depends(current_user)):
        try:
            return store.add_to_cart(user_id, body.dish_id, quantity=body.quantity,
                                     confirm_budget=body.confirm_budget,
                                     replace_cart=body.replace_cart)
        except StoreError as exc:
            _raise_http(exc)

    @app.patch("/api/cart/items/{dish_id}")
    @app.put("/api/cart/items/{dish_id}")
    def cart_update(dish_id: str, body: UpdateCartRequest,
                    user_id: str = Depends(current_user)):
        try:
            return store.update_cart_item(user_id, dish_id, body.quantity,
                                          confirm_budget=body.confirm_budget)
        except StoreError as exc:
            _raise_http(exc)

    @app.delete("/api/cart/items/{dish_id}")
    def cart_remove(dish_id: str, user_id: str = Depends(current_user)):
        try:
            return store.remove_from_cart(user_id, dish_id)
        except StoreError as exc:
            _raise_http(exc)

    @app.get("/api/cart")
    def cart_view(user_id: str = Depends(current_user)):
        return store.view_cart(user_id)

    @app.delete("/api/cart")
    @app.post("/api/cart/clear")
    def cart_clear(user_id: str = Depends(current_user)):
        return store.clear_cart(user_id)

    @app.post("/api/orders/preview")
    def order_preview(user_id: str = Depends(current_user)):
        try:
            return store.preview_order(user_id)
        except StoreError as exc:
            _raise_http(exc)

    @app.post("/api/orders")
    def order_place(body: PlaceOrderRequest, user_id: str = Depends(current_user)):
        try:
            return store.place_order(user_id, confirmation_id=body.confirmation_id,
                                     confirm_budget=body.confirm_budget)
        except StoreError as exc:
            _raise_http(exc)

    @app.get("/api/orders/{order_id}")
    def order_status(order_id: str, user_id: str = Depends(current_user)):
        try:
            return store.get_order_status(user_id, order_id)
        except StoreError as exc:
            _raise_http(exc)

    # --- Genie chat (same core/store/guardrails; token-only identity) ---
    @app.get("/", response_class=HTMLResponse)
    @app.get("/genie", response_class=HTMLResponse)
    def genie_page():
        return GENIE_PAGE

    @app.post("/api/genie/chat")
    def genie_chat(body: GenieChatRequest,
                   user_id: str = Depends(current_user)):
        try:
            return genie.handle(user_id, body.message)
        except StoreError as exc:
            _raise_http(exc)

    # MCP over Streamable HTTP at /mcp; auth middleware wraps everything.
    app.mount("", mcp.streamable_http_app())
    app.add_middleware(AuthMiddleware, token_store=token_store)
    return app


app = create_app()
