# P1 — Backend API, database, orchestration, infrastructure

**Mission:** the API every screen uses, the database that keeps every project's history, and the pipeline
that runs the stages in the background. You also own the repository itself: skeleton, Docker, CI, protection rules.

## You own

| File | What it does |
|---|---|
| `contracts/sentinelle_contracts/*` | The shared models and the SSRF validator. You merge changes; their users review them. |
| `backend/app/models.py` | The 14 tables of the data architecture ERD (users → reports) |
| `backend/app/core/config.py`, `db.py`, `security.py` | Settings from env, database session, bcrypt + JWT |
| `backend/app/api/auth.py` | Register (creates the default workspace), login, me |
| `backend/app/api/projects.py` | Projects, **versioned** configuration, sources (SSRF check #1), validation |
| `backend/app/api/executions.py` | Launch (202), detail, cancel, records, results, reports, evidence files |
| `backend/app/api/deps.py` | Authorization: every object is checked against the caller's workspaces (404 otherwise) |
| `backend/app/pipeline.py` + `worker.py` | Celery chain `acquire → process → analyse → report`; loads/saves the DB around each data-engine call |
| `backend/app/seed.py` | Demo account + demo project (idempotent) |
| `docker-compose.yml`, `infrastructure/docker/python.Dockerfile`, `.github/*` | Stack, image, CI, code owners |

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
cd backend
$env:CELERY_TASK_ALWAYS_EAGER="1"; $env:DATABASE_URL="sqlite:///./dev.db"
python -m pytest -q tests -m "not browser"     # API rules, 6 tests, no browser needed
uvicorn app.main:app --reload                   # then http://localhost:8000/docs
```

## Your tasks (in this order)

- [ ] **Day 0:** create the organization/repository, push the skeleton (step 0 in `docs/git-multi-account.md`), turn on branch protection, replace the `@P?-github-username` placeholders in `CODEOWNERS`.
- [ ] **Alembic migrations** (the spec asks for them): `cd backend; alembic init alembic`, point `env.py` to `app.core.db.Base.metadata` and `settings.database_url`, `alembic revision --autogenerate -m "initial schema"`, then replace `init_db()` at startup by `alembic upgrade head` in the container command. *Done when:* a fresh PostgreSQL gets its tables only from migrations.
- [ ] **Real cancellation:** store the Celery task id on the execution and call `celery_app.control.revoke(id, terminate=True)` in `/cancel`. *Done when:* cancelling during acquisition stops the worker and the status is `cancelled`.
- [ ] **Execution timeouts and retries:** per-stage `autoretry_for=(ConnectionError,)`, `max_retries=2`. *Done when:* stopping Redis for 10 s does not fail a run.
- [ ] **Audit log** (unassigned in the security doc, take it): a table `audit_events(user_id, action, object, at)` written on project create/delete, config save, launch. *Done when:* `GET /api/projects/{id}/audit` lists them.
- [ ] **Source edit endpoint** `PATCH /projects/{id}/sources/{sid}` with the SSRF check, for P2's edit form.
- [ ] Keep `frontend/openapi.json` up to date after every API change (`python -c "import json; from app.main import app; json.dump(app.openapi(), open('../frontend/openapi.json','w'))"`) and tell P2.

## AI agents that help you

- **GitHub Copilot / Claude Code** in VS Code: "write an Alembic migration for this model change", "add a pytest for this endpoint". Always run the tests after.
- **Swagger UI** (`/docs`) is your live test tool; show it in the demo.

## In the demo (≈1.5 min)

Swagger at `/docs`: the API surface. Show `PUT /config` creating version 2 while execution 1 keeps version 1 (R-07),
then a `POST /sources` with `http://169.254.169.254/` refused with 422 (SSRF at registration).
Then the GitHub repository: protected `main`, pull requests per member, CI green.
