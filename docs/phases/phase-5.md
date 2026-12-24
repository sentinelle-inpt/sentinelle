# Phase 5: dashboards and analyses

Branch `feat/v2-phase-5-dashboards`, 23 December 2026.

## What changed

- **Semantic layer** (`backend/app/semantic.py`). A query is a metric, a calculation, up to two groupings and filters, all from the project's own lists. It becomes one statement with bound parameters.
- **Dashboards** with versions, an editor (drag, or buttons for the keyboard), shared filters, and the query and records behind each chart.
- **Dashboard Designer** and **Ask your data.** The model receives names, never figures, and returns a query that a program checks.
- **Eight analyses:** price level by country, promotions, assortment gaps, tone of the news (AI), unusual prices, forecast, battlecards, briefing. Share of voice already existed in news trends.

## Fixed on the way

Found by loading 40 days of prices into a real run; all come from Phase 3 imports:

- Dated history was compared as if it were today's price.
- The `country` and `currency` columns of an import were ignored, so a price in euros could be read as dirhams.
- A price unchanged from one day to the next was dropped as a duplicate.

## Acceptance

| Criterion | State |
|---|---|
| The agent creates a valid dashboard that the user can edit and save | Met with a recorded model answer. **Open:** a real model |
| Every chart shows its query and the records behind it | Met |
| No path from model output to SQL text | Met: hostile metrics, groupings, operators and values, on SQLite and PostgreSQL |
| Forecasts show method and uncertainty, and are refused when history is short | Met. In a simulation of 400 series, the range must hold between 68% and 92% of the time (aim: 80%) |

## Demo

Import a CSV with dated prices, run the project, open **Dashboards**, select **Create a dashboard**.

## New dependencies

None.

## Known limits

- No maps or scatter plots, no export or sharing of a dashboard (Phase 8).
- A query reads at most 100,000 measurements and shows at most 500 groups; beyond, it asks for a filter.
- Titles made without AI, and findings, are in English.
- Forecasts use the last value or a straight line, with no seasons.
