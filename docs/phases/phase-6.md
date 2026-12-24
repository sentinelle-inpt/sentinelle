# Phase 6: agents and alerts

Branch `feat/v2-phase-6-agents-alerts`, 23 December 2026.

## What changed

- **Alerts:** six kinds of rules, checked after each run, grouped in one alert per rule, with quiet hours.
- **Delivery:** e-mail, Slack, Teams, signed webhooks. Addresses are encrypted; failures are tried again.
- **Agents:** Analyst, Report Writer (sends nothing before approval) and Matcher (gives opinions only).
- **Names to compare:** pairs that look alike wait for a person. The answer applies to past and future data.
- **Recovery:** a run left by a dead worker starts again after its last finished step.

Files: `data_engine/alerts.py`, `agents/sentinelle_agents/writers.py`, `backend/app/{delivery,matching}.py`, `backend/app/core/crossing.py`, `backend/app/api/alerts.py`, migration `0008`, `frontend/src/features/{alerts,agents}/`.

## Acceptance

| Criterion | State |
|---|---|
| A simulated price drop triggers one alert, delivered to a webhook | Met in tests, and on the Docker stack: received by another container after 22 seconds |
| A run paused for approval survives a worker restart | Met. The crash is simulated in the database, by leaving the run as a dead worker would |
| An agent that exceeds its budget or permissions is stopped, and the timeline says why | Met for time, tokens and tools |

## Demo

Open **Alerts**, add a rule, import a CSV and run; import it again with a lower price and run.

## New dependencies

None.

## Known limits

- E-mail, Slack and Teams have not been tried with real accounts; their message formats are tested, their servers are not.
- A message can arrive twice if a worker stops between sending and noting it.
- Texts need an AI key; no real model has written one yet.
- An approved summary goes to all channels, without a choice.
