# P2 — Frontend: shell, wizard, sources, executions, Data Explorer

**Mission:** everything the analyst sees and clicks, except the analysis and report screens (P5).
The app must make the chain *configuration → execution → results* obvious.

## You own

| File | What it does |
|---|---|
| `frontend/src/api/client.ts` | Fetch wrapper with the JWT, error messages, protected downloads |
| `frontend/src/api/schema.d.ts` | **Generated** from the backend (`npm run gen:api`): never edit by hand |
| `frontend/src/app/App.tsx` | Routes, auth guard, top bar |
| `frontend/src/components/ui.tsx` | Button, Card, Badge, Field, Input, Table, Stat… reused everywhere |
| `frontend/src/features/auth/LoginPage.tsx` | Login / register |
| `frontend/src/features/projects/*` | Projects list, project page with its 6 tabs, Overview, Configuration & Sources |
| `frontend/src/features/wizard/WizardPage.tsx` | The 5-step creation wizard (save as draft or launch) |
| `frontend/src/features/executions/*` | Run history, live stages and tasks (polling every 2 s), agent log, cancel |
| `frontend/src/features/data-explorer/*` | Raw vs processed records, quality indicators, screenshot evidence viewer |

Stack: React 19 + TypeScript + Vite, Tailwind CSS v4, TanStack Query (cache + polling), Recharts, React Router 7.

## Run and test your part alone

```powershell
cd frontend
npm install
npm run dev            # http://localhost:5173 ; /api is forwarded to http://localhost:8000
npm run build          # type-check + production build (CI runs this)
```

You need the backend running (Docker, or `scripts\dev-no-docker.ps1`).

## Your tasks

- [ ] **Source edit form** in Configuration & Sources (uses P1's `PATCH` endpoint); show the SSRF refusal message from the API under the URL field.
- [ ] **Schema helper:** in the wizard's source step, a "Test this schema" button that calls a backend preview endpoint (ask P1 / P3) and shows the first 3 extracted items, so users see a wrong selector before launching.
- [ ] **Toasts** for success/error (e.g. "Execution launched", "Version 3 saved").
- [ ] **Data Explorer pagination** (the API already supports `limit`/`offset`) and a filter by competitor.
- [ ] **Accessibility pass:** every input has a label, focus is visible, colours are not the only signal (status badges have text, already true).
- [ ] Optional, if the course expects it: switch primitives to **shadcn/ui** (`npx shadcn@latest init`), one component at a time.

## Rules

- Never call `fetch` directly in a component: go through `api` in `client.ts`.
- When P1 changes the API: `npm run gen:api` (or `gen:api:file`), commit `schema.d.ts`, fix what `npm run build` reports.

## AI agents that help you

- **Playwright MCP** (`npx @playwright/mcp@latest`, added to Claude Code / VS Code Copilot as an MCP server): ask the assistant to open http://localhost:5173, log in and click through the wizard. It finds broken flows faster than clicking yourself.
- **Copilot / Claude Code** for components: "make this table sortable by price", then review the diff.

## In the demo (≈2 min)

Create a project live with the wizard (5 steps, save as draft), show the Configuration tab and its version history,
then launch the seeded demo project and let the stages turn green live in the Executions tab.
