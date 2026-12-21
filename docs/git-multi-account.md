# Git: six GitHub accounts on one laptop

> **Personal kits (recommended).** Each member received a zip `Sentinelle-kit-M#-Name.zip` with their own files per step and the scripts `tools\copy-files.ps1`, `install.ps1` and `test.ps1`. Its `START-HERE.pdf` gives every command from the very first step. The `_starter` + `scripts\copy-part.ps1` route below does the same thing from the full starter zip.

**The rule that makes it work: one folder per person (six folders).** Each member has their own clone, with their own
name, email and GitHub login stored *inside that folder*. Whoever sits at the laptop opens *their* folder.

```
C:\sentinelle-team\
├── _starter\sentinelle\     the unzipped starter (read-only source, never committed from here)
├── M1\sentinelle\           Hanaa's clone   -> commits and pushes as hanaadaoudiamoa
├── M2\sentinelle\           Boudli's clone
├── M3\sentinelle\           Morad's clone   -> moratodotcom-ux
├── M4\sentinelle\           Hibattullah's clone
├── M5\sentinelle\           Houdaifa's clone
└── M6\sentinelle\           Yahya's clone
```

## 1. One-time setup (30 minutes, all together)

1. **Each member:** in GitHub → Settings → Emails, tick *Keep my email address private* and copy the
   `…@users.noreply.github.com` address. Write name, username and that email in `TEAM.md`.
2. **Hanaa (M1):** create a free GitHub organization (e.g. `sentinelle-inpt`) and invite the 5 others as members,
   or create the repository under her account and add the others as collaborators (Settings → Collaborators).
   Create an **empty** repository `sentinelle` (no README, no .gitignore).
3. **Unzip the starter** to `C:\sentinelle-team\_starter\` so that `C:\sentinelle-team\_starter\sentinelle\README.md` exists.
4. **Each member, in PowerShell** (Git for Windows installs Git Credential Manager automatically):

   ```powershell
   cd C:\sentinelle-team\_starter\sentinelle
   .\scripts\setup-member.ps1 -Member M3 -GitHubUser moratodotcom-ux `
       -Email "<Morad's noreply email>" -FullName "Morad Elhaimar" `
       -RepoUrl "https://github.com/sentinelle-inpt/sentinelle.git"
   ```

   The script clones into `C:\sentinelle-team\M3\sentinelle`, sets the identity **locally** (only that folder)
   and puts the username in the remote URL. On the first push, a browser window asks that person to sign in:
   **only they sign in**. Git Credential Manager then remembers one login per username.

   If PowerShell refuses to run scripts: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.

5. **Check before every work session** (5 seconds, avoids the classic mistake):

   ```powershell
   git config user.email      # must be YOUR email
   git remote -v              # must contain YOUR username
   ```

## 2. First pushes: each part from its owner's account

The starter already contains working code. Each person copies **their part** into **their clone**,
reads it, runs its tests, and pushes it. Order matters because later parts import earlier ones.

| # | Who | Branch | Command in your clone | Commit message |
|---|---|---|---|---|
| 0 | Hanaa (M1) | `main` (first commit only) | `copy-part.ps1 -Part M1-skeleton` | `chore: project skeleton, contracts, docs, CI` |
| 1 | Hibattullah (M4) | `feat/m4-processing-storage` | `copy-part.ps1 -Part M4` | `feat(processing): storage, cleaning, model matching, dedup, quality report` |
| 2 | Morad (M3) | `feat/m3-acquisition` | `copy-part.ps1 -Part M3` | `feat(acquisition): 5-agent crawler with SSRF/robots guard and demo shops` |
| 3 | Houdaifa (M5) | `feat/m5-analytics` | `copy-part.ps1 -Part M5` | `feat(analytics): comparison, price monitoring, SWOT, news trends` |
| 4 | Yahya (M6) | `feat/m6-reporting` | `copy-part.ps1 -Part M6-reporting` | `feat(reporting): evidence-backed PDF and CSV reports` |
| 5 | Hanaa (M1) | `feat/m1-backend` | `copy-part.ps1 -Part M1-backend` | `feat(backend): API, auth, versioned config, Celery pipeline, seed` |
| 6 | Boudli (M2) then Yahya (M6) | `feat/m2-frontend` (shared) | Boudli: `-Part M2-frontend`, push. Yahya: `git fetch; git switch feat/m2-frontend`, `-Part M6-frontend`, push. Then Boudli opens the PR. | Boudli: `feat(frontend): shell, wizard, executions, data explorer` · Yahya: `feat(frontend): analysis, SWOT, trends and reports screens` |
| 7 | Yahya (M6) | `feat/m6-e2e` | `copy-part.ps1 -Part M6-e2e` | `test(e2e): acceptance scenario end to end` |

Full sequence for one member (example Morad, step 2):

```powershell
cd C:\sentinelle-team\M3\sentinelle
git switch main
git pull
git switch -c feat/m3-acquisition
..\..\_starter\sentinelle\scripts\copy-part.ps1 -Part M3
git status                                   # only your files must appear
.\scripts\run-tests.ps1 -Fast                # or your part's pytest line
git add .
git commit -m "feat(acquisition): 5-agent crawler with SSRF/robots guard and demo shops"
git push -u origin feat/m3-acquisition
```

Then on github.com: **Compare & pull request** → reviewer from `TEAM.md` → wait for CI ✓ → **Squash and merge**.
The next person starts only after the previous merge (`git switch main; git pull` first).

Step 0 is the only direct push to `main`. Right after it, Hanaa turns on protection:
Settings → Branches → Add rule for `main`: *Require a pull request* (1 approval), *Require status checks* (`python`, `frontend`), *Require review from Code Owners*.

## 3. Daily routine after that

```powershell
cd C:\sentinelle-team\<M1..M6>\sentinelle
git switch main; git pull                       # always start from the latest main
git switch -c feat/<m#>-<short-topic>          # e.g. feat/m4-arabic-language
# ... work, run tests ...
git add -p                                      # review each change before staging it
git commit -m "feat(processing): detect Arabic and keep RTL text intact"
git push -u origin HEAD
```

- Small pull requests (under ~300 lines) get reviewed fast. One topic per branch.
- Commit messages: `type(scope): what` — types `feat`, `fix`, `test`, `docs`, `refactor`, `chore`.
- Never commit `.env`, `*.db`, `storage/`, `node_modules/`. The `.gitignore` already blocks them; check `git status`.

## 4. When something goes wrong

| Problem | Fix |
|---|---|
| Committed with the wrong identity, **not pushed yet** | `git config user.email <right>` then `git commit --amend --reset-author --no-edit` |
| Pushed with the wrong identity | Leave it (rewriting shared history is worse). Note it in the PR description. Fix your config for next time. |
| `403` / "Permission denied to user-X" on push | The remote has the wrong username: `git remote set-url origin https://<you>@github.com/sentinelle-inpt/sentinelle.git`. Or Windows → Credential Manager → Windows Credentials → remove the wrong `git:https://…@github.com` entry. |
| Merge conflict after `git pull` | Open the file in VS Code, choose the right lines (*Accept Current / Incoming / Both*), run the tests, `git add`, `git rebase --continue`. If the conflict is in someone else's folder, stop and ask its owner. |
| CI red on your PR | Open the failed step's log on GitHub, reproduce with `.\scripts\run-tests.ps1`, fix on the same branch, push again. Never merge red. |
| A secret (API key) was pushed | Revoke the key at the provider **immediately** (it is compromised), create a new one, put it only in `.env`. Removing the commit is not enough. |
| Two people need the same file | The owner (CODEOWNERS) makes the change, or the other opens a PR and the owner reviews it. Agree in the team chat first. |
