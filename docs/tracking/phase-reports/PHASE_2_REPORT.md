# Phase 2 report - Early deployment and CI/CD groundwork

Date: 2026-12-05 (updated 2026-12-07; post-delivery corrections in sections 10 and 11; first deployment and the User-Agent finding in section 12). Builder: Claude. Decisions: D-029 to D-040. ADRs: 0010, 0011, 0012. Amendment: AM-10.

## 1. Phase and status

**Phase 2 - APPROVED (2026-12-10, D-041). Phase 3 authorized.**

- Implemented and locally verified: the work described below, 206 automated tests in the builder's sandbox (174 backend, 32 frontend) after the latest correction.
- **Initial deployment (your reports, 2026-12-07):** the manual Deploy workflow ran on `main`, stopped at the `production` approval, was approved, and then deployed the Render API (commit `615e080e045a5a8007487fd60cc72d15fadadba7`, health and readiness live) and the Cloudflare Worker `codeatlas` (3 assets uploaded, version `f6921c85-2522-4304-bc98-d672861cb9bc`). The site loaded in a browser and its System status showed `CAE API - Alive`.
- **Initial verification result (2026-12-07):** the integrated smoke test passed **9 of 13** checks (all API and CORS checks) and **failed the 4 frontend checks**; the workflow ended with exit code 1. The cause was the smoke test's own client identity: Cloudflare rejected the default `Python-urllib` User-Agent with HTTP 403 `error code: 1010` (KI-16), although the site was serving correctly to `curl`, a browser-like client and a browser (TE-036, TE-037).
- **Final verification and approval (2026-12-10, commit `80f59b6`, D-041):** `scripts/smoke_test.py` was updated to send an explicit, identifying User-Agent (D-039, 28 regression tests) and committed. Windows checks passed (173 backend passed, 1 skipped; 32 frontend passed; `verify_phase0.py` 20/20); the live integrated smoke test passed **13 passed, 0 failed** (closing KI-16); GitHub Actions CI and the manual Deploy workflow both finished green; browser verification confirmed the demo-tier notice, Build line, and `CAE API - Alive`; Render Auto-Deploy is Off, Cloudflare Git integration is disconnected, and no payment method was added.
- **Deferred (non-gate):** rollback rehearsal (optional) and the proxy-chain procedure (required before Phase 5, KI-09).

### Scope delivered (Document 06 section 5, with your approved decisions)
| Required | Delivered | State |
|---|---|---|
| Deploy a minimal frontend and API | Cloudflare Workers Static Assets config; Render Blueprint and container behaviour; one deploy workflow | **Deployed 2026-12-07** (Render API live and verified; Cloudflare Worker `codeatlas` published and loading in a browser); the integrated smoke test is not yet passing (4 frontend checks, KI-16) |
| Environment separation and secrets | Single deployed environment plus local; secrets only on the GitHub `production` Environment; build-time vs runtime values documented | IMPLEMENTED; guard-tested |
| CI for lint, types, tests, build | Existing CI extended: reusable by the deploy workflow, container started the way Render starts it, deployment-configuration job | Implemented; CI reported green on the push after the nine-file correction (TE-033) |
| Manual deployment trigger with safe environment separation | `deploy.yml`: manual, `main` only, CI first, approval gate, API then frontend, smoke test | **Executed 2026-12-07:** manual dispatch, `production` approval requested and granted, both providers deployed; the final smoke step failed (TE-034, TE-036, KI-16) |
| Health checks, logs, rollback basics | `/health` reports the deployed commit; smoke test proves it; log fields; rollback by redeploying an earlier commit; runbook | IMPLEMENTED; rollback **not rehearsed** |
| Worker, database, graph kept minimal | Untouched ("not deployed yet") | As specified |
| Hosting reassessment (your request) | Researched and approved before any implementation | Done (ADR-0010) |

Traceability: NFR-13 (deployment), NFR-10 (portability), NFR-09 (observability), NFR-12 (testing), NFR-05 (security) rows updated in `docs/tracking/REQUIREMENTS_TRACEABILITY.md`; roadmap rows in `ROADMAP_TRACKER.md`.

### Gate status (Document 06): "minimal deployed frontend and API reachable, configuration safe, deployment documented, CI runs on repository changes"
| Gate element | Status |
|---|---|
| Deployed and reachable | **Yes, reported by you:** the Render API answers health, readiness and CORS checks live; the Cloudflare Worker serves the application, which loads in a browser and reaches the API (`CAE API - Alive`). |
| Configuration safe | Guard-tested; the `production` approval gate worked in a real run; Render Auto-Deploy and the Cloudflare Git integration are off (your confirmation of these two settings in section E step 6 is still requested). |
| Documented | Done: runbook, verification guide, three ADRs; reconciled with the deployment evidence on 2026-12-07. |
| CI runs on repository changes | Yes: CI reported green on the push after the nine-file correction (TE-033). The new User-Agent correction has not been pushed, so its CI run is pending. |
| **Integrated verification (13 checks)** | **Not met yet:** 9 of 13 passed; the 4 frontend failures are KI-16. The corrected script must pass all 13 live. |

## 2. Implementation

### Architecture and data flow
Browser loads the static frontend from Cloudflare, then calls the Render-hosted API **directly** (CORS allowlist). GitHub Actions is the only thing that deploys: it resolves a commit on `main`, runs CI on it, waits for your approval, calls Render's deploy hook with `ref=<commit>`, waits until `/api/v1/health` reports that commit, builds the frontend for that API and deploys it with Wrangler, then smoke-tests both. See the diagram in `docs/setup/DEPLOYMENT.md`.

### Files
Created (21 at the time of the final comparison, plus this report and the handoff files): `.github/workflows/deploy.yml`, `render.yaml`, `backend/app/api/cors.py`, `backend/gunicorn.conf.py`, `frontend/wrangler.jsonc`, `frontend/public/_headers`, `frontend/src/features/system/HostingNotice.tsx`, `useAfterDelay.ts`, `scripts/smoke_test.py`, `scripts/probe_proxy_chain.py`, `scripts/analyze_proxy_logs.py`, five backend test files (`test_cors`, `test_proxy_and_diagnostics`, `test_gunicorn_conf`, `test_deployment_config`, `test_deploy_scripts`), ADR-0010 to ADR-0012, `docs/setup/DEPLOYMENT.md`, `docs/setup/PHASE_2_VERIFICATION.md`, this report.
Modified: `.env.example`, `frontend/.env.example`, `.gitignore`, `README.md`, `ci.yml`, `backend/Dockerfile`, `app/__init__.py`, `app/api/middleware.py`, `app/api/v1/health.py`, `app/config/settings.py`, `openapi/openapi.json`, `requirements-dev.in/.txt` (PyYAML), three existing backend tests, the frontend status page, shell, home page, API types/operations/tests, `vite-env.d.ts`, `package.json` and lockfile (Wrangler 4.171.0), ESLint and Prettier ignore files, `scripts/snapshot.py` and `scripts/verify_phase0.py` (D-037, minimal), and the tracking documents (decision log, amendments, issues, evidence, tracker, traceability, provider checklist, module map, Document 09).
Removed: none.

### APIs, schemas, configuration
- `GET /api/v1/health` now returns `commit` (string or null). Frontend types, parser and OpenAPI updated together; a test ties the schema to the real body.
- New settings (all `CAE_*`): `CORS_ALLOWED_ORIGINS` (default empty = off), `TRUSTED_PROXY_COUNT` (default **0**, range 0 to 5), `LOG_FORWARDED_HEADERS` (default off), `BUILD_COMMIT`. Invalid origins fail at startup (verified with real gunicorn).
- New error code `CORS_ORIGIN_NOT_ALLOWED` (preflight from a disallowed origin).
- Frontend build-time values: `VITE_API_BASE_URL` (absolute when deployed), `VITE_HOSTING_TIER=demo`.
- No database, queue or graph change; no migration.

## 3. Concepts learned

| Concept | What it means here |
|---|---|
| Build time vs runtime configuration | Vite bakes `VITE_*` into the JavaScript when it builds, so the API URL is fixed per build; the API reads `CAE_*` when it starts. The smoke test checks the built bundle really contains the API URL. |
| Same-origin policy, CORS and preflight | Browsers block page JavaScript from reading cross-origin responses unless the server opts in. A preflight (`OPTIONS`) asks first. The allowlist is exact; `Vary: Origin` keeps caches honest. |
| **CORS is not security** | It only changes what a browser shows; `curl` ignores it. Authentication, authorization and rate limits are separate controls (ADR-0011 table). A test proves a disallowed origin's request is still served. |
| Forwarded headers and trust | A proxy appends the address it saw to `X-Forwarded-For`; anything on the left may be forged by the client. Trusting N proxies means reading the Nth entry from the right. Trusting too many lets a client choose its own IP. That is why the default is 0 and why a procedure with evidence thresholds exists. |
| CI vs CD, and approvals | CI proves a commit is good; CD changes production. They are separate on purpose: CI runs first on the exact commit, then a human approves, then secrets are released. |
| Pinning what is deployed | Deploying "the latest" is ambiguous. The hook is called with `ref=<sha>` and the API must report that exact `commit` before the frontend is deployed. |
| Liveness, readiness, identity | `/health` (alive, and which build), `/ready` (dependencies). |
| Fail fast | A malformed CORS list or an `http://` origin in production stops the server at startup instead of silently opening or closing access. |
| Free-tier reality | Cold starts, restarts, ephemeral disks and hour limits are properties of the plan; the UI and docs say so. |
| Production-quality engineering vs production-grade hosting | The code, tests, config and runbook are built to production standards; the free plan is not production hosting. |

**Trade-offs worth remembering:** direct CORS vs a proxy (simpler browser story vs one more trust link; ADR-0011); Workers Static Assets vs Pages (newer vs tried; ADR-0010); one approval for the whole deploy vs one per provider (ADR-0012); a hand-written CORS module vs a library (narrower policy and no dependency vs more code to own).

**Guided exercise (10 minutes):** run the API locally with `CAE_CORS_ALLOWED_ORIGINS=http://localhost:5173`, then with `curl.exe -i -X OPTIONS -H "Origin: http://localhost:5173" -H "Access-Control-Request-Method: GET" http://127.0.0.1:5000/api/v1/health` and again with another origin. Then set `CAE_TRUSTED_PROXY_COUNT=1` and send a forged `X-Forwarded-For`; observe (with `CAE_LOG_FORWARDED_HEADERS=true`) what the app believes the client address is, and why that is unsafe when no real proxy exists.

## 4. Verification evidence

See `docs/tracking/TEST_EVIDENCE.md` TE-021 to TE-039. TE-031 to TE-037 are **your reports** (the builder did not observe them); the others are builder runs. The historical failures are recorded as failures.

| Check | Who | Result |
|---|---|---|
| `python scripts/dev.py check` on Windows (before the nine-file commit) | you | Exit 0; ruff, format, mypy (29 files), TypeScript, ESLint, Prettier, build clean; **145 backend passed, 1 skipped** (the gunicorn runtime test, skipped where gunicorn is not installed); **32 frontend passed** (TE-031) |
| `python scripts/verify_phase0.py` on Windows | you | 20 passed, 0 failed, 1 warning (uncommitted changes at that time) |
| Nine-file correction committed and pushed; CI | you | CI green (TE-033) |
| Live smoke test of the corrected script before the frontend existed | you | 9 API/CORS passed; 4 frontend failed because the Worker did not exist yet (TE-032) |
| Manual Deploy workflow: approval, Render deployment, API and CORS checks | you | Approval granted; Render succeeded; commit `615e080e...` reported; **9 checks passed** (TE-034) |
| Cloudflare deployment (Wrangler 4.171.0) | you | **Succeeded**: 3 assets uploaded, Worker `codeatlas` published (TE-035) |
| **Integrated smoke test after both deployments** | you | **FAILED: 9 passed, 4 failed; exit code 1** (TE-036). History; not rewritten |
| Manual diagnosis A to F | you | Site serves correctly to `curl`, a browser identity and a browser; `Python-urllib` identity gets 403 `error code: 1010` (TE-037) |
| **User-Agent correction: `python scripts/dev.py check` (Python 3.12)** | builder | Exit 0: **174 backend passed**, **32 frontend passed**; ruff, format, mypy (29 files), TypeScript, ESLint, Prettier, build clean (TE-038) |
| Backend on Python 3.13.18; with gunicorn unimportable (the Windows condition) | builder | 174 passed; **173 passed, 1 skipped** |
| Targeted regression tests (`test_deploy_scripts.py`) | builder | 64 passed (36 before): includes a Cloudflare error-1010 emulator; the default identity passes all 13 checks and `Python-urllib/3.13` reproduces 9 passed, 4 failed |
| Mutation check (identity injection removed) | builder | 9 of the 64 fail; restored, 64 pass |
| `actionlint` with shellcheck; `npm audit`; `verify_phase0.py` | builder | Clean; 0 vulnerabilities; 20 passed, 0 failed, 0 warnings (TE-038, TE-039) |
| Earlier sandbox evidence (guard tests with mutation checks, real gunicorn runs, Wrangler local runtime, script end-to-end tests) | builder | As recorded in TE-021 to TE-030 |

**Not run, and why:** the corrected script against the live site (the builder's sandbox has no route to `workers.dev` or `onrender.com`; an independent fetch of the site through the builder's web tool returned the application's HTML but does not exercise the new identity); a Windows run of the new tests; the GitHub Actions run of the corrected workflow; rollback rehearsal; browser confirmation of the demo-tier notice and Build line; the proxy-chain procedure. Cloudflare Free-plan hard-stop behaviour and dashboard rollbacks remain unverified. The exact Cloudflare rule behind error 1010 was not inspected and no Cloudflare setting was changed.

## 5. User verification instructions

Completed by you (reported): local checks, Docker verification, Render deployment, Cloudflare token, the `production` environment, commit and push of the nine-file correction, CI, the approved Deploy workflow. Remaining steps, in order (full detail in `PHASE_2_VERIFICATION.md` section E):
1. Apply the User-Agent correction to your working tree, repeat `python scripts/dev.py check` (expect 173 passed and 1 skipped on Windows, 32 frontend), commit and push.
2. Check that Cloudflare accepts the new identity: `curl.exe -i -A "cae-smoke-test/1.0 (+https://github.com/iahamedalii/codebase-archaeology-engine)" https://codeatlas.ahamedali.workers.dev/` must answer HTTP 200 with the application's HTML.
3. Run `python scripts/smoke_test.py --api-origin https://cae-api-ec8f.onrender.com --web-origin https://codeatlas.ahamedali.workers.dev` and expect **13 passed, 0 failed**. Paste the output.
4. Optionally run **Actions, Deploy** again on the new commit (it ends with the same smoke test).
5. Inspect the site in a browser: demo-tier notice, Build commit, wake-up message. Confirm Render Auto-Deploy is Off, no Cloudflare Git integration, no payment method or paid upgrade requested.

Common errors and fixes: `DEPLOYMENT.md` section 11 (including the error-1010 row).

## 6. Risks and limitations (details in KNOWN_ISSUES KI-07 to KI-15)

- Both deployments ran through the approved workflow (KI-07, partly resolved). The integrated smoke test does not yet pass: the 4 frontend failures are the client-identity defect KI-16, corrected but not yet verified live. If Cloudflare also rejects the new identity string, `--user-agent` is the documented fallback; no Cloudflare security setting should be weakened to pass the check. Any request for a card or paid upgrade means stop.
- The free API sleeps, restarts and is not for real users (KI-13); the hosting gate is before Phase 5 and before external-user features.
- The proxy chain is not established (KI-09); client IPs must not be used for anything until it is. No code does.
- No Content-Security-Policy yet (KI-08).
- Wrangler enlarges the frontend install (KI-11); actions are pinned to major tags (KI-12).
- GitHub Free environment protections require a **public** repository; making it private breaks the deploy secrets (ADR-0012).
- Security notes: no secret appears in the repository (secret scan clean and extended to deploy hooks); CORS is not an access control; the diagnostic that logs client addresses is off by default and documented as temporary.

## 7. Documentation and continuity

Updated: README, `.env.example` files, ADR-0010 to ADR-0012, `DEPLOYMENT.md`, `PHASE_2_VERIFICATION.md`, provider checklist, module map, decision log (D-029 to D-038; D-015 marked superseded in part), amendments (AM-10), issues register, known issues, traceability, roadmap tracker, test evidence, and Document 09.

Current checkpoint (2026-12-07): Phase 2 is implemented and deployed (Render API commit `615e080e...`, Cloudflare Worker `codeatlas`). The nine-file correction is committed, pushed and CI-green. The integrated smoke test passed 9 of 13 checks; the 4 frontend failures (Cloudflare error 1010 on the Python client's identity) are KI-16. The User-Agent correction (D-039, 28 tests) exists in the working tree, is verified in the sandbox only, and is not committed. Pending: the live 13-check pass, browser confirmation, rollback rehearsal, your approval; the proxy-chain procedure and the hosting gate before Phase 5. Phase 3 is unauthorized.

## 8. Suggested commit messages (you manage Git)
1. `Add exact-origin CORS, trusted-proxy setting and build commit to the API`
2. `Add Cloudflare Workers Static Assets config and hosting notice to the frontend`
3. `Add manual approved deploy workflow, Render blueprint, smoke test and proxy probes`
4. `Document Phase 2 hosting decisions, runbook and verification`
5. (for the User-Agent correction) `Send an identifying User-Agent from the smoke test; reconcile Phase 2 deployment records`

`.env`, `.wrangler/`, `.dev.vars`, `probe-*.json` and `render-logs*` are git-ignored and excluded from snapshots, so they cannot be committed by accident (the last two contain client IP addresses).

## 9. Approval request

Phase 2 is not yet submitted for approval. The corrected integrated smoke test must first pass all 13 checks against the live site, and you need to confirm the browser inspection and the settings listed in section 5. Then explicitly approve Phase 2 or identify required changes. Phase 3 (Authentication and account boundary) will not start until you approve Phase 2.

## 10. Post-delivery correction (2026-12-06): control-socket error in the container

**What you found.** During Windows Docker verification the container logged `[ERROR] Control server error: [Errno 13] Permission denied: '/home/cae'`. Health checks still passed.

**Cause.** Gunicorn 25.1+ opens a control socket (for the `gunicornc` management tool) by default, under `$XDG_RUNTIME_DIR` or `$HOME/.gunicorn`. The image creates its user with `--no-create-home`, so `$HOME` is `/home/cae`, which does not exist and cannot be created under the root-owned `/home`. This is **not** a Phase 2 regression: the Dockerfile user line and the gunicorn pin are identical in the Phase 1 snapshot. It was missed because my sandbox runs as root (gunicorn created the directory there) and I did not scan the logs for errors; that was a gap in my verification (TE-023), now corrected.

**Correction (minimal, one setting).** `control_socket_disable = True` in `backend/gunicorn.conf.py`. The socket is unused, so no home directory or writable path is needed. Gunicorn still runs as the non-root `cae` user, nothing in the Dockerfile or its permissions changed, and one unused local management endpoint is gone. I chose this over creating `/home/cae` because that would keep an unused endpoint and give the user a writable directory it does not otherwise have (D-038, with the alternative noted if `gunicornc` is ever wanted).

**Verification.** Reproduced the exact error as uid 999 with the old config; with the fix there are 0 error lines, no control-socket line, `/health` and `/ready` return 200 and no directory is created (TE-029). New automated guards: a config assertion; a real-gunicorn test (unprivileged user, unusable home) whose control run must reproduce the failure and whose project-config run must be clean (it fails when the fix is reverted, and passes as root and non-root); a CI step that fails the container job on any `[ERROR]`/`Traceback`/`Control server error` in the container log, with a guard test. Totals at that point: 130 backend and 32 frontend tests passed (146 backend after the next correction); Python 3.13 also passes; lint, types and workflow lint are clean.

**Not verified by me:** the Docker image rebuild and the new CI step (no Docker or Actions here). Please re-run `docs/setup/PHASE_2_VERIFICATION.md` section B (it now includes the log check) and confirm the line is gone. Files changed: `backend/gunicorn.conf.py`, `backend/tests/test_gunicorn_conf.py`, `backend/tests/test_gunicorn_runtime.py` (new), `backend/tests/test_deployment_config.py`, `.github/workflows/ci.yml`, and the records (decision log D-038, KI-14, TE-029, ADR-0010, runbook, verification guide, module map, tracker, traceability, Document 09).

## 11. Second post-delivery correction (2026-12-07): false failure in the first Render smoke test

**What you found.** During the first live smoke-test run against the deployed Render API, `cors_varies_on_origin` initially failed even though the API was correct: its response carries `Vary: Origin` (from `backend/app/api/cors.py`) and, from Render's edge, a separate `Vary: Accept-Encoding` line. The frontend was not yet deployed at the time of this run.

**Cause.** A defect in my script, not in the API. `http_fetch()` built the response headers with `{k.lower(): v for k, v in headers.items()}`, which keeps only the **last** line of a repeated header, so `Origin` was lost. My local tests never exercised a repeated header because the local server sends one `Vary` line.

**Correction.** `combine_headers()` lowercases names and joins repeated header lines in order with `, ` (RFC 9110 section 5.3), used for both normal and `HTTPError` responses. Only `scripts/smoke_test.py` and `backend/tests/test_deploy_scripts.py` changed; the CORS module, `render.yaml`, the workflows, the Dockerfile and `gunicorn.conf.py` are untouched.

**Verification (TE-030).** 16 new regression tests: the helper, real `urllib` responses for 200, 404, 403 and 500 in both header orders, a full smoke run against the real app behind a layer that adds its own `Vary: Accept-Encoding` line, error responses, and guards that single headers are unchanged and that a `Vary` without `Origin` still fails. Against the old code 14 of them fail (including your exact scenario); with the fix all pass. Claude's sandbox verification recorded 146 backend and 32 frontend tests passing on Python 3.12; the backend also passed on 3.13. The user's Windows run recorded 145 backend tests passed, one Gunicorn runtime test skipped because Gunicorn is not installed in that environment, and 32 frontend tests passed; all other checks and the production build passed.

**Live verification on 2026-12-07.** Against `https://cae-api-ec8f.onrender.com`, the corrected smoke-test script passed all nine API/CORS checks, including `Vary: Origin, Accept-Encoding`, allowed and rejected preflights, and the expected health/readiness/error responses. Its four frontend checks failed because `https://codeatlas.ahamedali.workers.dev` had not yet been deployed; direct requests to that hostname returned the provider's not-found response. This is an expected pre-deployment state, not evidence of a frontend application defect. The Cloudflare token and GitHub environment configuration are now in place, but the manual deployment workflow has not been run. **Still pending:** push and CI for the current changes, run and approve the manual deployment workflow, deploy the frontend, rerun all 13 live smoke checks, and inspect the deployed site in a browser. Phase 2 remains open and Phase 3 remains unauthorized.

## 12. First deployment and the User-Agent finding (2026-12-07)

**What happened (your reports; TE-033 to TE-037).** After the nine-file correction was committed and pushed (CI green), the manual Deploy workflow was started on `main`, paused at the `production` environment, and was approved. Render deployed commit `615e080e045a5a8007487fd60cc72d15fadadba7` and Cloudflare published Worker `codeatlas`. The integrated smoke test then passed all 9 API and CORS checks (including `cors_varies_on_origin`, confirming KI-15 live) and **failed all 4 frontend checks** with `HTTP 403` and `x-frame-options=SAMEORIGIN`: **9 passed, 4 failed, exit code 1**. Deployment succeeded; post-deployment verification did not.

**Diagnosis (TE-037).** `curl.exe` with its default identity got HTTP 200 with the application's HTML and headers; the JavaScript asset returned 200; a browser-like identity got 200; `Python-urllib/3.13` got **403 `error code: 1010`** with the edge's own headers; a browser loads the site and shows `CAE API - Alive`. A local rerun of the script reproduced the 9/4 result. This is the cause, and it is **not** the cause of the earlier identical-looking failure (TE-032), which happened because the Worker did not exist yet; both are kept as history.

**Root cause.** A defect in the builder's script, not in the application or Cloudflare's configuration. `http_fetch()` used urllib's default `Python-urllib/x` identity, which Cloudflare answers with its client-signature block page. The API (Render) accepted that identity, which is why only the frontend checks failed. My local tests could not have caught it because no local server rejects clients by signature.

**Correction (D-039, KI-16).** Every request now carries an explicit, identifying `User-Agent`: `cae-smoke-test/1.0 (+https://github.com/iahamedalii/codebase-archaeology-engine)`, overridable with `--user-agent` (validated: 1 to 200 characters, no control characters). It is applied in `run_checks` (so any transport receives it) and as `http_fetch`'s default. Failing frontend checks now name Cloudflare error 1010 in their detail line; outcomes are unchanged. Not changed: every assertion, the repeated-header handling, `HTTPError` handling, CORS, security-header, deep-link and bundle/API-origin checks, the workflow, `render.yaml`, `wrangler.jsonc`, the application and every Cloudflare setting.

**Why this choice and why it is safe.** The evidence points at one rejected signature, since `curl`'s default identity is accepted, so the smallest correct change is to stop announcing that signature. An honest identity tells the site owner what the client is and avoids impersonating a browser, which would be misleading and an evasion of a bot rule. No protection is weakened and no site setting is touched. The check still fails when the page, headers, deep link or bundle are wrong (tested). The limit: I cannot prove Cloudflare accepts this exact string, so the first step is the `curl.exe -A` check in `PHASE_2_VERIFICATION.md` E, with `--user-agent` as the fallback.

**Verification and limits.** Sandbox only (TE-038): 64 targeted tests (28 new, including an emulator of the observed block page where the default identity passes 13 of 13 and the old identity reproduces 9 passed, 4 failed), a mutation check, 174 backend and 32 frontend tests, Python 3.13, `actionlint`, `npm audit`, `verify_phase0.py`. Not run: the live 13-check pass, a Windows run, the corrected workflow.

**Snapshot caveat (TE-039).** The handoff ZIP was flat (no directories, no `.git`, two `.env.example` files absent); the tree was reconstructed from its embedded manifest and verified. Future handoffs should use `python scripts/snapshot.py make`, which preserves paths.
