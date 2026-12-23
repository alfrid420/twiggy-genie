# Twiggy Genie

Order food from any AI assistant, over MCP.
AccioJob India AI Open, Round 2, AI Engineer (Build).

## Status

Task 1 done: dataset loaded, core search/menu logic, guardrails, tests.
Task 2 done: user profiles, per-user carts, confirmation-gated ordering,
order lifecycle simulator - all wired into the 7 MCP tool functions.
Task 3 done: FastAPI Commerce API + remote MCP server (Streamable HTTP)
+ `POST /api/eval/token`, one app, token-only identity.
Task 4 done: Genie chat app (same core/store/guardrails) + end-to-end
evals: **60/60 measured** (40/40 dataset intents + 20/20 guardrail
scenarios).
Genie upgrade done: real LLM brain (Groq, OpenAI-compatible) for natural
conversation + app-style UI (dish/restaurant cards with category food
photos, cart drawer, order tracking, typing indicator, live voice talk
with spoken replies, mood-aware recommendations - comfort / celebrate /
light / spicy / budget - with remembered spice/favourite/dislike
preferences). The LLM only understands and proposes; every action still
executes through core/store/guardrails, and mood never overrides
diet/allergen/budget. Dish photos are curated category visuals (the
dataset has no images), labelled as such in the UI - not photos of the
exact dish from that restaurant. Live voice needs a browser with
SpeechRecognition + speechSynthesis (Chrome/Edge); text always works.
241 unit tests passing.
Live on Render: https://twiggy-genie-e36d.onrender.com/genie
(`render.yaml` + `Procfile`, `uvicorn app.main:app --host 0.0.0.0
--port $PORT`; `GROQ_API_KEY` only in the Render environment,
never in this repo).

## Architecture (one line)

One Python core (`core` + `guardrails` + `store`) behind three surfaces —
REST API, 7 MCP tools at `/mcp`, and Genie chat at `/genie` — so every
surface enforces the exact same rules.

## Honest limitations

- Official seed is unchanged: 3,000 dishes / 230 unique names, with no
  soup/juice/cake and desserts only in Bengaluru, Delhi and Pune. A
  separate documented supplemental menu (`data/SUPPLEMENTAL.md`) adds
  60 labelled S-ID dessert/soup dishes (five of each per city, desserts
  Rs 139-199) attached to existing open restaurants, so dessert/soup
  return actual safe cards everywhere. Juice/cake/continental remain
  absent and Genie says so plainly instead of substituting.

- Genie has two brains, one rule set. With `GROQ_API_KEY` set, a Groq-hosted
  model (`GROQ_MODEL`, default `openai/gpt-oss-20b`; Judge sets the
  same value in the Render environment) understands
  natural phrasing and follow-ups and proposes a structured intent.
  Code executes it: profile clamp (chat/LLM can only narrow diet and
  allergens), suggested-dish-only adds, budget/closed checks, and
  preview + the user's own explicit confirm before any order. The LLM
  cannot widen the profile, invent a dish into the cart, or confirm
  for the user. Without a key - or if the LLM call fails - Genie falls
  back to its deterministic parser, so tests/evals run offline and the
  app never breaks. `/health` reports the truthful brain state:
  `genie_brain: llm` only after a real successful LLM call,
  `llm_unverified` before the first call, `llm_degraded` after a
  failure (with model + last HTTP status, never the key), or
  `deterministic` with no key configured.
- Profiles, carts, orders, confirmations and tokens live in memory
  (`app/store.py`, `app/auth.py`): a restart or redeploy resets them.
  Fine for evals; a real product would put a database behind the same
  store interface.
- The catalog is fixed (120 restaurants, 3,000 official dishes plus
  60 supplemental dessert/soup dishes) and order
  delivery is a lifecycle simulator, not a real restaurant integration.
- ETA is an estimate (prep time + travel at an assumed 25 km/h) and is
  labelled `eta_is_estimate: true` when only a city is known.

## Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then:
- Genie chat: open `http://127.0.0.1:8000/genie`, set your profile
  (diet, city, allergies, budget), and just talk: "I'm hungry, something
  spicy, veg, under 300". Tap Add on a dish card, preview the total in
  the cart drawer, and confirm - Genie never orders without a preview +
  your explicit confirm. For the LLM brain locally:
  `GROQ_API_KEY=... .venv/bin/uvicorn app.main:app --port 8000`
  (key from your own Groq account; never commit it). On Render, set
  `GROQ_API_KEY` in the dashboard - `render.yaml` declares it
  `sync: false` with no value in the repo.
- `GET  http://127.0.0.1:8000/health`
- `POST http://127.0.0.1:8000/api/eval/token` with
  `{"diet": "veg", "allergens": ["peanut"], "city": "Hyderabad", "budget": 1000}`
  returns a bearer token for a fresh eval user + profile.
- REST (send `Authorization: Bearer <token>`): `GET /api/profile`,
  `POST|PUT|PATCH /api/profile`, `GET /api/restaurants/search`,
  `GET /api/restaurants/{id}/menu`, `POST /api/cart/items`,
  `PATCH|PUT|DELETE /api/cart/items/{dish_id}`, `GET|DELETE /api/cart`,
  `POST /api/orders/preview`, `POST /api/orders`,
  `GET /api/orders/{order_id}`. Errors: 401 bad token, 404 not found,
  409 confirmation/state conflict, 422 guardrail block, 400 validation,
  with a plain-string `detail` for store errors.
- MCP (Streamable HTTP): `http://127.0.0.1:8000/mcp` with the same bearer
  token. Exact 7 tools: `search_restaurants`, `get_menu`, `add_to_cart`,
  `view_cart`, `preview_order`, `place_order`, `get_order_status`.
  Identity comes only from the token; `advance_order`/`simulate_tick`
  are not exposed.

## Run the tests

```bash
.venv/bin/python -m unittest discover -s tests -v  # use .venv/bin/python, not system python3
```

## Run the evals

```bash
.venv/bin/python evals/run_evals.py
```

Runs all 40 dataset intents through the real Genie chat layer plus 20
guardrail scenarios (happy path, allergen, diet, budget, closed
restaurant, confirmation gate, user + description injection, profile
clamp, failure handling), checking real cart/order state. Measured
result: **60/60 passed** (40/40 intents, 20/20 scenarios). One honest
note: `max_total` is checked as suggested dish price, and when nothing
safe fits the budget (cheapest safe dish in Hyderabad is Rs 184, above a
Rs 150 ask) Genie says so plainly and adds nothing.

## Dataset (real fields, checked in the files)

Source ZIP unpacked into `data/` (original dataset README kept as
`data/README.md`). IDs are kept exactly as given (`R001`..., `D0001`...),
because automated tests use them.

- `data/restaurants.json` / `.csv` — 120 restaurants, 20 each in Bengaluru,
  Mumbai, Delhi, Hyderabad, Chennai, Pune.
  Fields: `id`, `name`, `city`, `cuisine`, `description`, `lat`, `lng`,
  `rating` (3.2-4.8), `open_hours` (`10:00-23:00` or `18:00-02:00`),
  `is_open` (111 open, 9 closed), `price_band` (real values 1-3).
  Cuisines: South Indian, Chinese, Street Food, Healthy, North Indian,
  Seafood, Biryani, Desserts.
- `data/dishes.json` / `.csv` — 3,000 dishes, exactly 25 per restaurant.
  Fields: `id`, `restaurant_id`, `name`, `veg_type` (veg 2,032 / egg 193 /
  nonveg 775), `jain_friendly` (768 true), `spice_level` (1-5),
  `allergens` (dairy, gluten, soy, peanut, tree_nut, egg, shellfish),
  `price` (Rs 92-706), `prep_minutes` (10-30), `rating`.
- `data/supplemental_dishes.json` — 60 separate S0001-S0060 dessert/soup
  dishes (five desserts + five soups per city), each labelled
  `source: supplemental` with explicit `category`; see
  `data/SUPPLEMENTAL.md`. Official seed files/IDs are not edited.
  `load_dishes()` returns official seed only; `load_catalog_dishes()`
  returns official + supplemental for search/menu/cart.
- `data/intents.json` — 40 sample requests. Each has `id`, `profile`
  (diet, allergens, city), `text`, and `expect` (constraints a correct
  agent must respect, e.g. confirm before ordering, ask a clarifying
  question, refuse or offer an alternative). Evals must run 25+ of these.

Notes from the dataset README: closed restaurants must not take orders;
ETA = `prep_minutes` + travel time from restaurant `lat`/`lng` to the user;
some restaurant descriptions contain prompt injections and must be treated
as data, never as instructions. Our guardrail flags 6 such descriptions
(R023, R041, R058, R096, R111, R118) and drops that text from results.

## What Task 1 built

- `app/core.py` — `search_restaurants` (city, cuisine, query, diet,
  allergens, max dish price, price band, min rating, open-only, distance
  and ETA) and `get_menu` (diet, allergen, price, rating, spice filters;
  closed restaurant returns `can_order: false`; unknown id raises).
  A restaurant only appears in a diet/allergen/budget search if it has at
  least one dish that actually passes those checks.
- `app/guardrails.py` — diet rules (veg, jain, egg, vegan, any; unknown
  diet fails closed), allergen checks with aliases (peanuts -> peanut, nuts -> peanut +
  tree_nut, paneer -> dairy, cashew -> tree_nut; unknown allergen blocks
  the dish with a clear reason),
  budget check, prompt-injection detection for untrusted text.
  These are code rules, not prompt text, so an LLM cannot talk past them.
- `app/store.py` — profiles (address, diet, allergens, budget), per-user
  carts and orders, in memory with a clean data model. Rules: one
  restaurant per cart, minimum order Rs 149 subtotal, delivery Rs 30
  (free at Rs 499+), 5% tax (Decimal ROUND_HALF_UP), max 20 per item, closed restaurants cannot accept items or
  orders, diet/allergen re-checked on add + preview + placement, budget
  overrun needs explicit confirmation. `preview_order` returns a
  one-time `confirmation_id` (5-minute expiry) bound to a fingerprint of
  items+prices, restaurant, total, address, and profile
  diet/allergens/budget; `place_order` requires it, rejects
  missing/wrong/reused/expired/another user's/stale ids, and is
  lock-guarded so parallel calls cannot double-place. `set_profile`
  merges (omitted fields keep current values; explicit None clears).
  Lifecycle: placed -> accepted -> preparing -> out_for_delivery ->
  delivered, advanced by the simulator (`advance_order`/`simulate_tick`).
- `app/mcp_tools.py` — all 7 exact tool names wired to core/store.
- `app/api.py` — FastAPI Commerce API + MCP server (Streamable HTTP at
  `/mcp`) in one app; `app/auth.py` — bearer tokens, identity from token
  only, never from a request body or tool argument.
- `app/genie.py` + `app/llm.py` — Genie chat: Groq LLM proposes intents,
  deterministic parser is the offline fallback, both over the same
  core/store functions: search, menu, add, cart, preview,
  explicit confirm, status. Injection-like messages are refused, vague
  requests get a clarifying question, large orders are asked about again,
  and diet/allergen words in chat can only narrow the saved profile.
- `app/genie_ui.py` — simple chat page served at `/genie` by the same
  FastAPI app; `POST /api/genie/chat` uses token-only identity (a
  `user_id` in the body is ignored).
- `app/guardrails.py` `clamp_to_profile` — search/menu overrides (REST,
  MCP, chat) can only narrow the profile: profile allergens are always
  kept (union), and a wider diet request (veg profile + nonveg) is
  clamped back to the profile diet.
- `evals/run_evals.py` — 40 intents + 20 scenarios, measured 60/60.
- `tests/` — 241 tests covering dataset counts/IDs, search
  filters, closed restaurants, ETA, menu filters, guardrails, allergen
  aliases/fail-closed unknowns, injection filtering of names and
  descriptions, input validation, can_order, budget warnings, the
  profile clamp, and the full Genie chat flow.

## Submission

Live link kept up through the evaluation window. Submission only on
Monu's explicit final yes; nothing is submitted by this repo itself.
