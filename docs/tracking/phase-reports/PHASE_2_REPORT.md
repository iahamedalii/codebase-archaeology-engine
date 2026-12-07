# Phase 2 report - Early deployment and CI/CD groundwork

Date: 2026-12-05 (updated 2026-12-07; post-delivery corrections in sections 10 and 11). Builder: Claude. Decisions: D-029 to D-038. ADRs: 0010, 0011, 0012. Amendment: AM-10.

## 1. Phase and status

**Phase 2 - IMPLEMENTED, awaiting final deployment verification and user approval.** Local verification has passed. The Render API is deployed and healthy, and its health, readiness, and CORS behaviour have been verified against the live service. The GitHub `production` environment, its three secrets, and its three variables have been configured. The Cloudflare frontend has not yet been deployed: the manual GitHub Actions deployment workflow has not been executed. The first live smoke-test run therefore passed all nine API/CORS checks and failed the four frontend checks because the frontend deployment was still pending. The corrected smoke-test script has not yet been rerun after a frontend deployment. Phase 3 has not started.

### Scope delivered (Document 06 section 5, with your approved decisions)
| Required | Delivered | State |
|---|---|---|
| Deploy a minimal frontend and API | Cloudflare Workers Static Assets config; Render Blueprint and container behaviour; one deploy workflow | Configuration implemented; Render API deployed and verified; Cloudflare frontend deployment pending |
| Environment separation and secrets | Single deployed environment plus local; secrets only on the GitHub `production` Environment; build-time vs runtime values documented | IMPLEMENTED; guard-tested |
| CI for lint, types, tests, build | Existing CI extended: reusable by the deploy workflow, container started the way Render starts it, deployment-configuration job | Implemented; baseline CI previously passed; updated changes await push and CI execution |
| Manual deployment trigger with safe environment separation | `deploy.yml`: manual, `main` only, CI first, approval gate, API then frontend, smoke test | Implemented and locally inspected; workflow execution pending |
| Health checks, logs, rollback basics | `/health` reports the deployed commit; smoke test proves it; log fields; rollback by redeploying an earlier commit; runbook | IMPLEMENTED; rollback **not rehearsed** |
| Worker, database, graph kept minimal | Untouched ("not deployed yet") | As specified |
| Hosting reassessment (your request) | Researched and approved before any implementation | Done (ADR-0010) |

Traceability: NFR-13 (deployment), NFR-10 (portability), NFR-09 (observability), NFR-12 (testing), NFR-05 (security) rows updated in `docs/tracking/REQUIREMENTS_TRACEABILITY.md`; roadmap rows in `ROADMAP_TRACKER.md`.

### Gate status (Document 06): "minimal deployed frontend and API reachable, configuration safe, deployment documented, CI runs on repository changes"
| Gate element | Status |
|---|---|
| Deployed and reachable | Render API is deployed and reachable; Cloudflare frontend deployment remains pending. |
| Configuration safe | Deployment configuration is guard-tested; GitHub production environment and required secrets/variables are configured. End-to-end deployment safety remains to be verified by executing the workflow. |
| Documented | Done: runbook, verification guide, three ADRs. |
| CI runs on repository changes | Existing CI ran green on the earlier push. The current nine-file working-tree update has not yet been committed or pushed, so CI for these latest changes is pending. |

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

See `docs/tracking/TEST_EVIDENCE.md` TE-021 to TE-030 for sandbox evidence and the latest local/live checks. The live deployment observations below are from the user's verification on 2026-12-07.

| Check | Result |
|---|---|
| `python scripts/dev.py check` (user's Windows environment) | Exit 0. Ruff, format, mypy, TypeScript, ESLint, Prettier and production build clean; **145 backend tests passed, 1 platform-specific test skipped** (Gunicorn runtime test); **32 frontend tests passed** |
| Backend on Python 3.13.18 (uv) | ruff and mypy clean; **146 passed** |
| Real gunicorn as an unprivileged user with no home directory (added after your Docker finding) | The exact error reproduced with the old config; clean start with the fix; automated test with a mutation check (TE-029) |
| `npm audit` | 0 vulnerabilities (445 packages) |
| Real gunicorn with Render-style `PORT`, `RENDER_GIT_COMMIT`, CORS | Listening on the supplied port; `/health` returned the supplied commit; preflight 204 and 403; wildcard and `http://` origins stopped startup (exit 3) |
| Wrangler dry run and `wrangler dev` | Config valid without credentials; SPA fallback, security headers, immutable caching and `_headers` behaviour observed; missing asset returns the app (KI-10) |
| Guard tests with three mutation checks | 22 tests; each dangerous mutation failed the suite as intended |
| Smoke, probe and analyzer scripts | 36 tests including end-to-end over real HTTP against the real app; negative cases fail with the right check; repeated-header regression tests (TE-030) |
| `actionlint` 1.7.12 with shellcheck | Clean (one warning found and fixed) |
| `python scripts/verify_phase0.py` (user's Windows environment) | 20 passed, 0 failed, 1 warning: expected uncommitted working-tree changes while the nine updated paths are being reviewed |

**Still pending:** the updated working tree has not yet been committed/pushed and its CI run is pending; the manual GitHub Actions deployment workflow and its `production` approval gate have not been executed; the Cloudflare frontend has not been deployed; the corrected full live smoke test (13 checks) and real-browser inspection remain pending; rollback has not been rehearsed; the proxy-chain procedure still requires a real deployment and two networks. The live Render API and its API/CORS checks have been verified. `render.yaml` was not independently validated by Render beyond the successful live API deployment. Cloudflare Free-plan hard-stop behaviour and dashboard rollback behaviour remain unverified.

## 5. User verification instructions

The user has completed the local checks, Docker verification, Render API deployment, Cloudflare token setup, and GitHub `production` environment configuration. Remaining steps, in order:
1. Finish reviewing and updating the documentation in the local working tree.
2. Commit and push the reviewed changes; confirm GitHub Actions CI passes for the pushed commit.
3. Open GitHub Actions → Deploy, run the manual workflow on `main`, and approve the `production` environment when GitHub requests approval. Do not run a separate manual Cloudflare deployment; the workflow deploys both services in the intended order.
4. Confirm the workflow reports success, including the API commit check and integrated smoke test. The expected full live smoke test has 13 checks.
5. Inspect the deployed frontend in a browser: demo-tier notice, Build commit, and wake-up notice. Confirm Render Auto-Deploy remains off, Cloudflare Git integration remains disconnected, and no payment method or paid upgrade is requested. Stop if a card or upgrade is required.

Common errors and fixes: `DEPLOYMENT.md` section 11.

## 6. Risks and limitations (details in KNOWN_ISSUES KI-07 to KI-15)

- The Render API is verified against the live provider. The Cloudflare frontend deployment and end-to-end workflow are still pending (KI-07); possible first-run issues include dashboard label differences or a token permission problem. Any request for a card or paid upgrade means stop.
- The free API sleeps, restarts and is not for real users (KI-13); the hosting gate is before Phase 5 and before external-user features.
- The proxy chain is not established (KI-09); client IPs must not be used for anything until it is. No code does.
- No Content-Security-Policy yet (KI-08).
- Wrangler enlarges the frontend install (KI-11); actions are pinned to major tags (KI-12).
- GitHub Free environment protections require a **public** repository; making it private breaks the deploy secrets (ADR-0012).
- Security notes: no secret appears in the repository (secret scan clean and extended to deploy hooks); CORS is not an access control; the diagnostic that logs client addresses is off by default and documented as temporary.

## 7. Documentation and continuity

Updated: README, `.env.example` files, ADR-0010 to ADR-0012, `DEPLOYMENT.md`, `PHASE_2_VERIFICATION.md`, provider checklist, module map, decision log (D-029 to D-038; D-015 marked superseded in part), amendments (AM-10), issues register, known issues, traceability, roadmap tracker, test evidence, and Document 09.

Current checkpoint (2026-12-07): Phase 2 is implemented. Render API deployment and live API/CORS verification are complete. GitHub `production` environment and deployment secrets/variables are configured. The local nine-file update remains uncommitted; push and CI for this update, manual deployment workflow execution, Cloudflare frontend deployment, full live smoke test, browser inspection, and explicit user approval remain pending. The proxy-chain procedure is still required before Phase 5; the hosting gate remains before Phase 5.

## 8. Suggested commit messages (you manage Git)
1. `Add exact-origin CORS, trusted-proxy setting and build commit to the API`
2. `Add Cloudflare Workers Static Assets config and hosting notice to the frontend`
3. `Add manual approved deploy workflow, Render blueprint, smoke test and proxy probes`
4. `Document Phase 2 hosting decisions, runbook and verification`

`.env`, `.wrangler/`, `.dev.vars`, `probe-*.json` and `render-logs*` are git-ignored and excluded from snapshots, so they cannot be committed by accident (the last two contain client IP addresses).

## 9. Approval request

Phase 2 is not yet submitted for approval. First complete the remaining deployment steps in section 5, confirm the full live smoke test and browser inspection, and review the resulting evidence. Then explicitly approve Phase 2 or identify required changes. Phase 3 (Authentication and account boundary) will not start until you approve Phase 2.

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