# Sentinelle | Project archive

For FastAPI integration, use **npm run dev** in frontend after installing dependencies with **npm ci**. The public page at / links to /login or /projects. Registration is also available at /register. Open the archive in list view to delete projects.

For an offline rehearsal, run **npm run standalone**, then open **Sentinelle-Archive.html** in Chrome or Edge and choose **Accéder aux projets**. Changes are stored in the browser. Use sample information only.

## Browse the archive

Drag or swipe the cases, press the left and right arrow keys, or select a neighboring case. Click the center case or **Open project** to see the dashboard. The three view buttons switch between gallery, grid, and list. Search and status filters apply in all three views. For the fastest presentation, switch to list view before opening a project by name.

The gallery draws on the physical archive concept of [DISC](https://discarchive.art/) and the numbered editorial work of [Onion Creative Studio](https://www.onioncreative.studio/). The case artwork is original AI-generated imagery in `frontend/src/covers.png`. The covers use CSS perspective, reflections, and transitions. The site respects the system reduced-motion preference. Project names and industries select one of six cover images or an abstract fallback.

## Two-minute presentation

| Time | Action | What to explain |
| --- | --- | --- |
| 0–20 s | Select **New project**. Enter **Laptops Morocco**, a description and an industry. | These fields describe the project. |
| 20–40 s | Enter **Compare laptop prices and stock** and select **SWOT analysis**. | Choose modules and a currency. |
| 40–55 s | Enter **Pricing, availability** as topics and **laptop, SSD** as keywords. | Set region, language, period and maximum items per source. |
| 55–75 s | Add **Novatel** as source name and competitor. Enter `http://demo-sites/novatel.html` as a static page, then click **Next**. | Each source identifies where to collect data. Next also saves a completed source entry. |
| 75–90 s | Review the summary and click **Save as draft**. Point to the draft in Projects. | No data collection starts until launch. The server validates the configuration first. |
| 90–120 s | Open **Smartphones Morocco → Configuration & Sources**. Expand versions 1 and 2. Open **Data Explorer** and change the execution. | Each execution keeps its configuration version. Selecting a different run changes the records, analysis and reports together. |

For another rehearsal, open the draft, go to Executions and choose **Launch execution**. Watch acquisition, processing, analysis and reporting. Try **Raw records → Screenshot** and **Reports → Download**. The standalone demo simulates the worker, source evidence, findings and CSV. No scraping or account creation occurs. A different URL entered in the demo does not change the sample product catalogue.

## Run the React project

The editable app is in `frontend`. It uses React 19, TypeScript, Vite, Tailwind CSS 4, React Router 7 and TanStack Query. Use Node 22.12+ or 24 with npm. In PowerShell, start at the repository root.

```powershell
Set-Location frontend
npm.cmd ci
npm.cmd run demo
```

Open [localhost:5174](http://localhost:5174) to rehearse with the React source and simulated API. Rebuild the standalone offline HTML from the same React source with **npm run standalone**. This file uses hash navigation and simulated data.

For the team backend, start FastAPI and the worker according to your team's instructions. Stop the demo server with Ctrl+C and use these commands from the frontend folder.

```powershell
npm.cmd run build
npm.cmd run dev
```

Open [localhost:5173](http://localhost:5173). Register or log in with an account known to the backend. The dev server forwards /api to http://127.0.0.1:8000. If the service is elsewhere, set `$env:VITE_API_PROXY` to its base URL before launching Vite. In production serve the dist folder with an SPA fallback to index.html and route /api to FastAPI. Never put credentials in the frontend.

The Docker demo URL in the walkthrough requires the team demo service. For the team's local fallback use `http://127.0.0.1:8765/novatel.html` only when that demo source and the backend's demo configuration are running. The backend determines allowed source URLs.

## Where to start reading

| File under frontend/src | Responsibility |
| --- | --- |
| main.tsx and app/App.tsx | App startup, sign-in guard, navigation and logout. |
| api/client.ts | Login uses a form. The session token travels in the Authorization header as a Bearer token, including for protected downloads. A 401 clears the matching session. |
| api/schema.d.ts | Generated TypeScript contract. Regenerate with `npm.cmd run gen:api:file` from the supplied OpenAPI snapshot or `npm.cmd run gen:api` against the team's running API. Review changes and rebuild. |
| features/wizard/WizardPage.tsx and model.ts | The five steps, source validation, draft creation, adding sources, server validation and launch. A retry resumes after confirmed writes during the same wizard session. |
| features/projects/ProjectPage.tsx | The six tabs share the run ID through the URL. |
| features/executions/useExecutions.ts | Rechecks pending or running executions every two seconds. The interval stops on terminal status. |
| features/data-explorer/DataExplorerTab.tsx | Record search, pagination, quality indicators and a protected evidence viewer. |
| features/projects/OverviewTab.tsx and ResultPanels.tsx | Overview compares the first 200 processed records and labels partial coverage. Results and downloads are scoped to one execution. |

## Hand-off and testing

The contract checks compare all documented endpoints with the bundled OpenAPI snapshot. The browser tests cover the production app with example API payloads and the standalone offline demo.

From the frontend folder with Chrome installed, run the following commands.

```powershell
npm.cmd ci
npm.cmd --prefix tests install
npm.cmd --prefix tests run verify
```

The tests exercise browser behavior with simulated responses. Live authentication, URL acceptance, worker execution, evidence storage and generated reports require the team backend.
