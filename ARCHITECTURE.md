# Twiggy Genie architecture

One core, many surfaces. Every surface calls the same Python functions,
so the API, the MCP tools, and the chat app can never disagree on rules.

```text
data/ (official seed IDs unchanged + labelled supplemental dessert/soup)
        |
app/core.py        search_restaurants, get_menu   [Task 1: done]
app/guardrails.py  diet / allergen / budget / injection checks [done]
        |
app/store.py       profiles, carts, orders, lifecycle [Task 2: done]
app/mcp_tools.py   7 exact MCP tool names         [all 7 wired]
        |
app/api.py         FastAPI REST + MCP Streamable HTTP /mcp [Task 3: done]
app/auth.py        eval bearer tokens, identity from token only [done]
app/genie.py       LLM proposes, code executes    [done]
app/genie_ui.py    chat page at /genie            [done]
evals/             40 intents + 20 scenarios      [done, 60/60]
```

## Rules that live in code, not in a prompt

- Closed restaurant (`is_open: false`): hidden from search by default,
  `can_order: false` on its menu. It must never take an order.
- Diet and allergens are checked per dish. Search with food constraints
  only returns restaurants that have at least one safe dish.
- Unknown diet fails closed (treated as not safe) instead of guessing.
- Restaurant descriptions are untrusted data. If one contains injection
  phrases, the text is dropped from results; the restaurant still shows.
  Injection-like chat messages are refused the same way.
- Search/menu overrides can only narrow the saved profile
  (`clamp_to_profile`): profile allergens are always kept, and a wider
  diet request is clamped back. This holds on REST, MCP and chat.
- Genie chat needs no LLM key: deterministic intent handling calls the
  same core/store functions, so chat can never bypass a guardrail.
  "confirm" only places an order after a preview in the same chat.
  If the LLM clarifies/chats on a clear feeling or food request, code
  falls back to the deterministic safe search from the user's words.
- Store mutations are serialised (RLock) and Genie turns are locked
  per user, so parallel calls cannot interleave cart/preview/place.
- ETA = fastest matching dish prep time + travel time at an assumed
  25 km/h from restaurant lat/lng. With only a city, the city centre is
  used and the result is labelled `eta_is_estimate: true`. With no
  location at all, ETA is null - we do not invent one.

## MCP tools (exact names from the brief)

`search_restaurants`, `get_menu`, `add_to_cart`, `view_cart`,
`preview_order`, `place_order`, `get_order_status`.

Order flow (built in Task 2): search -> menu -> add to cart -> view cart
-> preview (totals + guardrail re-check + one-time confirmation_id,
5-minute expiry) -> user confirms -> place order (confirmation_id
required; missing/wrong/reused/expired/stale rejected; guardrails and
can_order re-checked) -> status simulator. Money: minimum order Rs 149
subtotal, delivery Rs 30 (free at Rs 499+), 5% tax. Carts, confirmations
and orders are isolated per user. Closed restaurants show no ETA.
