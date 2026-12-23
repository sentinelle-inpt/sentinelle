# Development

## Layout

| Folder | Holds |
|---|---|
| `contracts/` | Models exchanged between parts, address safety policy |
| `data-engine/` | Collection, processing, analytics, reporting. Never touches the database |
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

Change `models.py`, then in `backend/` run `alembic revision --autogenerate -m "what changes"` and review the result. Migrations must run on PostgreSQL and SQLite.

## Interface text

Add each key to `en.json`, `fr.json` and `ar.json` in `frontend/src/i18n/`; a test compares them. Use `ms-`, `me-`, `ps-`, `pe-`, `text-start` and `text-end`, never left or right, so Arabic works. Use colour tokens such as `bg-card`, never raw colours.
