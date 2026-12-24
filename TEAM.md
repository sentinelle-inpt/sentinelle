# Team

Fill in this table first, then replace the `@P1-github-username` placeholders in `.github/CODEOWNERS`.

| Role | Part | Name | GitHub username | Commit email (verified on that GitHub account) |
|---|---|---|---|---|
| P1 | Backend API, database, orchestration, infrastructure, CI | | | |
| P2 | Frontend: shell, wizard, sources, executions, Data Explorer | | | |
| P3 | Acquisition: crawling/scraping agent, safety, demo shops | | | |
| P4 | Processing and data quality | | | |
| P5 | Analytics, reporting, end-to-end integration, demo | | | |

Tip: use your GitHub **noreply** email (GitHub → Settings → Emails → "Keep my email address private"),
it looks like `12345678+username@users.noreply.github.com` and always links commits to your account.

## Who reviews whom

| Pull request from | Reviewed by | Why |
|---|---|---|
| P1 | P5 | P5 integrates everything and runs the end-to-end test |
| P2 | P5 (analysis/report screens) or P1 (API use) | they own the data the screens show |
| P3 | P4 | P4 consumes the raw records |
| P4 | P5 | P5 consumes the processed records |
| P5 | P1 | P1 owns the pipeline that calls P5 |
| Anything in `contracts/` | every owner of a part that uses the changed model | a contract change can break them |
