# Phase 0: foundations

Branch `feat/v2-phase-0-foundations`, 23 December 2026.

## What changed

- **Security.** All collection traffic goes through an egress guard, so redirects cannot reach refused addresses. Source definitions can no longer read server settings. An unreadable robots.txt now means "do not collect".
- **Correct figures.** Different currencies are not compared. "Unavailable" is no longer read as in stock. `1.299 MAD` is read as 1299.
- **Data.** Alembic migrations, organisations, and two isolation layers: the data access layer and PostgreSQL row-level security.
- **Settings.** Typed and checked. Production refuses unsafe values.
- **Interface.** New design with sidebar, home page, light and dark themes, Ctrl+K search, French, English and Arabic (right to left).
- **Quality.** Lint, strict types on new modules, module boundaries, unit, PostgreSQL, browser and accessibility tests, documentation site, CI workflow.

Files: `contracts/`, `data-engine/data_engine/acquisition/`, `backend/app/core/`, `backend/alembic/`, `frontend/src/`, `docker-compose.yml`, `.github/workflows/ci.yml`, `docs/`.

## Run and demo

See the README. Suggested demo: log in, open Home, switch to dark theme and Arabic, press Ctrl+K, open the smartphone project, launch an execution, read Analysis, download the PDF.

## Checks run on this computer

| Check | Result |
|---|---|
| Contracts and data-engine | 70 passed, 90% coverage |
| Backend, SQLite and PostgreSQL | 63 passed, 86% coverage. 17 skipped: row-level security cases on SQLite, which has none; the same cases pass on PostgreSQL |
| Frontend unit tests | 7 passed |
| Browser and accessibility tests on the Docker stack | 6 passed |
| Upgrade of a copy of the real v1 database | same row counts in the 7 main tables |
| npm audit | no known vulnerability |
| pip-audit | one, in Pillow's `ImageMath`: not used here, no fix released |

Not run yet: the GitHub Actions workflow and its Trivy image scan (nothing has been pushed), and `scripts/dev-no-docker.ps1` as a script (its commands were run by hand).

## New dependencies

| Dependency | Why |
|---|---|
| alembic | database migrations, by the SQLAlchemy authors |
| pydantic-settings | typed settings |
| radix-ui, cmdk, class-variance-authority, clsx, tailwind-merge, lucide-react | accessible menus, dialogs, search and icons: the parts shadcn/ui is made of |
| i18next, react-i18next | translations and plural rules, including Arabic |
| ruff, mypy, import-linter, pytest-cov, pip-audit | Python checks (development only) |
| eslint and plugins, vitest, testing-library, playwright, axe | frontend checks (development only) |
| mkdocs-material | documentation site (development only). It prints a notice that a successor, Zensical, exists: review in Phase 8 |

## Known limits

- Findings and summaries are written in English in every interface language.
- The Arabic translation needs review by a native speaker.
- Country, language, keywords and date range are stored but do not filter results; source changes are not versioned; storage variants (128 / 512 GB) are still compared as one product. All three are Phase 1.
- `users` has no row-level security, because a person can belong to several organisations.
- Not ready for the open internet: no HTTPS proxy, login throttling or backups yet.
