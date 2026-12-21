# M2 — Frontend & UX · Boudli Mohammed

**Mission:** everything the analyst sees and clicks, except the analysis and report visualizations (Yahya, M6).
The app must make the chain *configuration → execution → results* obvious to someone seeing it for the first time.

## You own

| File | What it does |
|---|---|
| `frontend/src/api/client.ts` | Fetch wrapper: JWT, readable error messages, protected downloads |
| `frontend/src/api/schema.d.ts` | **Generated** from the backend (`npm run gen:api` / `gen:api:file`): never edit by hand |
| `frontend/src/app/App.tsx` | Routes, login guard, top bar |
| `frontend/src/components/ui.tsx` | Button, Card, Badge, Field, Input, Table, Stat… shared by every screen |
| `frontend/src/features/auth/LoginPage.tsx` | Login / register |
| `frontend/src/features/projects/*` | Project list, project page with its 6 tabs, Overview, Configuration & Sources |
| `frontend/src/features/wizard/WizardPage.tsx` | The 5-step creation wizard: general info, objectives + analyses, research scope, sources, review (draft or launch) |
| `frontend/src/features/executions/*` | Run history, live stages and tasks (polling every 2 s), agent log, cancel, execution picker |
| `frontend/src/features/data-explorer/*` | Raw vs processed records, quality indicators, screenshot evidence viewer |

Stack: React 19, TypeScript, Vite, Tailwind CSS 4, TanStack Query, React Router 7.

## Run and test your part alone

```powershell
cd frontend
npm install
npm run dev        # http://localhost:5173 (the backend must run: Docker or scripts\dev-no-docker.ps1)
npm run build      # type-check + build, exactly what CI runs
```

## Before Thursday (must)

- [ ] Push your part (step 6 in `docs/git-multi-account.md`); Yahya then adds the two visualization folders to **your** branch before you open the PR.
- [ ] Click through every screen with the demo project and write down anything confusing; fix the two worst (wording, empty states, alignment).
- [ ] **Wizard rehearsal:** create a project in under 90 seconds in front of the team (you do it live on Thursday).
- [ ] Be able to explain: how the token reaches the API, why `schema.d.ts` is generated, how polling stops when an execution finishes, why each results tab shows which execution it belongs to (R-14).

## After Thursday (backlog)

- Source edit form (with M1's `PATCH` endpoint), "Test this schema" preview in the wizard.
- Toasts for success/errors, Data Explorer pagination and competitor filter.
- Optional: move primitives to shadcn/ui, one component at a time.

## AI agents that help you

**Playwright MCP** (`npx @playwright/mcp@latest`, added to VS Code or Claude Code): ask the assistant to log in and walk through the wizard; it finds broken flows quickly. Copilot / Claude Code for components; always read the diff and run `npm run build`.

## In the demo (≈2 min)

Create a project live with the wizard and save it as a draft. Show the Configuration tab and its version history.
Then open the seeded demo project and launch it: the stages turn green live in the Executions tab.
