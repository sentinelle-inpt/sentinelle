<#
.SYNOPSIS
  Runs the whole platform WITHOUT Docker (backup plan for the demo, or a laptop where Docker fails).
  SQLite instead of PostgreSQL, no Redis (pipeline runs inside the API), files on disk instead of MinIO.

.EXAMPLE
  .\scripts\dev-no-docker.ps1            # first run installs everything (5-10 min)
  .\scripts\dev-no-docker.ps1 -SkipInstall

  Then open http://localhost:5183  and log in with demo@sentinelle.ma / Demo2026!
#>
param([switch] $SkipInstall)
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
Set-Location $repo

if (-not $SkipInstall) {
    if (-not (Test-Path ".venv")) { py -3.12 -m venv .venv }
    .\.venv\Scripts\python.exe -m pip install --upgrade pip
    .\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
    .\.venv\Scripts\python.exe -m playwright install chromium
    Push-Location frontend; npm install; Pop-Location
}

$env:DATABASE_URL = "sqlite:///$($repo -replace '\\','/')/backend/sentinelle.db"
$env:CELERY_TASK_ALWAYS_EAGER = "1"
$env:STORAGE_BACKEND = "local"
$env:LOCAL_STORAGE_DIR = "$repo\backend\storage"
$env:SSRF_ALLOW_HOSTS = "127.0.0.1"          # demo shops run on this laptop
$env:JWT_SECRET = "local-dev-only-secret-0123456789abcdef0123456789"
$env:PYTHONUTF8 = "1"
$env:CRAWL4AI_NO_CLOUD_NOTICE = "1"
$py = "$repo\.venv\Scripts\python.exe"

# 1. the fictional competitor shops on http://127.0.0.1:8775
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$repo\infrastructure\demo-sites'; & '$py' -m http.server 8775 --bind 127.0.0.1"
# 2. demo account + project
Push-Location backend; & $py -m app.seed --site http://127.0.0.1:8775; Pop-Location
# 3. API on http://localhost:8010  (env vars are inherited by the new window)
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$repo\backend'; & '$py' -m uvicorn app.main:app --port 8010"
# 4. frontend on http://localhost:5183
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$repo\frontend'; `$env:VITE_API_PROXY='http://localhost:8010'; npm run dev -- --port 5183"

Write-Host "Starting... open http://localhost:5183 in ~15 seconds (demo@sentinelle.ma / Demo2026!)" -ForegroundColor Green
