# Multi-Agent Ecosystem — one project, many agents, free tier

Monu's system: multiple AI agents work on ONE project together.
Three separate Muse accounts are the core; other free tools join as helpers.
No subscriptions. Each agent uses its own free-tier limits, so together
capacity multiplies. Agents take turns; nobody approves their own work.

## The team

| Agent | Where | Role |
|---|---|---|
| Builder Muse (Bunty) | Muse account 1 | Builds one small task at a time |
| Tester Muse (Tina) | Muse account 2 | Independently tests with proof |
| Judge Muse | Muse account 3 | Scores vs official criteria, coordinates, deploys |
| Cursor (free) | Monu's laptop | UI edits, quick code changes |
| Antigravity (free) | Monu's laptop | Browser testing, agent tasks |
| ChatGPT / Claude (free) | Web | Review, second opinion |
| Groq / Gemini (free API) | Inside the app | Extra brains in the product itself |

## How they connect (the wire)

There is no direct wire between tools. The connection is:

1. **This GitHub repo** — single source of truth for code.
2. **`agents/HANDOFF.md`** — the board. Every agent reads it before starting
   and updates it before stopping: what I did, proof, what's next, blockers.
3. **`agents/ROLES.md`** — who does what; copy your role into your first message.
4. **Muse Network connection** — the three Muse accounts connect so the
   Muses can pass tasks directly (Monu approves each connection).

## The loop

Builder builds one task -> commits locally -> writes HANDOFF ->
Tester tests independently with proof -> PASS/FAIL in HANDOFF ->
fix loop (max 3) -> Judge scores vs official marking ->
Judge pushes + deploys -> Monu tests -> Monu's explicit final yes -> submit.

## Hard rules (every agent)

- Read `agents/HANDOFF.md` before starting. Never say "waiting for X"
  without checking X's latest report first.
- No agent approves its own work. No PASS without test proof.
- Never submit/deploy/push unless your role says so (Judge only).
- Never put API keys, passwords or codes in repo, chat or HANDOFF.
- Monu must be able to explain every line before submission (learn-first).
- One simple learn line per task for Monu.
- English only with Monu. Short result-first updates.

## Joining (new agent, 2 minutes)

1. Clone/open this repo.
2. Read `agents/ROLES.md`, take your role.
3. Read `agents/HANDOFF.md` — take the next open task for your role.
4. Work, test, commit locally, update HANDOFF with proof.
5. Tell Monu in one short message: done / blocked / needs his decision.
