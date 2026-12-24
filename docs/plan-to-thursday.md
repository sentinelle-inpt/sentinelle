# Plan to Thursday 24 December

The code already works end to end. The next three days are about **owning it** (each person pushes, understands
and can explain their part), **integrating it** on the presentation laptop, and **rehearsing**.
Hanaa (M1) tracks this plan on the GitHub Project board; Yahya (M6) checks integration.

## Monday 21, evening — setup (1 hour, together)

| Who | Task | Done when |
|---|---|---|
| Hanaa | Create the organization + empty repository, invite everyone | 6 members can open the repository |
| Everyone | Noreply email copied into `TEAM.md`; `setup-member.ps1` run with your own account | `git config user.email` shows your address in **your** folder |
| Hanaa | Step 0: push the skeleton, turn on branch protection, create the board | CI ran once (green) on `main` |

## Tuesday 22 — push the parts, in order (`docs/git-multi-account.md`)

| Time | Step | Who | Reviewer |
|---|---|---|---|
| 09:00 | 1 · storage + processing | Hibattullah | Houdaifa |
| 10:00 | 2 · acquisition + demo shops | Morad | Hibattullah |
| 11:00 | 3 · analytics | Houdaifa | Yahya |
| 12:00 | 4 · reporting | Yahya | Hanaa |
| 14:00 | 5 · backend | Hanaa | Yahya |
| 15:00 | 6 · frontend (Boudli) + visualization screens (Yahya, same branch) | Boudli, Yahya | Yahya / Hanaa |
| 16:00 | 7 · end-to-end test | Yahya | Hanaa |

While waiting for your turn: read your guide in `docs/team/`, read every file you own, run your tests.
Evening: everyone writes, in 5 lines, how their part works (this becomes their section of the final report).

## Wednesday 23 — integrate and rehearse

| Time | Task | Who |
|---|---|---|
| Morning | Each person does their remaining "Before Thursday" items (small polish only, no new features) | Everyone |
| 12:00 | **Code freeze**: nothing merges after this except fixes found in rehearsal | Hanaa |
| 13:00 | On the presentation laptop: `docker compose up --build`, seed, one execution; `dev-no-docker.ps1` tested as backup | Hanaa, Yahya |
| 14:00 | Rehearsal 1 with a timer, following `docs/demo-script.md`; list problems on the board | Everyone |
| 16:00 | Fix what rehearsal 1 found (owners only) | Owners |
| 17:00 | Rehearsal 2, timed; backup folder (PDF, CSV, screenshots) on the desktop and a USB key | Everyone, Yahya |

## Thursday 24 — present

30 minutes before: the checklist at the top of `docs/demo-script.md` (stack up, seed, **baseline execution**, tabs open).

## Rules for these three days

- **No new features after Tuesday.** A working demo beats an unfinished feature.
- **Never push to `main`**; every change is a pull request reviewed by its owner and green on CI.
- **Blocked for more than 30 minutes?** Say it in the team chat with the exact error message; the owner of that part answers first.
- **Absent member:** their part is already in the repository and their guide explains it; another member presents it from the guide.
