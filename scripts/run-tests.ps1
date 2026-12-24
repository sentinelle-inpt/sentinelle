<#
.SYNOPSIS  Runs every test suite, like the CI does. Use before opening a pull request.
.EXAMPLE   .\scripts\run-tests.ps1           # all
           .\scripts\run-tests.ps1 -Fast     # skips tests that need a headless browser
#>
param([switch] $Fast)
$ErrorActionPreference = "Stop"
$repo = Split-Path $PSScriptRoot -Parent
$py = "$repo\.venv\Scripts\python.exe"
$marker = if ($Fast) { @("-m", "not browser") } else { @() }
$env:PYTHONUTF8 = "1"

& $py -m pytest -q "$repo\contracts\tests"
& $py -m pytest -q "$repo\data-engine\tests" @marker
Push-Location "$repo\backend"; & $py -m pytest -q tests @marker; Pop-Location
Push-Location "$repo\frontend"; npm run build; Pop-Location
Write-Host "All suites finished. Read the output above for failures." -ForegroundColor Green
