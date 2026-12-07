# Phase 2 verification (you run these)

Windows 11 PowerShell commands. Report each result (copy the last lines; redact anything secret). Nothing here costs money or needs a card. Items marked **gate** are required for Phase 2 approval.

## A. Update and check your local copy

1. Update your project folder from the Phase 2 ZIP (keep your own `.git`). Do not delete your `.env` files.
2. Install and run every check:
   ```powershell
   python scripts/dev.py doctor
   python scripts/dev.py setup      # installs Wrangler too: the frontend install is larger and slower than before
   python scripts/dev.py check
   ```
   Expected: `doctor` all passed; `check` ends with `All checks passed.`; backend **146 passed**; frontend **32 passed** (4 test files); `npm audit` 0 vulnerabilities during setup. If the backend count differs, report it.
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

## E. First deployment (follow `docs/setup/DEPLOYMENT.md`) **gate**

Follow sections 3 and 4 of the runbook: Cloudflare account, Render Blueprint, GitHub `production` environment, then run **Actions, Deploy**. Report:
1. Whether the approval prompt appeared and whether the approval worked.
2. The final smoke-test output (`python scripts/smoke_test.py --api-origin ... --web-origin ...`): all lines `[PASS]`.
3. What you saw in the browser: demo-tier notice, **System status** with a Build commit, and the "taking longer than usual" message after the API idled for 15+ minutes.
4. Confirm that **no** payment method was added and **no** Cloudflare Git integration is connected, and that Render **Auto-Deploy is Off**.
5. Confirm there was no second, automatic deployment after you pushed (the Render service shows only the initial deploy and the ones you triggered).

## F. Rollback rehearsal (recommended, gate if you want it proven)

Push a trivial second commit (for example a documentation edit), deploy it with the workflow, then run the workflow again with the **earlier** commit SHA as input. Confirm the Build line on the status page shows the earlier commit afterwards and the smoke test passed.

## G. Not required for the gate, required before Phase 5

The proxy-chain procedure, section 8 of the runbook. `CAE_TRUSTED_PROXY_COUNT` stays `0` until it is done.

## What to report back

The results of A to E (and F if done), anything unexpected, and your explicit approval or the changes you want. Common errors and fixes are in the runbook's troubleshooting table.
