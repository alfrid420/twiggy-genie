# Twiggy Genie

**Order food from any AI assistant, over MCP.**

One shop, two doors. Humans order through the Genie chat website. AI assistants order through an MCP server. Both doors lead to the same Python core, so the same safety rules apply everywhere.

**Live:** https://twiggy-genie-e36d.onrender.com/genie
**MCP endpoint:** `https://twiggy-genie-e36d.onrender.com/mcp`
**Proof:** 253 unit tests · evals 60/60 · exact 7 MCP tools

Built for the AccioJob India AI Open, Round 2 — AI Engineer (Build).

## How it works

```
Human  ->  Genie chat website  --\
                                    >--  one core: search, cart, orders, guardrails
AI     ->  MCP server (7 tools) --/
```

The LLM only understands and proposes. Code executes. Diet, allergen, budget and closed-restaurant checks are code rules, not prompt text, so an AI cannot talk past them.

## The 7 MCP tools

| Tool | What it does |
|---|---|
| `search_restaurants` | Find restaurants by city, cuisine, diet, allergens, budget |
| `get_menu` | Menu with diet, allergen, price and spice filters |
| `add_to_cart` | Add a suggested dish, re-checked against your profile |
| `view_cart` | See cart and totals |
| `preview_order` | Bill preview plus a one-time confirmation id |
| `place_order` | Place the order — only with that confirmation id |
| `get_order_status` | Track the order lifecycle |

Identity comes only from the eval token (`POST /api/eval/token`), never from the request body. Chat can only narrow your saved profile, never widen it.

## Safety, in code

- Allergen and diet checks on add, preview and placement — unknown allergens fail closed
- Budget overrun needs your explicit confirmation
- One-time confirmation id bound to items, prices and profile; reused or stale ids are rejected
- Prompt injections hiding in restaurant descriptions are treated as data and dropped
- Genie never orders without a preview plus your explicit confirm

## Try the MCP door yourself

```bash
pip install httpx
python mcp_client_demo.py
```

An outside program connects to the live MCP server, lists the exact 7 tools, and searches restaurants — no website involved.

## Run locally

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Then open `http://127.0.0.1:8000/genie` and just talk: *"I'm hungry, something spicy, veg, under 300."*

With `GROQ_API_KEY` set, a Groq-hosted model understands natural phrasing and proposes intents. Without a key, a deterministic parser takes over, so tests and evals run fully offline and the app never breaks. `/health` always reports the truthful brain state.

## Tests and evals

```bash
.venv/bin/python -m unittest discover -s tests   # 253 tests
.venv/bin/python evals/run_evals.py             # 60/60: 40 intents + 20 guardrail scenarios
```

## Data

Official seed, unchanged: 120 restaurants, 3,000 dishes, 40 intents across 6 cities. The seed has no dessert or soup in most cities, so a separate labelled supplemental menu (`data/SUPPLEMENTAL.md`) adds 60 dessert/soup dishes. Seed IDs are never edited.

## Honest limitations

- Carts and orders live in memory; a restart resets them. Fine for evals — a real product would use a database.
- Delivery is a lifecycle simulator, not a real restaurant integration. ETA is labelled as an estimate.
- Dish photos are category visuals, labelled as such, because the dataset has no images.
- Money rules: minimum order Rs 149, delivery Rs 30 (free at Rs 499+), 5% tax.

## Submission

Live link stays up through the evaluation window. Nothing is submitted by this repo itself.
