# Presenting Sentinelle to the professor

**Goal:** in about 12 minutes, show one complete, real execution from project to evidence-backed report,
with each member presenting the part they built, then answer questions.

## The day before

- [ ] Full rehearsal with the timer, on **the laptop you will present with**.
- [ ] `docker compose up --build` works on that laptop; first build done (Chromium already downloaded).
- [ ] Export a **backup**: the PDF report, the CSV, and screenshots of every tab, in a folder on the desktop and on a USB key.
- [ ] `git pull` on `main`; CI is green on GitHub.

## 30 minutes before

```powershell
cd C:\sentinelle-team\P1\sentinelle        # any up-to-date clone
docker compose up -d
docker compose exec backend python -m app.seed
```

1. Log in (`demo@sentinelle.ma` / `Demo2026!`), open the demo project, **launch one execution** and wait until it is
   `partially completed`. This is the **baseline** for price monitoring.
2. Open these tabs in the browser, in this order: app (Executions tab), http://localhost:8000/docs,
   http://localhost:8765/atlasmobile.html, the GitHub repository (pull requests list), MinIO console (optional).
3. Open `infrastructure\demo-sites\products.json` in VS Code, ready for the live change.

## The script (≈12 min)

| Time | Who | What to show | What to say |
|---|---|---|---|
| 0:00 | P5 | README diagram | The problem: turning an objective into traceable intelligence. Five parts, one contract between them. |
| 1:30 | P2 | Wizard: create a project in 5 steps, save as draft. Configuration tab: version history. | Project-based and configurable; configuration is versioned, so every result says which settings produced it. |
| 3:30 | P3 | Back to the demo project → **Launch execution**. Agent log scrolling. `atlasmobile.html` + `Ctrl+U`. | The 5 agents. The Safety Guard blocks the robots.txt page before any request. The JavaScript shop is empty without a real browser. |
| 5:30 | P4 | Data Explorer: raw vs processed, completeness cards, warning, a screenshot | Three spellings become one product; prices become numbers; the missing price is reported, not invented. |
| 7:00 | P5 | Analysis tab: findings with evidence, chart, table, limitations | AtlasMobile is cheapest on 3 of 3 comparable products. Every finding links to the record and page behind it. |
| 8:30 | P5 | **Live change:** in `products.json`, Galaxy S26 `"8 799"` → `"8 499"`, save, launch again. Price monitoring shows the cut. Download the PDF. | This is competitive intelligence: we detect the competitor's move on the next run. |
| 10:00 | P1 | Swagger `/docs`: `POST /sources` with `http://169.254.169.254/` → 422. GitHub: pull requests per member, CI green, protected `main`. | Security by design (SSRF checked twice), asynchronous execution, tested and reviewed code. |
| 11:00 | P5 | Limitations and next steps | Fictional demo shops; real retailers added after checking terms; next: third analysis module, scheduling. |

Expected result of the live change: *"AtlasMobile cut Samsung Galaxy S26 by 3.4%"* (8 799 → 8 499).

## What the professor should leave with

1. **One real, end-to-end execution** they watched happen, not slides about one.
2. **Evidence**: any number on screen can be traced to a stored page and screenshot.
3. **Lawful and safe collection** is enforced by the code, not promised.
4. **A real team workflow**: five accounts, pull requests, reviews, CI.

## Likely questions, and short answers

| Question | Answer |
|---|---|
| Where is the AI? | The acquisition is a multi-agent workflow (LangGraph). An LLM can write a site's extraction rules once; every later run is deterministic, free and reproducible. We also expose the agent to other AI assistants through MCP. |
| Why fictional shops? | So the demo is legal, offline and repeatable. The same agent runs on real public sites (show `books.toscrape.com` if asked); real retailers are added only after checking their terms and robots.txt. |
| What if a site changes its layout? | The Validator marks the source `partial` ("0 items extracted"); the run still completes; the schema is updated or regenerated with the LLM. |
| How do you avoid comparing different products? | Fuzzy matching on brand-less names with a strict threshold, tested so that iPhone 17 and iPhone 17 Pro stay apart. |
| How would it scale? | More Celery workers; the stages are stateless functions; storage is already S3-compatible. |

## If something breaks during the demo

| Problem | Do this, calmly |
|---|---|
| Docker does not start | Switch to `.\scripts\dev-no-docker.ps1 -SkipInstall` (prepared on the laptop beforehand); same app, same demo. |
| An execution hangs | `docker compose restart worker`, launch again. Meanwhile, show the previous execution (it stays in the history). |
| Wi-Fi is down | Nothing changes: everything, including the demo shops, runs locally. |
| The PDF fails | Download the CSV and open the HTML report; show the backup PDF from the desktop. |
| Total failure | Backup folder: PDF + screenshots; walk through them in the same order. Say what failed and how you would fix it: that is also engineering. |
