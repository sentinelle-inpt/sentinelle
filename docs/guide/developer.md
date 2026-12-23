# Development

## Layout

| Folder | Holds |
|---|---|
| `contracts/` | Models exchanged between parts, address safety policy |
| `data-engine/` | Collection, processing, analytics, reporting. Never touches the database |
| `llm/` | The only door to language models: providers, prompts, spending cap, cache |
| `agents/` | Agent runtime, agents, evaluation objectives. Never touches the database |
| `backend/` | API, database, workers |
| `frontend/` | React application |
| `infrastructure/` | Dockerfile, database role, demo shops |

## Set up

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m playwright install chromium
cd frontend; npm ci; npx playwright install chromium
```

## Tests

`.\scripts\run-tests.ps1` runs lint, types, module boundaries and every suite. PostgreSQL tests need `docker compose up -d postgres`. Browser tests need the whole stack with demo data: `npm run test:e2e` in `frontend/`.

## Tenant data: the rules

1. A table with customer data uses the `TenantOwned` mixin. Its migration adds a row-level security policy. Tests fail if either is missing.
2. Open sessions through `get_db` (API) or `tenant_session` (workers). A session serves one organisation.
3. Never filter by organisation by hand, and never turn the filter off.

## Outgoing requests: the rule

Code that fetches something a user can influence must go through `EgressGuard`. A direct HTTP call can reach the internal network.

## Database changes

Change `models.py`, then run `python scripts/make_migration.py 0005 "what changes"` and review the result. It adds row-level security to new tables. Migrations must run on PostgreSQL and SQLite.

## Agents and models: the rules

1. Every model call goes through `Gateway`. It applies the budget, the rate limit and the cache, and validates the answer.
2. An agent is a list of steps in `agents/`. It declares its tools and its limits; the runtime enforces them, not the prompt.
3. Text from users, pages or documents is wrapped with `untrusted()` before it reaches a prompt.
4. Tests use `FakeProvider` with recorded answers. They never need a key.
5. After changing `prompts/planner.md`, raise its version and run `scripts/evaluate_planner.py`.

## API types

After an API change, regenerate `frontend/src/api/schema.d.ts`: `npm run gen:api` with the backend running.

## Interface text

Add each key to `en.json`, `fr.json` and `ar.json` in `frontend/src/i18n/`; a test compares them. Use `ms-`, `me-`, `ps-`, `pe-`, `text-start` and `text-end`, never left or right, so Arabic works. Use colour tokens such as `bg-card`, never raw colours.
