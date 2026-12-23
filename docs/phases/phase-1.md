# Phase 1: any market

Branch `feat/v2-phase-1-generalisation`, 23 December 2026. This report was written during Phase 2, from the code and its tests.

## What changed

- **Any market.** A project declares what it observes: entity types, attributes, units and variants. No product, brand or currency name remains in processing or analytics; a test checks it.
- **Templates.** Six YAML files, two of which run on the fictional demo pages: smartphones and software pricing. The screen to choose one arrived in Phase 2.
- **Observations.** One row per measured value, with entity, variant, competitor, country and date.
- **Currencies.** Dated exchange rates, from the European Central Bank or an imported CSV. Each conversion states its rate, date and source.
- **Reproducible runs.** Sources are frozen inside the configuration version.
- **Filters.** Country, language, keywords and date range now change the results.

## Acceptance

| Criterion | Evidence |
|---|---|
| Smartphone demo runs from a template | `test_e2e.py` |
| SaaS template runs with no code change | `test_second_market_runs_from_its_template` |
| No market vocabulary in the code | `test_no_market_vocabulary_in_the_code` |
| Conversion shows rate, date and source | `test_conversion_states_rate_date_and_source` |
| Date range changes analyses and reports | `test_date_range_changes_results_and_report` |

## Known limits

- Entity types can be edited in the plan review (Phase 2), not yet on an existing project.
- Exchange rates are managed through the API only.
