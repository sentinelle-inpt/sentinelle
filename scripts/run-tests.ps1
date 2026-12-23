<#
.SYNOPSIS  Runs the same checks as CI. Use before opening a pull request.
.EXAMPLE   .\scripts\run-tests.ps1           # all
           .\scripts\run-tests.ps1 -Fast     # skips tests that need a headless browser
.NOTES     PostgreSQL tests run if the v2 database is up:  docker compose up -d postgres
#>
param([switch] $Fast)
$repo = Split-Path $PSScriptRoot -Parent
$bin = "$repo\.venv\Scripts"
$marker = if ($Fast) { @("-m", "not browser") } else { @() }
$env:PYTHONUTF8 = "1"
if (-not $env:TEST_PG_ADMIN_URL -and (Test-NetConnection 127.0.0.1 -Port 5442 -InformationLevel Quiet -WarningAction SilentlyContinue)) {
    $env:TEST_PG_ADMIN_URL = "postgresql+psycopg://sentinelle:sentinelle@127.0.0.1:5442/postgres"
}
$failed = @()
function Invoke-Check([string] $Name, [scriptblock] $Block) {
    Write-Host "== $Name" -ForegroundColor Cyan
    & $Block
    if ($LASTEXITCODE -ne 0) { $script:failed += $Name }
}
Push-Location $repo
Invoke-Check "lint" { & "$bin\ruff.exe" check . }
Invoke-Check "types" { & "$bin\mypy.exe" }
Invoke-Check "module boundaries" { & "$bin\lint-imports.exe" }
Invoke-Check "packages" { & "$bin\python.exe" -m pytest -q contracts/tests data-engine/tests llm/tests agents/tests --import-mode=importlib @marker }
Set-Location "$repo\backend"
Invoke-Check "backend" { & "$bin\python.exe" -m pytest -q tests @marker }
Set-Location "$repo\frontend"
Invoke-Check "frontend lint" { npm run lint }
Invoke-Check "frontend tests" { npm test }
Invoke-Check "frontend build" { npm run build }
Pop-Location
if ($failed) { Write-Host "FAILED: $($failed -join ', ')" -ForegroundColor Red; exit 1 }
Write-Host "Everything passed." -ForegroundColor Green
