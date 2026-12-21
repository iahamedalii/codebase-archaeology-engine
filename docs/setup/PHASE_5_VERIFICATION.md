# Verifying Phase 5 (background jobs and worker lifecycle)

You run everything here; the builder ran none of the automated tests (see `tracking/TEST_EVIDENCE.md`, TE-047). Phase 5 changes nothing you can see on the live site. It adds the machinery that will run analyses: a queue, a worker, retries, cancellation and recovery. **No new account, credential, paid service or hosted resource is needed** (D-050): the worker and Redis run on your machine.

Commands are for Windows PowerShell from the project folder. Do not put any secret in chat.

## A. Update your folder
1. Replace your project folder's contents with `codebase-archaeology-engine_phase5_r2.zip` (keep your `.git` folder and your `.env`). Check: `python scripts/snapshot.py verify` prints PASS.
2. Install the two new Python packages: `python scripts/dev.py setup`.
3. `python scripts/dev.py doctor` should still pass.

## B. Local services and tests
4. `python scripts/dev.py db` then `python scripts/dev.py redis`. Both print "healthy" (Docker Desktop must be running). Redis is on port 63790.
5. `python scripts/dev.py migrate`. It ends at revision `0003`.
6. `python scripts/dev.py check`. It runs ruff, mypy, the backend tests with PostgreSQL **and Redis**, the frontend checks and the frontend tests. A line says the queue tests use the local Redis (database 15). **If you see "queue tests will be SKIPPED", Redis is not running: run step 4.** Expected: everything passes. Expected skips: the POSIX-signal test (`test_a_worker_asked_to_stop...`, Windows only) and the gunicorn test (as in Phase 4). Please send me the totals and any failure.
7. `python scripts/verify_phase0.py` should still report 20 of 20.

## C. Watch the lifecycle yourself (development only)
Add these lines to your `.env` (never commit it): `CAE_REDIS_URL=redis://127.0.0.1:63790/0` and, so you can rehearse more than twice a day, `CAE_QUOTA_TIERS={"free":{"analyses":50,"window_hours":24,"user_refunds":50}}`.

Use two terminals.

**Terminal 1:** `python scripts/dev.py worker`. On Windows it prints `mode=in-process` (RQ cannot fork there; see KI-30). It stays running. Ctrl+C stops it cleanly.

**Terminal 2:** run each of these and compare with the expectation:

| Command | You should see |
|---|---|
| `python scripts/dev.py rehearse` | `state=queued`, then `running` with the stage moving `acquiring` to `cleanup`, then `completed`. `run status: core_completed`, commit all zeros (a rehearsal marker). Quota shows one unit used. |
| `python scripts/dev.py rehearse --outcome fail_transient --stage-seconds 0.3` | Attempts `1/3`, `2/3`, `3/3` with a `retry_at` time that grows, then `failed`, failure `REHEARSAL_TRANSIENT`. The ledger shows a refund `platform_failure`. |
| `python scripts/dev.py rehearse --outcome fail_permanent` | One attempt, `failed`. Failed after parsing began, so it stays charged (no refund). |
| `python scripts/dev.py rehearse --stage-seconds 2 --cancel-after 3` | `cancel requested`, then `cancelled` within a second or two. Cancelled before parsing, so refunded (`cancelled_before_parsing`). |
| `python scripts/dev.py rehearse --outcome hang --cancel-after 15` | The job sits in `analysis` until the cancel. Cancelled after parsing began: no refund. |

**Crash and recovery:** start `python scripts/dev.py rehearse --outcome hang --cancel-after 90` in terminal 2. While it shows `analysis`, close terminal 1's window (or end its `python` process in Task Manager) so the worker dies without warning. Wait about 60 seconds, start the worker again: it logs `recovered a lost attempt`, the job goes back to `queued` and a new attempt starts (`attempt=2/3`). The cancel then ends it.

**Stopping politely:** with a `hang` job running, press Ctrl+C in terminal 1. The log says `job released`; the job returns to `queued` and does not use up an attempt. Start the worker again and it takes the job over.

## D. The same worker in Docker (Linux processes)
8. Stop the native worker. `python scripts/dev.py worker-docker` builds the image and runs the worker in a Linux container (`mode=fork`). Repeat the first and fourth rehearsals. (The container connects as the database owner; the production-style `cae_worker` role is not used locally.)
9. `docker compose down` when finished.

## E. Push, CI and deployment
10. Commit and push as usual. CI runs two backend jobs; **Backend with PostgreSQL and Redis** must be green (it fails rather than skips if Redis is missing). The container job also runs `python -m app.workers --help` in the built image.
11. Approve the manual **Deploy** workflow. Its migration step applies `0003` to Supabase before the API deploys. `0003` is additive, so the previous API release would still work.
12. In the Supabase SQL editor (read-only): `select version_num from app.alembic_version;` returns `0003`; and `select column_name from information_schema.columns where table_schema='app' and table_name='jobs' and column_name='not_before';` returns one row.
13. `python scripts/smoke_test.py` against the live site: still 16 of 16. Opening `/status` should still show Ready. The production API has no Redis, so the new queue and worker checks do not appear there.
14. Check that submission is off in production: sign in on the live site, then (optional, with a token from the browser) `POST /api/v1/analyses` answers 503 `SUBMISSION_UNAVAILABLE`. You do not need to do this by hand; a test covers it.

## What not to do
- Do not create the `cae_worker` role, a hosted Redis, or a Render worker now. They belong to the Phase 6 gate (D-050). If you create the role later, use `backend/sql/worker_role.sql` and a random password kept in your password manager.
- Do not set `CAE_ANALYSIS_SUBMISSION_ENABLED` on Render.
- Do not point `CAE_TEST_REDIS_URL` at a Redis you care about: the queue tests empty the database they are given.

## Common problems
| Symptom | Fix |
|---|---|
| `Redis is not running` from `dev.py worker` | `python scripts/dev.py redis` |
| `a worker needs CAE_DATABASE_URL and CAE_REDIS_URL` | Add both to `.env` (section C) |
| Rehearsal says quota exceeded | Add `CAE_QUOTA_TIERS` as shown, or wait for the window |
| Rehearsal stays `queued` | The worker is not running, or points at another database or Redis |
| Queue tests skipped | Start Redis; CI sets `CAE_REQUIRE_REDIS_TESTS=1` so they cannot skip there |
| On Windows the worker does not stop at once | A running job stops at its next checkpoint (up to a second or two) |
