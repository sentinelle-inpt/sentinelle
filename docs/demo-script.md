# Presenting Sentinelle to the professor — Thursday 24 December

**Goal:** in about 13 minutes, show one complete, real execution from project creation to an evidence-backed
report, each member presenting the part they own, then answer questions. Owner of this script: Yahya (M6).

## The day before (Wednesday)

- [ ] Two timed rehearsals on **the laptop you will present with** (see `docs/plan-to-thursday.md`).
- [ ] `docker compose up --build` works on that laptop; first build done (Chromium already downloaded).
- [ ] `.\scripts\dev-no-docker.ps1` tested on that laptop too (backup).
- [ ] Backup folder on the desktop and a USB key: PDF report, CSV, screenshots of every tab.
- [ ] `main` is green on GitHub; the board shows every "Before Thursday" card done.

## 30 minutes before

```powershell
cd C:\sentinelle-team\M1\sentinelle        # any clone with the latest main
git pull
docker compose up -d
docker compose exec backend python -m app.seed
```

1. Log in (`demo@sentinelle.ma` / `Demo2026!`), open the demo project, **launch one execution** and wait until it is
   `partially completed`. This is the **baseline** for price monitoring and news trends.
2. Check `infrastructure\demo-sites\products.json` has the Galaxy S26 at `"8 799"` (reset it if a rehearsal changed it), and open it in VS Code.
3. Browser tabs, in this order: the app (Executions tab), http://localhost:8000/docs, http://localhost:8765/atlasmobile.html,
   http://localhost:9001 (MinIO), the GitHub repository (Projects board + Pull requests).

## The script (≈13 min)

| Time | Who | What to show | What to say |
|---|---|---|---|
| 0:00 | **Yahya** (M6) | README diagram | The problem: turning an objective into traceable intelligence. Six parts, one contract between them, one real execution today. |
| 1:00 | **Boudli** (M2) | Wizard: create a project in 5 steps, save as draft; Configuration tab and its version history | Project-based and configurable; settings are versioned, so every result says which configuration produced it. |
| 3:00 | **Morad** (M3) | Demo project → **Launch execution**; the agent log; `atlasmobile.html` + `Ctrl+U` | Five agents. The Safety Guard blocks the robots.txt page before any request. The JavaScript shop is empty without a real browser; the agent still extracts it. |
| 5:00 | **Hibattullah** (M4) | Data Explorer: raw vs processed, completeness, warning, a screenshot; MinIO bucket | Three spellings become one product, prices become numbers; the missing price is reported, not invented; every page is stored as evidence. |
| 6:30 | **Houdaifa** (M5) | Analysis: key findings with evidence, comparison chart, SWOT grid, news share of voice | AtlasMobile is cheapest on 3 of 3 comparable products. SWOT and trends are derived from the data, each item linked to its source. |
| 8:30 | **Yahya** (M6) + Houdaifa | **Live change:** in `products.json`, Galaxy S26 `"8 799"` → `"8 499"`, save, launch again. Price monitoring + the new threat in the SWOT. Download the PDF. | This is competitive intelligence: we catch the competitor's move on the next run, and the report documents it with evidence. |
| 10:30 | **Hanaa** (M1) | Swagger: `POST /sources` with `http://169.254.169.254/` → 422. GitHub: board, pull requests per member, CI green, protected `main`. | Security by design (SSRF checked at registration and before every fetch), asynchronous execution, a tested and reviewed codebase. |
| 12:00 | **Yahya** (M6) | Limitations and next steps | Fictional shops for a legal, repeatable demo; real retailers after checking their terms; next: scheduling, more sources, Alembic, audit log. |

Expected after the live change: price monitoring shows *"AtlasMobile cut Samsung Galaxy S26 by 3.4%"* (8 799 → 8 499),
and NovaTel's and SoukPhone's SWOT gain the threat *"AtlasMobile cut Samsung Galaxy S26 by 3.4% since the last run"*.
After the demo, set the price back to `"8 799"`.

## What the professor should leave with

1. **One real, end-to-end execution** they watched, not slides about one.
2. **Evidence:** any number on screen can be traced to a stored page and screenshot.
3. **Lawful and safe collection** enforced by the code.
4. **Real teamwork:** six accounts, a task board, reviewed pull requests, CI.

## Likely questions

| Question | Answer (who) |
|---|---|
| Where is the AI? | Morad: the acquisition is a multi-agent workflow (LangGraph); an LLM can write a site's extraction rules once, then runs are deterministic and free. The agent is also exposed to other AI assistants through MCP. |
| Why fictional shops? | Morad: legal, offline and repeatable. The same agent runs on real public sites (show the practice-sites project); real retailers come after checking their terms and robots.txt. |
| How do you avoid comparing different products? | Hibattullah: fuzzy matching on brand-less names with a strict threshold, tested so iPhone 17 and iPhone 17 Pro stay apart. |
| Is the SWOT reliable? | Houdaifa: it is data-derived, every item cites its source, and it is labelled as a starting point for an analyst, not a strategy. |
| What if a site changes its layout? | Morad: the Validator marks it `partial` ("0 items extracted"), the run still completes, the schema is updated. |
| How would it scale? | Hanaa: more Celery workers; the stages are stateless functions; storage is S3-compatible. |
| How did six people work on one laptop? | Hanaa: one clone per member with its own identity and login, protected `main`, code owners, CI. |

## If something breaks

| Problem | Do this, calmly |
|---|---|
| Docker does not start | `.\scripts\dev-no-docker.ps1 -SkipInstall` (tested the day before); same app, same demo. |
| An execution hangs | `docker compose restart worker`, launch again; meanwhile show the previous execution from the history. |
| No Wi-Fi | Nothing changes: everything, including the demo shops, runs locally. |
| PDF fails | Download the CSV and the HTML report; show the backup PDF. |
| Total failure | Backup folder, same order. Say what failed and how you would fix it: that is also engineering. |
