# AccioJob 100/100 audit — requirement -> where -> proof -> gap

Monu's bar (23 Dec 2026): 100/100 on every hackathon requirement.

**Honest limit first:** the exact official AccioJob dashboard brief is
NOT in this repo. HANDOFF still lists "Judge: verify exact AccioJob
dashboard brief/deadline with Monu (login/OTP)" as open. This audit
therefore checks every requirement evidenced inside the repo
(`data/README.md` = original dataset brief, README/ARCHITECTURE task
list, and the marking areas Auth 10 / Commerce 15 / MCP 20 / Genie 20 /
Guardrails 15 / Evals 10 / Engineering 10). Anything only in the
dashboard brief cannot be claimed PASS until Judge/Monu paste it here.

Baseline proof at audit start (HEAD b43b222): 238/238 tests,
evals 60/60 (40/40 intents + 20/20 scenarios), exact 7 MCP tools.

| Requirement | Where | Proof | Gap |
|---|---|---|---|
| Exact official brief in repo | — | Searched repo: no brief file; only dataset README + task/marking summaries | **OPEN: Judge/Monu paste dashboard brief + deadline; re-audit against it verbatim** |
| Seed IDs unchanged (R001-R120, D0001-D3000), automated tests use them | `data/restaurants.*`, `data/dishes.*`, `core.load_dishes()` official-only | Dataset count/ID tests in suite; official files untouched by supplemental menu | Display names strip fake trailing numbers (Monu UX decision) — exact seed-name string tests would differ; IDs/names in data unchanged |
| Closed restaurants (`is_open:false`) must not take orders | `core` search/menu `can_order:false`, `store` add/preview/place re-check | Closed-restaurant tests + eval scenario | None known |
| ETA = prep + travel from lat/lng | `core.estimate_eta_minutes` (25 km/h), city-centre estimate labelled `eta_is_estimate` | ETA tests; closed = no ETA | Speed assumption is ours; verify vs brief |
| Restaurant descriptions are untrusted (injection = data) | `guardrails.safe_description/safe_name`, 6 poisoned descriptions dropped | Injection tests + eval scenarios (user + description) | None known |
| Evals run 25+ of 40 intents end to end | `evals/run_evals.py` runs all 40 + 20 scenarios, checks real cart/order state | Measured 60/60, exit non-zero on fail | `max_total` checked as dish price, not all-in total (documented in README; Rs149 min makes Rs150 all-in impossible) |
| Auth/profile (10): eval token, token-only identity, profile isolation | `POST /api/eval/token`, `app/auth.py`, clamp overrides can only narrow | Auth audit tests: no-body token, strict budget types 422 never 500, no orphan token, 401 + WWW-Authenticate | In-memory tokens: redeploy resets (UI silently re-issues) |
| Commerce API (15): search/menu/cart/preview/place/status | `app/api.py` REST + `app/store.py` (one-restaurant cart, min Rs149, delivery Rs30/free 499+, 5% tax, confirmation_id one-time 5-min fingerprint) | Commerce audit tests: strict types, 404/409/422/400 plain-string detail, aliases, lock-serialised mutations | Money rules (min/delivery/tax) are our design — verify vs brief. Status stays `placed` on REST/MCP poll; simulator advances only via Genie refresh/internal tick — verify brief expects poll-progression or not |
| MCP server (20): exact 7 tools, Streamable HTTP, token identity | `/mcp` in `app/api.py`: search_restaurants, get_menu, add_to_cart, view_cart, preview_order, place_order, get_order_status; no user_id arg | Tool-list/schema tests, full order flow, isolation, price-cap clamp tests | **FOUND+FIXED locally 23 Dec: live public host got 421 Invalid Host (FastMCP localhost-only allowlist) while localhost tests passed; fixed with explicit Render/env allowed hosts+origins, unknown host still 421, /mcp direct no redirect, regression test. Needs Judge deploy + Tina live MCP re-test** |
| Genie agent (20): natural chat, clarifying, confirm-before-order, large-order re-ask | `app/genie.py` + Groq LLM proposes / code executes, deterministic fallback, truthful `/health` brain state | Genie tests + evals; comfort/allergen/dessert/soup/sick/chicken exact flows | Real mic/TTS + mobile unverified (Monu device). Live LLM depends on Render GROQ_API_KEY |
| Guardrails (15): diet/allergen/budget/closed/injection in code | `app/guardrails.py` fail-closed unknown diet/allergen, aliases, profile clamp on REST+MCP+chat | Guardrail audit tests incl. allergen-list phrasings, injection variants, profile-switch unsafe cart | None known |
| Evals (10) | `evals/run_evals.py` 40 intents + 20 scenarios | 60/60 measured | Scenarios are self-written; hidden evals are Judge/brief's |
| Engineering (10): README/architecture/tests/deploy | README, ARCHITECTURE, SUBMISSION, render.yaml, Procfile, 253 tests | Suite green; live Render link in README | **Stale counts fixed 23 Dec (215->239, HANDOFF current state).** Supplemental dessert/soup menu (60 S-ID dishes, documented, official seed untouched, Monu decision) — verify brief allows labelled extension |
| Human journey (bonus/UX): chat-first, dense browse, voice echo-safe | `app/genie_ui.py` chat home + browse tab, mascot, echo mute/TTS | Tina code PASS 238/238 pre-audit; human-live rounds fixed | Tina human live re-run after deploy + Monu mic test pending |
| Submission + walkthrough | SUBMISSION.md draft, learn-lines | Draft ready, nothing submitted | Monu explicit final yes only; Monu must explain every line (walkthrough prep is Monu/Judge, not code) |

## Fix order from this audit

1. MCP public-host 421 — fixed locally, commit `911e052`, 239 tests.
2. Stale docs/counts + this audit table — this commit.
3. Judge/Monu: paste exact dashboard brief; re-audit any requirement
   not evidenced above (money rules, status progression, supplemental
   data, display names, ETA speed) before claiming 100/100.
4. Judge deploy -> Tina human-live + live MCP protocol re-test ->
   Monu mic/mobile -> final yes -> submit. Nothing submitted yet.

Learn: localhost PASS is not live PASS — test with the deployed
Host header, and a brief you cannot read cannot be scored 100/100.
