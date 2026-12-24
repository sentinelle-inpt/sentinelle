# Sentinelle — Competitive Intelligence Platform

University group project, course *Web Analysis and Competitive Intelligence* (INPT).
A project-based platform that turns an analytical objective into an automated pipeline:
**configure → collect → process → analyse → report**, with every number traceable to the page it came from.

```mermaid
flowchart LR
    U[Analyst] --> FE[Frontend<br/>React + TS · M2]
    FE -->|REST /api| API[Backend API<br/>FastAPI · M1]
    API --> DB[(PostgreSQL)]
    API -->|Celery chain| Q[(Redis)]
    Q --> W[Worker]
    subgraph W[Worker · data-engine]
        A[Acquisition · M3<br/>5-agent LangGraph,<br/>Firecrawl/Crawl4AI/Playwright] --> P[Processing · M4<br/>clean, match, dedup]
        P --> N[Analytics · M5<br/>comparison, prices,<br/>SWOT, trends]
        N --> R[Reporting · M6<br/>PDF + CSV]
    end
    A --> S3[(MinIO · M4<br/>snapshots, screenshots)]
    R --> S3
    W --> DB
```

## Run it (Docker — the real stack)

Requirements: Docker Desktop (WSL 2 backend on Windows), Git. Nothing else.

```powershell
copy .env.example .env
docker compose up --build              # first build ~10 min (downloads Chromium)
docker compose exec backend python -m app.seed
```

| What | Where |
|---|---|
| Application | http://localhost:5173 — `demo@sentinelle.ma` / `Demo2026!` |
| API documentation (Swagger) | http://localhost:8000/docs |
| Object storage console (MinIO) | http://localhost:9001 — `minioadmin` / `minioadmin` |
| Demo competitor shops | http://localhost:8765/novatel.html |

Open the demo project → **Executions** → **Launch execution**, then look at **Data Explorer**, **Analysis**, **Reports**.

**No Docker?** `.\scripts\dev-no-docker.ps1` runs the same app with SQLite and no Redis (see [Troubleshooting](docs/troubleshooting.md)).

## Repository map and owners

| Folder | What it is | Owner |
|---|---|---|
| `contracts/` | Shared Pydantic models + SSRF validator: the agreement between all parts | M1 Hanaa (changes reviewed by every user of the model) |
| `backend/`, `docker-compose.yml`, `infrastructure/docker/`, `.github/` | FastAPI API, database models, JWT auth, Celery pipeline, seed, Docker, CI | **M1 Hanaa Daoudi** |
| `frontend/` | React app: login, projects, wizard, executions, Data Explorer | **M2 Boudli Mohammed** |
| `data-engine/data_engine/acquisition/`, `data-engine/mcp_server.py`, `infrastructure/demo-sites/` | Crawling and scraping agent, demo shops | **M3 Morad Elhaimar** |
| `data-engine/data_engine/processing/`, `data-engine/data_engine/common/` | Cleaning, matching, deduplication, NLP, data quality; object storage | **M4 Hibattullah** |
| `data-engine/data_engine/analytics/` | Competitor comparison, price monitoring, SWOT, news trends | **M5 Houdaifa** |
| `data-engine/data_engine/reporting/`, `frontend/src/features/analysis`, `/reports`, `backend/tests/test_e2e.py` | PDF/CSV reports, analysis visualizations, end-to-end test, demo | **M6 Yahya Jada** |

Names and GitHub accounts: [TEAM.md](TEAM.md). Each person's full guide: [docs/team/](docs/team/).
**Until Thursday 24 December: [docs/plan-to-thursday.md](docs/plan-to-thursday.md).**

## How we work

- One copy of the repository **per member** on the shared laptop, each with its own GitHub identity: [docs/git-multi-account.md](docs/git-multi-account.md)
- Branch → pull request → review by the owner → CI green → squash-merge into `main`. Never push to `main`.
- How the parts talk to each other: [docs/interfaces.md](docs/interfaces.md)
- AI agents we use and how: [docs/ai-agents.md](docs/ai-agents.md)
- Presentation to the professor: [docs/demo-script.md](docs/demo-script.md)

## Tests

```powershell
.\scripts\run-tests.ps1          # everything, like CI
.\scripts\run-tests.ps1 -Fast    # without the headless-browser tests
```

| Suite | Covers |
|---|---|
| `contracts/tests` | Contract rules, SSRF refusals (metadata endpoint, private IPs, bad schemes, credentials) |
| `data-engine/tests/test_acquisition.py` | Static page, JavaScript page, RSS, robots.txt skip, SSRF block |
| `data-engine/tests/test_processing.py` | Price parsing (MAD, DH, €, £, $), availability, model matching, deduplication |
| `data-engine/tests/test_analytics.py` | Competitor comparison, price monitoring baseline and change, SWOT, news trends |
| `data-engine/tests/test_reporting.py` | PDF/HTML and CSV exports |
| `backend/tests/test_api.py` | Auth, user isolation, config versioning, unsafe source refused, launch validation |
| `backend/tests/test_e2e.py` | The acceptance scenario, end to end, twice, with all four analyses |

## Requirement coverage

| Requirement | Where |
|---|---|
| R-01–R-05 projects, workspace, isolation, drafts | `backend/app/api/projects.py`, wizard |
| R-06 validate before launch | `POST /projects/{id}/validate`, launch returns 422 with the reasons |
| R-07 versioned configuration | `save_config()`: a change creates version N+1; executions keep theirs |
| R-10 asynchronous | `202 Accepted` + Celery chain |
| R-11, R-12 per-source status | `tasks` table; execution `partially_completed` if one source fails |
| R-13, R-14 provenance | `raw_record_id`, `raw_storage_key`, screenshots, execution + config version on reports |
| R-15 uncertainty | `confidence` on findings, `limitations` on every result |
| R-16 user chooses analyses | `analysis.modules`: comparison (always), price monitoring, SWOT, news trends |
| R-17, R-18 authorization | `api/deps.py`: every project object checked against the caller's workspace |
| R-19, R-20 lawful collection, SSRF | `contracts/url_safety.py` (registration + before fetch), robots.txt, rate limit |
