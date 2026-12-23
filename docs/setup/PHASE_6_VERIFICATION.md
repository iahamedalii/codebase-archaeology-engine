# Verifying Phase 6 (repository acquisition)

You run everything here; the builder ran no automated test (TE-051). Windows PowerShell, from the project folder. Nothing paid is needed. Never put a secret in chat.

## A. Update your folder
1. Replace the folder's contents with `codebase-archaeology-engine_phase6.zip` (keep `.git` and `.env`). No file was removed.
2. `python scripts/snapshot.py verify` prints PASS.
3. `python scripts/dev.py setup` (no new dependency). `python scripts/dev.py doctor`.

## B. Tests
4. `python scripts/dev.py db`, `python scripts/dev.py redis`, `python scripts/dev.py migrate` (ends at `0004`).
5. `python scripts/dev.py check`. Expected: all pass, with the same Windows skips as Phase 5 (3). The builder collected 627 backend tests. Send totals and any failure.
6. `python scripts/verify_phase0.py`: 20 of 20.

## C. GitHub App
7. Follow `GITHUB_APP_SETUP.md` for the development App.

## D. Acquire real repositories (native worker)
8. In `.env`: `CAE_REDIS_URL=redis://127.0.0.1:63790/0`, `CAE_ANALYSIS_SUBMISSION_ENABLED=true`, `CAE_QUOTA_TIERS={"free":{"analyses":50,"window_hours":24,"user_refunds":50}}`, plus the sign-in values you already use.
9. Three terminals: `python scripts/dev.py api`, `python scripts/dev.py worker`, `python scripts/dev.py web`. Open <http://127.0.0.1:5173>, sign in, **Repositories**.

| Try | Expect |
|---|---|
| `https://github.com/pallets/click`, default branch | Acquired; full commit hash; file list; "history copied 100 commits (limited...)" |
| The same repository, tag or branch of your choice | That revision's commit |
| `https://gitlab.com/a/b` | Refused at once: only github.com |
| `https://github.com/<you>/does-not-exist` | Refused, or a failed run "GitHub would not give us this repository"; quota refunded |
| A branch that does not exist | Failed: branch, tag or commit not found |
| Your **private** test repository by address, before connecting | Refused / not accessible |
| The same from **From my GitHub** after connecting | Acquired, shows the files |
| A public repository with a submodule or Git LFS | Counted under left out; nothing fetched |
| A very large one, e.g. `torvalds/linux` | "Larger than the limit" |
| Submit a mid-sized repository and press **Cancel** during "Copying" | Cancelled within a few seconds |
| Uninstall the App on GitHub, then open the picker | "Connect your GitHub account first"; saved results remain |

10. After the runs, `dir $env:TEMP\cae-workspaces` is empty or absent.
11. **Delete** one result from its page.

## E. Worker stop (KI-35, KI-36)
12. With the native worker, start `python scripts/dev.py rehearse --outcome hang --cancel-after 120` in another terminal. When it shows `analysis`, press **Ctrl+C once** in the worker terminal. Expect `stopping the worker`, then `stop requested`, then `job released`, and the prompt back within a few seconds. **Please copy that terminal's output to me, especially if it differs.** If nothing happens, try **Ctrl+Break** and say which worked.

## F. Docker worker at 512 MB (measurement for Phase 7)
13. Stop the native worker. `python scripts/dev.py worker-docker`. Submit `pallets/click` and one repository near 100 to 200 MB.
14. While they run: `docker stats --no-stream` a few times. Send the highest memory you see. A killed container (exit 137) is a result too.
15. `docker compose down`.

## G. Push and deploy
16. Commit, push; CI green (the image now installs git).
17. Approve **Deploy** (applies `0004`, additive). In Supabase: `select version_num from app.alembic_version;` returns `0004`.
18. `python scripts/smoke_test.py`: 16 of 16. On the live site, **Repositories** says submitting is switched off; **What is stored** opens.
19. Optional: production App on Render, then connect on the live site.
20. Proxy-chain procedure (`DEPLOYMENT.md` section 8), needed before submission opens in Phase 7.

## Common problems
| Symptom | Fix |
|---|---|
| Run stays "Waiting for a worker" | Start the worker; same `.env` database and Redis |
| "This server cannot copy repositories" | `git --version` in the worker's terminal |
| "Submitting is switched off" locally | Step 8, then restart the API |
| "Failed several times in a row" | The cooldown (1 hour); set `CAE_FAILURE_COOLDOWN_SECONDS=0` locally |
