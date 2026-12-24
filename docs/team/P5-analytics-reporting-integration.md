# P5 — Analytics, reporting, end-to-end integration, demo

**Mission:** turn clean data into findings a decision-maker can trust, deliver them as screens and a PDF,
prove the whole chain works end to end, and lead the presentation.

## You own

| File | What it does |
|---|---|
| `data-engine/data_engine/analytics/competitor_comparison.py` | Required MVP analysis: prices per product and competitor, cheapest, gap %, price index, findings **with evidence**, limitations |
| `analytics/price_monitoring.py` | Optional module (DQ-08): changes since the previous execution; first run = baseline, never invented |
| `data-engine/data_engine/reporting/` + `templates/report.html.j2` | PDF (Jinja2 + WeasyPrint, HTML fallback) and CSV with record ids |
| `frontend/src/features/analysis/AnalysisTab.tsx` | Competitor cards, findings with evidence links, grouped bar chart, comparison table, price changes, limitations |
| `frontend/src/features/reports/ReportsTab.tsx` | Downloads per execution |
| `backend/tests/test_e2e.py` | The acceptance scenario, twice (second run checks price monitoring) |
| `docs/demo-script.md` | The presentation plan |

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
python -m pytest -q data-engine\tests\test_analytics_reporting.py     # no browser
cd backend; python -m pytest -q tests\test_e2e.py                     # full chain, needs Chromium
```

## Your tasks

- [ ] **Third module (DQ-08 choice):** *trend detection* on news keywords (count of keywords per competitor across executions) or *basic SWOT* built from the comparison (strength = cheapest on N products, weakness = missing stock…). Add it to `AnalysisType`, `run_analyses`, the Analysis tab and the PDF.
- [ ] **PDF quality:** a chart in the PDF (render the price comparison as an SVG in the template), a cover page with project, execution, config version and date.
- [ ] **Executive summary** at the top of the report: three sentences generated from the findings (deterministic text; an LLM version is optional and must cite the evidence ids).
- [ ] **Integration owner:** after each merge to `main`, run `docker compose up --build` + seed + one execution; open an issue for anything broken, assigned to its owner.
- [ ] **Demo rehearsal** twice with the whole team, timed (see `docs/demo-script.md`).

## Rules

- No finding without evidence (`Evidence` with `raw_record_id` + `source_url`).
- Every result lists its limitations; confidence is stated (`low` / `medium` / `high`).

## AI agents that help you

- **Copilot / Claude Code** for the Recharts and Jinja2 templates.
- An LLM may *write* the executive summary from the findings JSON, but the numbers in it must come from the analysis result, and the prompt must forbid new numbers.

## In the demo (≈2 min + intro/closing)

Open the Analysis tab: "AtlasMobile is the cheapest on 3 of 3 comparable products", click an evidence link,
show the limitations. Then the **live price-change moment** (see the demo script) and download the PDF.
