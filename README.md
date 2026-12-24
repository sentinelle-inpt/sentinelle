# Sentinelle — Competitive Intelligence Platform

University group project, course *Web Analysis and Competitive Intelligence* (INPT).
A project-based platform that turns an analytical objective into an automated pipeline:
**configure → collect → process → analyse → report**, with every number traceable to the page it came from.

```mermaid
flowchart LR
    U[Analyst] --> FE[Frontend<br/>React + TS · P2]
    FE -->|REST /api| API[Backend API<br/>FastAPI · P1]
    API --> DB[(PostgreSQL)]
    API -->|Celery chain| Q[(Redis)]
    Q --> W[Worker]
    subgraph W[Worker · data-engine]
        A[Acquisition · P3<br/>5-agent LangGraph,<br/>Playwright/Crawl4AI] --> P[Processing · P4<br/>clean, match, dedup]
        P --> N[Analytics · P5<br/>comparison, prices]
        N --> R[Reporting · P5<br/>PDF + CSV]
    end
    A --> S3[(MinIO<br/>snapshots, screenshots)]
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
| `contracts/` | Shared Pydantic models + SSRF validator: the agreement between all parts | P1 (changes reviewed by all users of the model) |
| `backend/` | FastAPI API, SQLAlchemy models, JWT auth, Celery pipeline glue, seed | **P1** |
| `frontend/` | React app: login, projects, wizard, executions, Data Explorer | **P2** |
| `frontend/src/features/analysis`, `/reports` | Analysis and report screens | **P5** (with P2) |
| `data-engine/data_engine/acquisition/`, `common/`, `infrastructure/demo-sites/`, `data-engine/mcp_server.py` | Crawling and scraping agent, storage, demo shops | **P3** |
| `data-engine/data_engine/processing/` | Cleaning, matching, deduplication, NLP, data quality | **P4** |
| `data-engine/data_engine/analytics/`, `reporting/`, `backend/tests/test_e2e.py`, `docs/` | Analyses, PDF/CSV reports, end-to-end test, demo | **P5** |
| `docker-compose.yml`, `infrastructure/docker/`, `.github/` | Containers, CI | P1 |

Names and GitHub accounts: [TEAM.md](TEAM.md). Each person's full guide: [docs/team/](docs/team/).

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
| `data-engine/tests/test_analytics_reporting.py` | Competitor comparison, price monitoring baseline and change, PDF/CSV |
| `backend/tests/test_api.py` | Auth, user isolation, config versioning, unsafe source refused, launch validation |
| `backend/tests/test_e2e.py` | The acceptance scenario, end to end, twice |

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
| R-16 user chooses analyses | `analysis.modules` in the configuration |
| R-17, R-18 authorization | `api/deps.py`: every project object checked against the caller's workspace |
| R-19, R-20 lawful collection, SSRF | `contracts/url_safety.py` (registration + before fetch), robots.txt, rate limit |

## Générisation — tous secteurs, produits et services

Le radar n'est plus centré sur l'électronique grand public. Il fonctionne pour tout secteur
(télécom, banque, hôtellerie, SaaS, restauration, immobilier, emplois, services B2B) grâce à un
profil d'étude qui définit l'entité, les indicateurs (avec unité et direction favorable) et
l'indicateur d'alerte.

- `radar/ia/llm.py` : `ClientGemini` (seul fournisseur IA), `definir_profil()` (IA avec fallback
  sur le schéma), `convertir_nombre()` (unités, devises, pourcentages, durées, règles d'abord),
  `normaliser_valeurs()`, `analyser()` (comparaison, outliers, SWOT) et `expliquer_alerte()`.
- `radar/stockage/database.py` : colonnes JSON `profil_json` et `analyse_json` sur
  `sessions_scraping` (`ALTER TABLE ... ADD COLUMN IF NOT EXISTS`).
- `radar/main.py` : étape schéma/profil sauvegardée juste après définition, `--sans-analyse-ia`
  pour désactiver les étapes 2 et 3, IA jamais génératrice de SQL.
- `app/outils.py` : helpers génériques (`indicateur_cle`, `evolution`, `est_alerte`,
  `moyenne_par_site`) pilotés par le profil ; l'ancienne heuristique prix reste en fallback.
- `app/app.py` : Streamlit — carte de profil, onglet Synthèse (`analyse_json`, avertissements
  « à vérifier », sources, explications d'alerte), libellés génériques, 6 modèles d'exemple, page
  Réglages qui n'affiche que si une clé est configurée (jamais sa valeur).
- `tableaux/` : `faits.py` (`rassembler`), `reponses.py` (`chiffres_non_verifies`),
  `rag.py` (`retrouver`).

### Où mettre les clés API

Copiez `.env.example` en `.env` et remplissez uniquement les clés dont vous disposez, puis ne
jamais committer `.env` :

```
GEMINI_API_KEY=...
YOUTUBE_API_KEY=...
ALPHA_VANTAGE_API_KEY=
```

Le code lit les clés via `os.getenv(...)`. La page Réglages indique uniquement si chaque clé est
configurée (oui/non), sans jamais afficher sa valeur. Gemini est le seul fournisseur IA.
