# Team

Six members, one part each, matching the project's architecture documents (M1–M6).
Complete the empty cells, then replace the `<...>` placeholders in `.github/CODEOWNERS`.

| Role | Member | GitHub username | Commit email (noreply, verified on that account) | Owns |
|---|---|---|---|---|
| **M1** Backend & Project Management | Hanaa Daoudi | `hanaadaoudiamoa` | | `backend/`, `contracts/`, Docker, CI, GitHub repository and board |
| **M2** Frontend & UX | Boudli Mohammed | | | `frontend/` (shell, wizard, sources, executions, Data Explorer) |
| **M3** Data Acquisition (crawling / scraping) | Morad Elhaimar | `moratodotcom-ux` | | `data-engine/.../acquisition/`, demo shops, MCP server |
| **M4** Data Processing & Storage | Hibattullah | | | `data-engine/.../processing/`, `data-engine/.../common/` (MinIO / local storage) |
| **M5** Competitive Intelligence & Analytics | Houdaifa | | | `data-engine/.../analytics/` (comparison, price monitoring, SWOT, trends) |
| **M6** Reporting, Visualization & Integration | Yahya Jada | | | `data-engine/.../reporting/`, Analysis and Reports screens, end-to-end test, demo |

Noreply email: GitHub → Settings → Emails → tick *Keep my email address private*; copy the address
that looks like `12345678+username@users.noreply.github.com`. Commits made with it always count for your account.

## Who reviews whom

| Pull request from | Reviewer | Why |
|---|---|---|
| M1 Hanaa | M6 Yahya | M6 integrates everything and runs the end-to-end test |
| M2 Boudli | M6 Yahya (screens) or M1 Hanaa (API calls) | they own the data the screens show |
| M3 Morad | M4 Hibattullah | M4 consumes the raw records |
| M4 Hibattullah | M5 Houdaifa | M5 consumes the processed records |
| M5 Houdaifa | M6 Yahya | M6 presents the analysis results |
| M6 Yahya | M1 Hanaa | M1 owns the pipeline that calls the reporting |
| Anything in `contracts/` | every owner of a part using the changed model | a contract change can break them |
