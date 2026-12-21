# Troubleshooting

## Setup on Windows

| Symptom | Cause | Fix |
|---|---|---|
| `running scripts is disabled on this system` | PowerShell policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` (once) |
| `No suitable Python runtime found` | Python 3.12 missing | `winget install --id Python.Python.3.12 -e`, then open a new terminal |
| `metadata-generation-failed` while installing (e.g. `fastuuid`) | Python 3.15 or ARM64 Python: no ready-made wheel | Use 64-bit Python 3.12 (`py -3.12 -m venv .venv`) |
| Two virtual environments (`.venv`, `.venv-1`) | VS Code created one | Keep `.venv`, delete the other, *Python: Select Interpreter* → `.venv` |
| `UnicodeEncodeError: 'charmap'` | Windows default encoding | All files are written as UTF-8; also set `$env:PYTHONUTF8="1"` |

## Docker

| Symptom | Fix |
|---|---|
| Docker Desktop says WSL 2 is missing | `wsl --install` in an admin PowerShell, reboot, start Docker Desktop again |
| `port is already allocated` (5432, 6379, 8000, 5173) | Another program uses the port: stop it, or change the left number in `docker-compose.yml` (`"5433:5432"`) |
| Backend restarts in a loop | `docker compose logs backend`: usually PostgreSQL not ready yet (wait) or a bad `.env` value |
| Changes in `frontend/package.json` not picked up | `docker compose up -d --force-recreate frontend` (it runs `npm ci` at start) |
| Start again from an empty database | `docker compose down -v` (deletes the volumes), then `up` and seed again |

## Pipeline

| Symptom | Fix |
|---|---|
| Execution stays `pending` | The worker is not running or cannot reach Redis: `docker compose logs worker` |
| A page source is `partial`, "0 items extracted" | The CSS schema does not match the page. Open the page, DevTools Console: `document.querySelectorAll("<baseSelector>").length`. For JavaScript pages add `wait_for: "css:<selector>"`. |
| `skipped: disallowed by robots.txt` | The site forbids it. Respect it and choose another source. |
| `skipped: blocked by SSRF policy` | The URL points to a private address. Only the demo host may be allowed, through `SSRF_ALLOW_HOSTS`. |
| `Executable doesn't exist ... chromium` (without Docker) | `python -m playwright install chromium`, or `$env:BROWSER_CHANNEL="chrome"` to use the installed Chrome |
| Report downloads as `.html`, not `.pdf` | WeasyPrint's system libraries are missing (normal on Windows without Docker). The HTML report has the same content; in Docker the PDF works. |

## Frontend

| Symptom | Fix |
|---|---|
| Redirected to the login page every time | The token expired or the backend restarted with another `JWT_SECRET`: log in again |
| `npm run build` fails after a backend change | Regenerate types: `npm run gen:api` (backend running), fix the reported fields |
| Blank tab content | Open the browser console (F12): the error names the component and line |
