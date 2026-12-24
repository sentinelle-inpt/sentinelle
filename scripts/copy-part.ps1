<#
.SYNOPSIS
  Copies ONE part's files from the unzipped starter into the current member's clone,
  so each person commits and pushes their own part from their own GitHub account.

.EXAMPLE
  cd C:\sentinelle-team\P3\sentinelle
  ..\..\_starter\sentinelle\scripts\copy-part.ps1 -Part P3
#>
param(
    [Parameter(Mandatory)] [ValidateSet("P1-skeleton", "P3", "P4", "P5-engine", "P1-backend", "P2-frontend", "P5-frontend", "P5-e2e")] [string] $Part,
    [string] $Starter = "C:\sentinelle-team\_starter\sentinelle"
)
$ErrorActionPreference = "Stop"

$parts = @{
    "P1-skeleton" = @("README.md", "TEAM.md", ".gitignore", ".gitattributes", ".env.example", ".github", "docs", "scripts",
                      "contracts", "docker-compose.yml", "infrastructure\docker")
    "P3"          = @("data-engine\pyproject.toml", "data-engine\data_engine\__init__.py", "data-engine\data_engine\common",
                      "data-engine\data_engine\acquisition", "data-engine\mcp_server.py", "data-engine\tests\conftest.py",
                      "data-engine\tests\test_acquisition.py", "infrastructure\demo-sites")
    "P4"          = @("data-engine\data_engine\processing", "data-engine\tests\test_processing.py")
    "P5-engine"   = @("data-engine\data_engine\analytics", "data-engine\data_engine\reporting",
                      "data-engine\tests\test_analytics_reporting.py")
    "P1-backend"  = @("backend\pyproject.toml", "backend\app", "backend\tests\conftest.py", "backend\tests\test_api.py")
    "P2-frontend" = @("frontend\package.json", "frontend\package-lock.json", "frontend\index.html", "frontend\vite.config.ts",
                      "frontend\tsconfig.json", "frontend\openapi.json", "frontend\src\main.tsx", "frontend\src\index.css",
                      "frontend\src\api", "frontend\src\app", "frontend\src\components", "frontend\src\features\auth",
                      "frontend\src\features\projects", "frontend\src\features\wizard", "frontend\src\features\executions",
                      "frontend\src\features\data-explorer")
    "P5-frontend" = @("frontend\src\features\analysis", "frontend\src\features\reports")
    "P5-e2e"      = @("backend\tests\test_e2e.py")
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
