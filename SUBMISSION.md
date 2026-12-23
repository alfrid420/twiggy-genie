# Submission draft (not submitted — Monu's final yes first)

## 3-line description

Twiggy Genie is a food-ordering agent you can use from any AI assistant over MCP, plus a Genie chat app at /genie — both call the same Python core, so the rules can never disagree.
Diet, allergen, budget and closed-restaurant guardrails live in code, and no order is placed without a preview and a one-time confirmation ID the user explicitly confirms.
It passes 250 unit tests and 60/60 end-to-end evals (40 dataset intents + 20 guardrail scenarios), with identity taken only from the eval bearer token.

## Walkthrough learn-lines (one per task, say in your own words)

- Core + guardrails: "Search and menu check diet, allergens, budget and open-or-closed in Python code, not in a prompt, so no AI can talk past them — an unknown diet or allergen fails closed."
- Confirmation gate: "Preview gives a one-time confirmation ID that expires in 5 minutes and is tied to the exact items and total; placing an order needs that ID, so nothing orders by accident or twice."
- API + MCP token identity: "One FastAPI app serves REST and the 7 MCP tools at /mcp, and who you are comes only from the bearer token from /api/eval/token — never from anything in the request body."
- Genie + evals: "Genie chat lets a Groq LLM propose intents while code executes them over the same core (deterministic parser fallback with no key), so it cannot bypass a guardrail; it scored 60/60 on 40 dataset intents plus 20 guardrail scenarios."
