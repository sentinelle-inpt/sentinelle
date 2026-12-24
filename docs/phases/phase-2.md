# Phase 2: language models and objective wizard

Branch `feat/v2-phase-2-llm-wizard`, 23 December 2026.

## What changed

- **One door to language models.** Claude, OpenAI, Azure and Ollama, chosen in settings. The gateway applies a monthly budget per organisation, a rate limit and a cache, and validates every answer.
- **Planner agent.** Turns an objective in French, English or Arabic into a plan. Each suggestion has a reason and a confidence level. Invalid suggestions are left out and reported.
- **New project page.** Describe an objective, start from a template, or set everything by hand.
- **Plan review.** Keep, edit, remove or add each line. The result is configuration version 1. What was proposed and what was decided are both stored.
- **Agent log.** Steps, model, time, tokens and cost, in the plan and in the project's configuration page.
- **Extraction rules** can now be edited on an existing source, because a plan proposes pages without them.
- **Evaluation set.** Nine objectives, three per language, scored by code rather than by another model.

Files: `llm/`, `agents/`, `backend/app/agents.py`, `backend/app/llm.py`, `backend/app/api/agents.py`, migration `0004`, `contracts/sentinelle_contracts/plan.py`, `frontend/src/features/plan/`, `frontend/src/features/agents/`.

## Acceptance

| Criterion | State |
|---|---|
| One objective produces a plan; lines can be accepted, edited or deleted, then saved as version 1 | Met with recorded answers |
| Works with Claude and one named Ollama model; both scores published | **Open:** needs an API key and Ollama. The evaluation script is ready |
| With the AI off, a project can be created from a template | Met |
| Reaching the spending cap stops calls with a clear message | Met |
| CI needs no key | Tests use recorded answers. The workflow itself has not run: nothing is pushed |

## Run and demo

1. `docker compose up -d --build --wait`
2. Without a key: **New project**, then **Use this template** on a demo template, then launch a run.
3. With a key: set `LLM_DEFAULT` and the key in `.env` (see [Administration](../guide/admin.md)), restart, write an objective, review the plan and create the project.

To close the open criterion:

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_planner.py anthropic          # up to $3 by default
.\.venv\Scripts\python.exe scripts\evaluate_planner.py ollama/<model>
```

## Checks run on this computer

| Check | Result |
|---|---|
| Contracts, data-engine, LLM and agents | 103 passed |
| Backend, SQLite and PostgreSQL | 97 passed, 25 skipped (row-level security cases on SQLite, which has none; they pass on PostgreSQL) |
| Frontend unit tests | 12 passed |
| Browser and accessibility tests on the Docker stack | 7 passed |
| Objective to project in the browser, English and Arabic | passed, with a stand-in server that speaks Ollama's protocol and returns a recorded plan |
| Lint, strict types, module boundaries, documentation build | passed |

Not run: a real model, the GitHub Actions workflow, `pip-audit` and `npm audit`.

## New dependencies

| Dependency | Why |
|---|---|
| anthropic, openai | official clients of the model providers |
| langgraph | runs the agent steps; version 1 already used it |

## Known limits

- **No real model has answered yet.** Plan quality is unknown until the evaluation has run.
- Competitors and addresses are not checked. The Scout of Phase 3 does this.
- Page sources need extraction rules written by hand before the first run. Phase 3 generates them.
- The frequency, news searches, key figures and charts are saved but nothing uses them yet (Phases 3 and 5).
- The plan is asked for in one request. Small local models may fail; building it section by section is the fallback if the evaluation shows it.
- If a worker is killed in the middle of a plan, that run stays "running". Start a new one. Phase 6 adds recovery.
- Edits made during the review are lost if the page is reloaded before the project is created.
- Messages from the server and the names of chart dimensions are in English in every language.
