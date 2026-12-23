# M1 — Backend & Project Management · Hanaa Daoudi

**Mission:** the API every screen uses, the database that keeps each project's history, the background
pipeline that runs the stages, and the repository itself (structure, Docker, CI, protection rules, task board).
You are also the team's project manager until Thursday: you keep the plan in `docs/plan-to-thursday.md` on track.

## You own

| File | What it does |
|---|---|
| `contracts/sentinelle_contracts/*` | The shared models + the SSRF validator. You merge changes; their users review them. |
| `backend/app/models.py` | The 14 tables of the data architecture (users → reports) |
| `backend/app/core/config.py`, `db.py`, `security.py` | Settings from env, database session, bcrypt passwords + JWT |
| `backend/app/api/auth.py` | Register (creates the user's default workspace), login, me |
| `backend/app/api/projects.py` | Projects, **versioned** configuration, sources (SSRF check #1), validation before launch |
| `backend/app/api/executions.py` | Launch (202), detail, cancel, raw/processed records, results, reports, evidence files |
| `backend/app/api/deps.py` | Authorization: every object checked against the caller's workspace (404 otherwise) |
| `backend/app/pipeline.py`, `worker.py` | Celery chain `acquire → process → analyse → report`, loading/saving the DB around each stage |
| `backend/app/seed.py` | Demo account + demo project (safe to run twice) |
| `backend/tests/test_api.py` | Auth, isolation between users, versioning, unsafe source refused, launch validation |
| `docker-compose.yml`, `infrastructure/docker/`, `.github/`, `data-engine/pyproject.toml` | Stack, image, CI, code owners, package setup |

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
cd backend
python -m pytest -q tests\test_api.py          # 6 tests, no browser, ~3 s
$env:CELERY_TASK_ALWAYS_EAGER="1"; $env:DATABASE_URL="sqlite:///./dev.db"
uvicorn app.main:app --reload                   # http://localhost:8000/docs
```

## Before Thursday (must)

- [ ] **Tonight:** create the organization `sentinelle-inpt` (or a repository under your account), invite the 5 others, create the empty repository `sentinelle`. Run `setup-member.ps1` with everyone. Push the skeleton (step 0 in `docs/git-multi-account.md`) and turn on the branch protection.
- [ ] **GitHub Project board** (Projects → New → Board): one card per checkbox of every member's "Before Thursday" list, assigned to them. Move cards during the day; this board is something to show the professor.
- [ ] Push and merge your backend (step 5). Review Yahya's PRs.
- [ ] **Wednesday:** on the presentation laptop, `docker compose up --build`, seed, one execution. Note anything that fails and assign it on the board.
- [ ] Prepare your 1.5 minutes of the demo (see `docs/demo-script.md`): Swagger, versioning, SSRF refusal, the GitHub board and pull requests.
- [ ] Be able to explain without notes: why the stages never touch the database, what `202 Accepted` means, how a configuration version stays immutable, what `deps.get_project` protects against.

## After Thursday (backlog)

- Alembic migrations instead of `create_all` (`alembic init`, autogenerate the initial schema).
- Real cancellation (store the Celery task id, `revoke(terminate=True)`), stage retries on connection errors.
- Audit log table (unassigned in the security document): project create/delete, config save, launch.
- `PATCH /sources/{id}` with the SSRF check, for M2's edit form; a schema preview endpoint for M2/M3.

## In the demo (≈1.5 min)

Swagger `/docs`: `PUT /config` creates version 2 while the first execution keeps version 1 (R-07);
`POST /sources` with `http://169.254.169.254/` is refused with 422 (SSRF at registration).
Then GitHub: the board, one pull request per member, CI green, protected `main`.
