# Phase 3: sources, Scout and scheduling

Branch `feat/v2-phase-3-sources-scout`, 23 December 2026.

## What changed

- **Source Scout.** Proposes pages and feeds, then opens each one through the egress guard to report robots.txt, reachability and announced feeds.
- **Approval.** A proposal is stored apart from sources. Approving it is the only way it becomes one, and an address that robots.txt forbids cannot be approved.
- **Generated extraction rules.** An agent writes CSS rules for a page, a program tries them on that page, and a person approves them. Only plain selectors are accepted: Crawl4AI's computed fields, which evaluate expressions, are refused.
- **Change and drift detection.** Each run is compared with the last good one, by content and then by screenshot. When a layout breaks, new rules are requested.
- **Schedules.** Hourly to monthly, in the project's time zone.
- **Imports.** CSV and Excel, with dated rows for price history.
- **Stored keys.** Encrypted per organisation, bound to one host, removed from anything an API echoes back.
- **Source health.** Reliability over the last ten runs.

Files: `acquisition/discovery.py`, `acquisition/extraction.py`, `connectors/file_connector.py`, `scout.py`, `extractor.py`, `backend/app/{sources,scheduling,credentials,search}.py`, `backend/app/api/sources.py`, migration `0005`, `frontend/src/features/collection/`.

## Acceptance

| Criterion | State |
|---|---|
| The Scout proposes at least 10 relevant addresses for the reference objective, each with reason, robots status and reachability | The checks are met, on demo pages with a recorded model answer. **Open:** relevance for the real objective needs a model key |
| Nothing is collected without approval | Met: `test_scout_proposes_ten_checked_addresses_and_collects_nothing` |
| A slot runs once, even with two workers | Met: eight workers race for one slot on PostgreSQL, `test_two_workers_run_a_slot_once` |
| A changed page is detected and new rules proposed | Met end to end with a browser and a recorded model answer: `test_a_changed_page_gets_new_rules_after_approval` |

## Demo

1. In a project, open **Collection**.
2. Switch on **Automatic runs** and save: the next run is shown.
3. Import a CSV with `name;price;currency;competitor;observed_on`, then launch a run: each row keeps its own date.
4. With an AI key, select **Propose sources**, then approve one.

## New dependencies

None new to install. The engine now declares Beautiful Soup and defusedxml itself; they already came with Crawl4AI and the backend.

## Known limits

- No real model has written rules or proposed sources yet, and the Brave search has not been called.
- A page that loads its items after a click needs a **Wait for** value or an API; the Scout does not detect this.
- Existing collections have no profile, so change detection starts at the second run after the upgrade.
- PostgreSQL gives the scheduler one function that crosses organisations. It returns organisation identifiers only.
- Connected folders (SharePoint, Google Drive) are not built.
