# M6 — Reporting, Visualization & Integration · Yahya Jada

**Mission:** present the intelligence (screens, charts, PDF/CSV reports), prove the whole chain works end to end,
and lead the presentation. You are the person who checks that six parts make one product.

## You own

| File | What it does |
|---|---|
| `data-engine/data_engine/reporting/__init__.py` | `render_pdf()` (Jinja2 + WeasyPrint, HTML fallback) and `render_csv()` with record ids |
| `reporting/templates/report.html.j2` | The PDF: key findings with evidence, comparison, price monitoring, SWOT per competitor, news trends, collection and quality, limitations |
| `frontend/src/features/analysis/AnalysisTab.tsx` | Competitor cards, findings, grouped bar chart, comparison table, price changes, limitations |
| `frontend/src/features/analysis/SwotSection.tsx`, `TrendsSection.tsx` | SWOT 2×2 per competitor, share-of-voice chart, trend table |
| `frontend/src/features/reports/ReportsTab.tsx` | Downloads per execution |
| `data-engine/tests/test_reporting.py` | CSV and PDF/HTML output |
| `backend/tests/test_e2e.py` | **The acceptance scenario**, twice: create → sources → launch → records → 4 analyses → report → second run |
| `docs/demo-script.md` | The presentation plan |

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
python -m pytest -q data-engine\tests\test_reporting.py
cd backend; python -m pytest -q tests\test_e2e.py          # the whole chain, needs Chromium (~15 s)
```

## Before Thursday (must)

- [ ] Push reporting (step 4), the two visualization folders onto **Boudli's** branch (step 6), then the end-to-end test (step 7).
- [ ] **Integration check after each merge:** pull `main`, run `.\scripts\run-tests.ps1`, open an issue on the board for anything broken, assigned to its owner.
- [ ] Rehearse the **live price change** (see the demo script) at least twice; time it.
- [ ] Build the **backup folder** on Wednesday: PDF report, CSV, screenshots of every tab, on the desktop and a USB key.
- [ ] Run the two full rehearsals with the team (Wednesday), with a timer, on the presentation laptop.
- [ ] Be able to explain: why every finding has evidence, how the PDF is built, what the end-to-end test proves.

## After Thursday (backlog)

- A chart inside the PDF (SVG in the template), a cover page, an executive summary written from the findings.
- Export to Excel (openpyxl) for analysts.

## In the demo (≈1 min intro + 1.5 min report + closing)

Open with the README diagram (the problem and the six parts). Later: the live price change in `products.json`,
relaunch, then download the PDF and scroll to the SWOT and trends. Close with limitations and next steps.
