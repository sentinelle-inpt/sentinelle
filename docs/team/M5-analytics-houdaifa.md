# M5 — Competitive Intelligence & Analytics · Houdaifa

**Mission:** turn clean data into competitive intelligence a decision-maker can trust: who is cheapest, who moved,
each competitor's strengths and weaknesses, what the news talks about. Every finding cites its evidence.

## You own

| File | What it does |
|---|---|
| `data-engine/data_engine/analytics/__init__.py` | `run_analyses()`: runs only the modules the user selected (R-16) |
| `analytics/competitor_comparison.py` | **Required MVP analysis:** price per product and competitor, cheapest, gap %, price index (100 = lowest), findings + evidence, limitations |
| `analytics/price_monitoring.py` | Changes since the previous execution; the first run is a baseline, never invented |
| `analytics/swot.py` | Data-derived SWOT per competitor: cheapest/dearest products, catalogue gaps, stock problems, near-cheapest opportunities, rivals undercutting, recent price cuts, news leadership |
| `analytics/trends.py` | News trends: share of voice per competitor, most discussed products, topic keywords; rising/falling/new against the previous run |
| `data-engine/tests/test_analytics.py` | Comparison, monitoring baseline + change, SWOT content, trends baseline + rising |

## Run and test your part alone

```powershell
.\.venv\Scripts\activate
python -m pytest -q data-engine\tests\test_analytics.py      # no browser, ~1 s
```

## Before Thursday (must)

- [ ] Push your part (step 3), after Morad's and Hibattullah's are merged.
- [ ] Read each module with the demo results open in the Analysis tab, and check every number by hand once (e.g. gap % for the Galaxy S26: (8 999 − 8 799) / 8 799 = 2.3 %).
- [ ] Prepare the **live price change** explanation with Yahya: AtlasMobile Galaxy S26 8 799 → 8 499 gives "AtlasMobile cut Samsung Galaxy S26 by 3.4%" in price monitoring, and a new threat in NovaTel's and SoukPhone's SWOT.
- [ ] Be able to explain: the price index, why only products sold by two competitors are compared, why SWOT is "data-derived" and not strategy, why trend confidence is "low" with 8 articles.

## After Thursday (backlog)

- Trend detection over more than two runs (a time series per term) once executions are scheduled.
- Weighted SWOT (importance by product price or sales rank); sentiment on news (carefully labelled).
- An optional LLM-written summary of the findings that may only reuse numbers from the results.

## In the demo (≈2 min)

Analysis tab: the key findings with their evidence links, the comparison chart, the SWOT grid, the news share of voice.
Then, after Yahya's live price change: the price-monitoring finding and the new threat in the SWOT.
