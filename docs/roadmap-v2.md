# Sentinelle v2: roadmap

Status: **approved, Phases 0 to 4 built and waiting for review** · 23 December 2026 · Design: [architecture-v2.md](architecture-v2.md)

## How each phase works

- One branch per phase (`feat/v2-phase-N-...`), small conventional commits, one pull request.
- The next phase starts only after the previous one is approved.
- **Done** means: all old and new tests pass, the smartphone demo still runs, documentation is updated, and a phase report explains what changed, how to run it, how to demo it, new dependencies and known limits.
- No phase starts before the presentation of 24 December 2026, and none is built in the folder used by the running demo.

## Overview

```mermaid
flowchart LR
    P0[0 Foundations] --> P1[1 Any market]
    P1 --> P2[2 LLM and wizard]
    P2 --> P3[3 Sources and Scout]
    P2 --> P4[4 Documents]
    P3 --> P5[5 Dashboards]
    P4 --> P5
    P5 --> P6[6 Agents and alerts]
    P6 --> P7[7 Multi-tenant platform]
    P7 --> P8[8 Reports and operations]
```

| Stop point | What you have |
|---|---|
| After Phase 1 | A sound tool for any market, without AI |
| After Phase 3 | **First convincing v2:** objective → plan → proposed sources → scheduled collection |
| After Phase 6 | A complete internal tool for one company |
| After Phase 8 | A platform for several organisations |

## Phase 0: Foundations

**Scope**
- Security and correctness first: secret leak, redirect bypass, mixed currencies, stock and price misreadings, robots.txt rules (problems 1, 2, 3, 5 and 8).
- Alembic, pydantic-settings, organisations and `organisation_id`, row-level security.
- CI: ruff, mypy, coverage, eslint, Vitest, Playwright, pip-audit, npm audit, Trivy; backend tests on real PostgreSQL.
- App shell: sidebar, light and dark mode, French, English and Arabic layout. MkDocs skeleton.

**Accepted when**
- [ ] A regression test exists for each of the five problems, and each fails on v1.
- [ ] Migrations create the schema from zero and upgrade a v1 database without losing rows.
- [ ] One organisation cannot read another's data, tested on PostgreSQL for every tenant-owned table.
- [ ] Production settings refuse default secrets.
- [ ] The shell works in FR, EN and AR (right to left), in light and dark mode.

**Risks:** adding tenancy touches every query (mitigation: tests before the change); strict typing on old code is slow (mitigation: strict on new modules only).

## Phase 1: Any market

**Scope:** entity schemas, normalisers, variants, `entities` and `observations`, templates, dimensions, dated exchange rates, sources inside configuration versions, analyses driven by configuration, template gallery.

**Accepted when**
- [ ] The smartphone demo runs from a template and matches v1 results, apart from documented bug fixes.
- [ ] A SaaS pricing template runs end to end on fictional demo pages with no code change.
- [ ] No product, brand or currency name remains in processing or analytics code, checked in CI.
- [ ] A comparison between EUR and MAD shows the rate, its date and its source.
- [ ] Changing the date range changes analyses and reports.

**Risks:** a schema that is too flexible becomes hard to use (mitigation: templates first, advanced editor second); no free official source may cover every currency (mitigation: rate provider is replaceable, rates can be imported).

## Phase 2: LLM layer and objective wizard

**Scope:** LLM gateway (Claude, OpenAI, Azure, Ollama), versioned prompts, cost tracking and caps, Planner agent, `ProjectPlan` with reasons and confidence, editable wizard, basic agent log, evaluation set of objectives in French, English and Arabic.

**Accepted when**
- [ ] One objective produces a complete plan; each suggestion can be accepted, edited or deleted, then saved as configuration v1.
- [ ] It works with Claude and with one named Ollama model; evaluation scores for both are published.
- [ ] With the LLM off, a project can still be created from a template.
- [ ] Reaching the spending cap stops calls with a clear message.
- [ ] CI uses recorded responses, so it needs no key.

**Risks:** suggested competitors or URLs may not exist (mitigation: marked unverified until the Scout checks them); small local models may fail complex schemas (mitigation: plan built section by section).

**Needs from you:** an API key and a budget.

## Phase 3: Sources, Scout and scheduling

**Scope:** Scout agent, search provider, sitemaps, CSV and Excel import, encrypted credentials, generated extraction schemas, drift detection, change detection, schedules, source health score.

**Accepted when**
- [ ] The Scout proposes at least 10 relevant URLs for the reference objective, each with reason, robots status and reachability.
- [ ] Nothing is collected from a source nobody approved.
- [ ] Approved sources run on schedule, once per slot, even with two workers.
- [ ] A changed demo page is detected as drift and a new schema is proposed.

**Risks:** many retail sites block crawlers or forbid it in their terms (mitigation: show the status honestly, suggest feeds, APIs or imports).

**Needs from you:** agreement on a search provider, which may be paid.

## Phase 4: Documents and questions

**Scope:** upload (PDF, DOCX, PPTX, XLSX, CSV, TXT, HTML), parsing, embeddings, hybrid search (words and vectors), chat with citations, personal-data detection, retention.

**Accepted when**
- [ ] An uploaded PDF answers questions with a citation that opens the right page.
- [ ] A question without an answer in the documents gets "not found", not a guess.
- [ ] One organisation's documents never appear in another's results.
- [ ] A document containing hidden instructions does not change the agent's behaviour.

**Risks:** scanned PDFs need OCR (mitigation: detect and warn; OCR as a plugin); changing the embedding model requires re-indexing (mitigation: model name stored with each vector).

**Needs from you:** permission to send documents to an external embedding provider, or a local model.

## Phase 5: Dashboards and analyses

**Scope:** semantic layer, `DashboardSpec`, Designer agent, drag-and-drop builder, "Ask your data", new analyses in this order: price index by country, promotions, assortment gaps, share of voice, sentiment, anomalies, forecast, battlecards, weekly briefing.

**Accepted when**
- [ ] The agent creates a valid dashboard that the user can edit and save.
- [ ] Every chart shows its query and the records behind it.
- [ ] No path exists from model output to SQL text, checked by tests with hostile input.
- [ ] Forecasts show their method and uncertainty, and are refused when history is too short.

**Risks:** the longest phase (mitigation: deliver builder and first three analyses, then the rest).

## Phase 6: Agents and alerts

**Scope:** full framework (permissions, budgets, approvals), timeline screen, Matcher with review queue, Analyst, Report Writer, Watcher, delivery to email, Slack, Teams and webhooks.

**Accepted when**
- [ ] A simulated price drop triggers one alert, delivered to a webhook.
- [ ] A run paused for approval survives a worker restart.
- [ ] An agent that exceeds its budget or permissions is stopped, and the timeline says why.

**Risks:** too many alerts (mitigation: grouping, quiet hours, minimum change).

## Phase 7: Platform for several organisations

**Scope:** roles, invitations, SSO, audit log, API keys, public API v1, SDKs, signed webhooks, MCP with API keys, plugin system, compliance screens.

**Accepted when**
- [ ] A Viewer cannot change anything, tested on every route.
- [ ] Sensitive actions appear in the audit log.
- [ ] An example plugin is installed without changing the core.
- [ ] A security review of the whole application is done and its serious findings are fixed.

**Risks:** plugins run with full access to the process (mitigation: only administrators install them; documented as trusted code).

## Phase 8: Reports and operations

**Scope:** branded templates, DOCX, PPTX and XLSX exports, scheduled delivery, comments and share links, tracing, metrics, production Compose, optional Helm, backups, complete documentation.

**Accepted when**
- [ ] A branded report is delivered on schedule.
- [ ] One trace covers API, worker, agent and LLM call.
- [ ] A restore from backup is performed and timed on a clean machine.

## Extra ideas, by priority

| Priority | Idea | Where |
|---|---|---|
| 1 | Competitor discovery from the objective | Phases 2 and 3 |
| 1 | Source quality score and health monitoring | Phase 3 |
| 1 | LLM cost dashboard | data in Phase 2, screen in Phase 5 |
| 2 | Promotion detection, assortment gaps by country | Phase 5 |
| 2 | Weekly briefing and battlecards | Phases 5 and 6 |
| 2 | What-if price simulation (simple arithmetic on collected data) | Phase 5 |
| 3 | Review mining by aspect | after Phase 5, official APIs only |
| 3 | Slack or Teams bot | after Phase 7 |
| 3 | Job postings, press releases, tenders, patents | templates and plugins after Phase 7 |
| 4 | Browser extension, knowledge graph, price elasticity | later; elasticity needs sales data |

## Decisions needed

| # | Decision | Needed before | If nothing is said |
|---|---|---|---|
| 1 | Approve this architecture and roadmap | Phase 0 | nothing starts |
| 2 | Which repository, and which version of `cleaning.py` and `matching.py` is right (this folder or the M4 clone) | Phase 0 | new local copy of this folder, nothing pushed |
| 3 | Who v2 is for and who maintains it | Phase 7 | stop and review after Phase 6 |
| 4 | LLM key and monthly budget | Phase 2 | build with recorded responses; live acceptance stays open |
| 5 | Search provider, embedding provider | Phases 3 and 4 | ask again at that time |
