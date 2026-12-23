<#
.SYNOPSIS
  Copies ONE part's files from the unzipped starter into the current member's clone,
  so each person commits and pushes their own part from their own GitHub account.
  The order of the parts is in docs/git-multi-account.md.

.EXAMPLE
  cd C:\sentinelle-team\M3\sentinelle
  ..\..\_starter\sentinelle\scripts\copy-part.ps1 -Part M3
#>
param(
    [Parameter(Mandatory)]
    [ValidateSet("M1-skeleton", "M4", "M3", "M5", "M6-reporting", "M1-backend", "M2-frontend", "M6-frontend", "M6-e2e")]
    [string] $Part,
    [string] $Starter = "C:\sentinelle-team\_starter\sentinelle"
)
$ErrorActionPreference = "Stop"

$parts = @{
    # M1 Hanaa: repository skeleton, shared contracts, infrastructure, data-engine package shell
    "M1-skeleton"  = @("README.md", "TEAM.md", ".gitignore", ".gitattributes", ".env.example", ".github", "docs", "scripts",
                       "contracts", "docker-compose.yml", "infrastructure\docker",
                       "data-engine\pyproject.toml", "data-engine\data_engine\__init__.py", "data-engine\tests\conftest.py")
    # M4 Hibattullah: object storage + processing
    "M4"           = @("data-engine\data_engine\common", "data-engine\data_engine\processing", "data-engine\tests\test_processing.py")
    # M3 Morad: acquisition agent + demo shops
    "M3"           = @("data-engine\data_engine\acquisition", "data-engine\mcp_server.py", "data-engine\tests\test_acquisition.py",
                       "infrastructure\demo-sites")
    # M5 Houdaifa: analytics
    "M5"           = @("data-engine\data_engine\analytics", "data-engine\tests\test_analytics.py")
    # M6 Yahya: reporting
    "M6-reporting" = @("data-engine\data_engine\reporting", "data-engine\tests\test_reporting.py")
    # M1 Hanaa: backend
    "M1-backend"   = @("backend\pyproject.toml", "backend\app", "backend\tests\conftest.py", "backend\tests\test_api.py")
    # M2 Boudli: frontend shell
    "M2-frontend"  = @("frontend\package.json", "frontend\package-lock.json", "frontend\index.html", "frontend\vite.config.ts",
                       "frontend\tsconfig.json", "frontend\openapi.json", "frontend\src\main.tsx", "frontend\src\index.css",
                       "frontend\src\api", "frontend\src\app", "frontend\src\components", "frontend\src\features\auth",
                       "frontend\src\features\projects", "frontend\src\features\wizard", "frontend\src\features\executions",
                       "frontend\src\features\data-explorer")
    # M6 Yahya: visualization screens (pushed on M2's branch)
    "M6-frontend"  = @("frontend\src\features\analysis", "frontend\src\features\reports")
    # M6 Yahya: end-to-end acceptance test
    "M6-e2e"       = @("backend\tests\test_e2e.py")
}

if (-not (Test-Path "$Starter\README.md")) { throw "Starter not found at $Starter (unzip it there first)." }
if (-not (Test-Path ".git")) { throw "Run this from the ROOT of your own clone (the folder that contains .git)." }

foreach ($item in $parts[$Part]) {
    $src = Join-Path $Starter $item
    $dst = Join-Path (Get-Location) $item
    New-Item -ItemType Directory -Force -Path (Split-Path $dst) | Out-Null
    if (Test-Path $src -PathType Container) {
        Copy-Item -Recurse -Force "$src\*" (New-Item -ItemType Directory -Force -Path $dst)
    } else {
        Copy-Item -Force $src $dst
    }
    Write-Host "  copied $item"
}
Get-ChildItem -Recurse -Directory -Filter "__pycache__" | Remove-Item -Recurse -Force -ErrorAction SilentlyContinue
Write-Host "Done. Now: git status  ->  read what changed  ->  run your tests  ->  commit." -ForegroundColor Green
