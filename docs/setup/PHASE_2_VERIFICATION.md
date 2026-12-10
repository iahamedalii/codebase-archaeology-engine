# Phase 2 verification (you run these)

Windows 11 PowerShell commands. Report each result (copy the last lines; redact anything secret). Nothing here costs money or needs a card. Items marked **gate** are required for Phase 2 approval.

## A. Update and check your local copy

1. Bring your project folder up to date with the files you were given (keep your own `.git`). Do not delete your `.env` files. (Status 2026-12-07: A to D were completed by you before the deployment; after the User-Agent correction below, repeat steps 2 and 3 once.)
2. Install and run every check:
   ```powershell
   python scripts/dev.py doctor
   python scripts/dev.py setup      # installs Wrangler too: the frontend install is larger and slower than before
   python scripts/dev.py check
   ```
   Expected: `doctor` all passed; `check` ends with `All checks passed.`; backend **173 passed and 1 skipped** on Windows (174 where gunicorn is installed; the skipped test starts a real gunicorn and is skipped where gunicorn is not installed, by design); frontend **32 passed** (4 test files); `npm audit` 0 vulnerabilities during setup. If the counts differ, report them.
3. Documentation baseline: `python scripts/verify_phase0.py` expects 20 passed and 0 failed (one warning about uncommitted changes is normal before you commit).

## B. Container the way Render runs it (needs Docker Desktop running) **gate**

```powershell
docker build -f backend/Dockerfile -t cae-api:local .
docker run -d --name cae-api-local -p 127.0.0.1:10000:10000 -e PORT=10000 -e RENDER_GIT_COMMIT=0123456789abcdef0123456789abcdef01234567 -e CAE_CORS_ALLOWED_ORIGINS=https://codeatlas.example.workers.dev cae-api:local
curl.exe -s http://127.0.0.1:10000/api/v1/health
curl.exe -s -o NUL -w "allowed preflight: %{http_code}`n" -X OPTIONS -H "Origin: https://codeatlas.example.workers.dev" -H "Access-Control-Request-Method: GET" http://127.0.0.1:10000/api/v1/health
curl.exe -s -o NUL -w "other preflight: %{http_code}`n" -X OPTIONS -H "Origin: https://evil.example" -H "Access-Control-Request-Method: GET" http://127.0.0.1:10000/api/v1/health
docker logs cae-api-local
docker logs cae-api-local 2>&1 | Select-String -Pattern "\[ERROR\]|Traceback|Control server"
docker exec cae-api-local id
docker rm -f cae-api-local
```
Expected: the health JSON contains `"commit":"0123456789abcdef0123456789abcdef01234567"`; `allowed preflight: 204`; `other preflight: 403`; the `Select-String` line prints **nothing** (no `[ERROR]`, no traceback, no `Control server error`); `docker exec ... id` shows `uid=999(cae)`, not root. (A `Control server error ... /home/cae` line was found in your first run and fixed on 2026-12-06, D-038.)
Fail-fast check (should exit non-zero within seconds and print `invalid CORS origin`):
```powershell
docker run --rm -e CAE_CORS_ALLOWED_ORIGINS="*" cae-api:local
```
(Plain `python scripts/dev.py api` still works as before; this section is only for the container.)

## C. Frontend deployment configuration

```powershell
cd frontend
$env:VITE_API_BASE_URL = "https://api.example.test/api/v1"; $env:VITE_HOSTING_TIER = "demo"
npm run build
$env:WRANGLER_SEND_METRICS = "false"; npm run deploy:check
Remove-Item Env:VITE_API_BASE_URL, Env:VITE_HOSTING_TIER
cd ..
```
Expected: the build succeeds and `dist/_headers` exists; `deploy:check` prints `Read ... files from the assets directory`, `No bindings found` and `--dry-run: exiting now.` (no login needed). Optional, to see the Cloudflare runtime locally: `npm run preview:edge` in `frontend`, then open `http://127.0.0.1:8787/status` (a direct link must load the app); stop with `Ctrl+C`. A warning that it cannot fetch `Request.cf` is harmless.

## D. Commit, push and CI **gate**

Commit and push as usual (suggested messages are in the Phase 2 report). Then report the result of the **CI** workflow on GitHub. It now has these jobs: Backend (3 combinations), Frontend (2), **API container**, **Deployment configuration**, Repository scripts. If a job fails, copy the failing step's last lines (nothing secret should appear).

## E. Deployment and the integrated smoke test **gate**

**Done (your reports, 2026-12-07):** Cloudflare account and token, Render Blueprint and service, the GitHub `production` environment and its secrets and variables; the manual **Deploy** workflow ran, stopped at the `production` approval, was approved, deployed the API (commit `615e080e045a5a8007487fd60cc72d15fadadba7`) and the frontend (Worker `codeatlas`), and the 9 API and CORS checks passed. The four frontend checks failed because Cloudflare rejected the script's default `Python-urllib` identity (HTTP 403, `error code: 1010`; KI-16). The site itself works.

**Pending, in this order:**
1. **Apply the correction** (`scripts/smoke_test.py` and `backend/tests/test_deploy_scripts.py`, plus the documentation files), repeat section A steps 2 and 3, then commit and push as usual.
2. **Check the new identity against the real site** (it must answer HTTP 200 with the application's HTML; a 403 `error code: 1010` means this exact string is also rejected, see the runbook's troubleshooting row):
   ```powershell
   curl.exe -i -A "cae-smoke-test/1.0 (+https://github.com/iahamedalii/codebase-archaeology-engine)" https://codeatlas.ahamedali.workers.dev/
   ```
3. **Run the corrected integrated smoke test** against the live site:
   ```powershell
   python scripts/smoke_test.py --api-origin https://cae-api-ec8f.onrender.com --web-origin https://codeatlas.ahamedali.workers.dev
   ```
   Expected: a `User-Agent: cae-smoke-test/1.0 ...` line near the top, **13 `[PASS]` lines (3 API, 6 CORS, 4 frontend) and `13 passed, 0 failed`**, exit code 0. Paste the whole output (nothing in it is secret). Add `--expect-commit <40-character sha>` to also require the commit you expect the API to run.
4. Optionally run **Actions, Deploy** again on the new commit: it deploys that commit and ends with the same smoke test, which then proves the whole pipeline end to end. This redeploys the API (free plan, a few minutes).
5. **In the browser:** the demo-tier notice shows under the header; **System status** shows a Build line with the first 7 characters of the commit; after the API has been idle for 15+ minutes the page shows the "taking longer than usual" message and then the result.
6. **Confirm:** no payment method was added anywhere; no Cloudflare Git integration is connected; Render **Auto-Deploy is Off**; no second, automatic deployment followed any push (the Render service lists only the initial deploy and the ones you triggered).

Phase 2 is not ready for your approval until step 3 shows all 13 checks passing.

## F. Rollback rehearsal (recommended, gate if you want it proven)

Push a trivial second commit (for example a documentation edit), deploy it with the workflow, then run the workflow again with the **earlier** commit SHA as input. Confirm the Build line on the status page shows the earlier commit afterwards and the smoke test passed.

## G. Not required for the gate, required before Phase 5

The proxy-chain procedure, section 8 of the runbook. `CAE_TRUSTED_PROXY_COUNT` stays `0` until it is done.

## What to report back

The results of A to E (E step 3 is the key one; F if done), anything unexpected, and your explicit approval or the changes you want. Common errors and fixes are in the runbook's troubleshooting table.
