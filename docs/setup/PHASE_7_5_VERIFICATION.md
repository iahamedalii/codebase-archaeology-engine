# Phase 7.5 verification (Windows 11, no paid service)

Stop at the first failure and send its output.

## A. Update
1. Copy the ZIP's contents over your repository (keep `.git` and `.env`).
2. `python scripts/snapshot.py verify` prints PASS (before editing anything).
3. `python scripts/dev.py setup` (two new grammars).

## B. Tests
```powershell
python scripts/dev.py db
python scripts/dev.py redis
python scripts/dev.py check
python scripts/verify_phase0.py
```
Expected: no failures; some skips on Windows.

## C. Analyse
1. `python scripts/dev.py migrate` (ends at `0006`).
2. Three terminals: `dev.py worker`, `dev.py api`, `dev.py web`.
3. Submit `curl/curl` or `redis/redis`, `acmesh-official/acme.sh`, and `pallets/click`. Each completes. Many C files read "partly": that is expected.
4. Open a `.c` file, a `.h` file and a `.sh` file: check some declarations, line numbers and import targets against GitHub.
5. Open a `README.md`, a YAML or JSON file and a `Dockerfile` or `Makefile`: the text appears, as plain text. An image has no link.
6. Secrets: analyse a small repository of your own containing a made-up `password: notarealpassword1` in a `.yaml` file, or look for "secrets redacted" in acme.sh. The made-up value must not appear.

## D. Ctrl+C (KI-36)
1. With the worker idle, press Ctrl+C **once**. Expected: it exits within about 10 s.
2. Start it again, submit `numpy/numpy`, and press Ctrl+C once while it says "Parsing…". Expected: the worker exits shortly; the run returns to the queue and finishes when you start the worker again.
Report how long each took.

## E. Docker worker at 512 MB
`python scripts/dev.py worker-docker` (native worker stopped), submit `redis/redis`, watch `docker stats`. Send the highest figure.

## F. Commit, push, deploy
Commit, push, wait for CI, run **Deploy**. It applies migrations `0005` and `0006` to Supabase. Run the live smoke test as before. Production submission stays off.
