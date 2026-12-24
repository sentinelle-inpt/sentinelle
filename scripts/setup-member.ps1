<#
.SYNOPSIS
  Gives one team member their OWN copy of the repository on the shared laptop,
  so their commits and pushes go to THEIR GitHub account.

.EXAMPLE
  .\scripts\setup-member.ps1 -Member P3 -GitHubUser morad-elhaimar `
      -Email "12345678+morad-elhaimar@users.noreply.github.com" -FullName "Morad Elhaimar" `
      -RepoUrl "https://github.com/OUR-ORG/sentinelle.git"

  Result: C:\sentinelle-team\P3\sentinelle   (open THIS folder in VS Code when P3 works)
#>
param(
    [Parameter(Mandatory)] [ValidateSet("P1", "P2", "P3", "P4", "P5")] [string] $Member,
    [Parameter(Mandatory)] [string] $GitHubUser,
    [Parameter(Mandatory)] [string] $Email,
    [Parameter(Mandatory)] [string] $FullName,
    [Parameter(Mandatory)] [string] $RepoUrl,
    [string] $Root = "C:\sentinelle-team"
)
$ErrorActionPreference = "Stop"

# Put the username inside the URL: Git Credential Manager then keeps ONE login per username,
# so five people can push from the same Windows account without overwriting each other's login.
$uri = [Uri]$RepoUrl
$userUrl = "https://$GitHubUser@$($uri.Host)$($uri.AbsolutePath)"
$target = Join-Path $Root "$Member\sentinelle"

if (Test-Path $target) {
    Write-Host "Folder already exists: $target" -ForegroundColor Yellow
} else {
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    git clone $userUrl $target
}

Push-Location $target
git remote set-url origin $userUrl
git config user.name  $FullName          # --local by default: only this copy
git config user.email $Email
git config pull.rebase true
git config core.autocrlf false           # .gitattributes handles line endings
Pop-Location

Write-Host ""
Write-Host "Done. $Member works in: $target" -ForegroundColor Green
Write-Host "  identity : $FullName <$Email>"
Write-Host "  remote   : $userUrl"
Write-Host "First push will open a browser window: sign in as $GitHubUser (and nobody else)."
Write-Host "Check any time with:  git config user.email ; git remote -v"
