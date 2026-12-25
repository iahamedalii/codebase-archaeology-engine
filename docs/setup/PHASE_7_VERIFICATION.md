# Phase 7 verification (Windows 11, no paid service)

Send back the results of B to G. Stop at the first failure and send its output.

## A. Update your folder
1. Copy the ZIP's contents over your repository (keep your `.git` and `.env`). You may delete `.github\modernize`; your editor can recreate it and it is now ignored.
2. In `.env`, change `CAE_REDIS_URL` to `redis://127.0.0.1:16379/0` or delete the line. Delete any temporary Compose override you made for the port.
3. `python scripts/snapshot.py verify` should print PASS (run it before editing anything).
4. `python scripts/dev.py setup` (new parser packages).

## B. Tests
```powershell
python scripts/dev.py db
python scripts/dev.py redis
python scripts/dev.py check
python scripts/verify_phase0.py
```
Expected: no failures. Some tests skip on Windows.

## C. The parser's memory limit on Windows (KI-46)
```powershell
cd backend
..\.venv\Scripts\python -m pytest tests/test_parser_process.py -v
cd ..
```
Expected: all pass, including `test_a_hostile_file_fails_alone_and_the_next_one_still_parses`. While it runs, memory must not climb by gigabytes. If it fails, stop and send the output.

## D. Migrate and analyse real repositories
1. `python scripts/dev.py migrate` (ends at `0005`).
2. In `.env`: `CAE_ANALYSIS_SUBMISSION_ENABLED=true` and `CAE_QUOTA_TIERS={"free":{"analyses":50,"window_hours":24,"user_refunds":50}}`.
3. Three terminals: `dev.py worker`, `dev.py api`, `dev.py web`.
4. Submit `https://github.com/pallets/click`. Expected: **Completed**, about 90 files parsed, about 2,100 declarations.
5. Submit `spring-projects/spring-petclinic`, `numpy/numpy` and `fmtlib/fmt`. numpy and fmt show many files parsed "partly": that is the C++ limit.
6. Open a file from each language. Check a few declarations and line numbers against the file on GitHub at the run's commit. Open an excerpt. Check where some imports point.
7. No line should say the worker "could not limit the parser's memory".
8. Private repository through your GitHub App: submit, open a file.

## E. Cancel, delete, stop
1. Submit `numpy/numpy` again (or another large one) and press **Cancel** while it says "Parsing…". Expected: Cancelled, no results, `%TEMP%\cae-workspaces` empty.
2. Delete a completed run. With the worker running, it disappears.
3. Press Ctrl+C once in the worker terminal and wait 30 s. Note whether one press is enough (KI-36).

## F. Docker worker at 512 MB
`python scripts/dev.py worker-docker` (with the native worker stopped), submit `numpy/numpy`, watch `docker stats`. Send the highest figure. Expected: completes, well under 512 MB, not OOM-killed. Use the same memory cap as in your Phase 6 run.

## G. Push and deploy
Commit, push, wait for CI, run **Deploy**. The workflow applies migration `0005` (new tables only; the previous release keeps working). Then run the live smoke test as before (16 checks) and confirm the API's health shows the new commit. Production submission stays off: that is correct.

## Common problems
| Symptom | Check |
|---|---|
| `Redis is not answering on port ...` | The port in `CAE_REDIS_URL`; run `dev.py redis` again |
| Run fails with `PARSER_NOT_AVAILABLE` | `dev.py setup` ran; send the worker output |
| A run shows "Listed, not parsed" | It was made before Phase 7; submit again |
