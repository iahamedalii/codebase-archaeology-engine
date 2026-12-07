# Phase 2 report - Early deployment and CI/CD groundwork

Date: 2026-12-05 (corrected 2026-12-06, see section 10). Builder: Claude. Decisions: D-029 to D-038. ADRs: 0010, 0011, 0012. Amendment: AM-10.

## 1. Phase and status

**Phase 2 - IMPLEMENTED, awaiting your verification and approval.** Everything the builder can verify from its sandbox was verified. Everything that needs a real account, Docker, a browser or GitHub Actions was **not run** and is listed for you in `docs/setup/PHASE_2_VERIFICATION.md`. Phase 3 has not started.

### Scope delivered (Document 06 section 5, with your approved decisions)
| Required | Delivered | State |
|---|---|---|
| Deploy a minimal frontend and API | Cloudflare Workers Static Assets config; Render Blueprint and container behaviour; one deploy workflow | Configuration IMPLEMENTED; **no real deployment performed** (needs your accounts) |
| Environment separation and secrets | Single deployed environment plus local; secrets only on the GitHub `production` Environment; build-time vs runtime values documented | IMPLEMENTED; guard-tested |
| CI for lint, types, tests, build | Existing CI extended: reusable by the deploy workflow, container started the way Render starts it, deployment-configuration job | IMPLEMENTED; **Actions NOT RUN** |
| Manual deployment trigger with safe environment separation | `deploy.yml`: manual, `main` only, CI first, approval gate, API then frontend, smoke test | IMPLEMENTED; lint-clean; **NOT RUN** |
| Health checks, logs, rollback basics | `/health` reports the deployed commit; smoke test proves it; log fields; rollback by redeploying an earlier commit; runbook | IMPLEMENTED; rollback **not rehearsed** |
| Worker, database, graph kept minimal | Untouched ("not deployed yet") | As specified |
| Hosting reassessment (your request) | Researched and approved before any implementation | Done (ADR-0010) |

Traceability: NFR-13 (deployment), NFR-10 (portability), NFR-09 (observability), NFR-12 (testing), NFR-05 (security) rows updated in `docs/tracking/REQUIREMENTS_TRACEABILITY.md`; roadmap rows in `ROADMAP_TRACKER.md`.

### Gate status (Document 06): "minimal deployed frontend and API reachable, configuration safe, deployment documented, CI runs on repository changes"
| Gate element | Status |
|---|---|
| Deployed and reachable | **Not yet.** Needs you to perform `DEPLOYMENT.md` sections 3 to 5. |
| Configuration safe | Implemented and guard-tested; the real environment is unverified until you deploy. |
| Documented | Done: runbook, verification guide, three ADRs. |
| CI runs on repository changes | Existed since Phase 1 and ran green on your push; the extended jobs run on your next push. |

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

See `docs/tracking/TEST_EVIDENCE.md` TE-021 to TE-028 for commands and observations.

| Check | Result |
|---|---|
| `python3 scripts/dev.py check` (Python 3.12.3, Node 22.23.5) | Exit 0. Ruff, format, mypy (29 files) clean; **130 backend tests passed**; TypeScript, ESLint, Prettier clean; **32 frontend tests passed**; production build OK |
| Backend on Python 3.13.18 (uv) | ruff and mypy clean; **130 passed** |
| Real gunicorn as an unprivileged user with no home directory (added after your Docker finding) | The exact error reproduced with the old config; clean start with the fix; automated test with a mutation check (TE-029) |
| `npm audit` | 0 vulnerabilities (445 packages) |
| Real gunicorn with Render-style `PORT`, `RENDER_GIT_COMMIT`, CORS | Listening on the supplied port; `/health` returned the supplied commit; preflight 204 and 403; wildcard and `http://` origins stopped startup (exit 3) |
| Wrangler dry run and `wrangler dev` | Config valid without credentials; SPA fallback, security headers, immutable caching and `_headers` behaviour observed; missing asset returns the app (KI-10) |
| Guard tests with three mutation checks | 22 tests; each dangerous mutation failed the suite as intended |
| Smoke, probe and analyzer scripts | 20 tests including end-to-end over real HTTP against the real app; negative cases fail with the right check |
| `actionlint` 1.7.12 with shellcheck | Clean (one warning found and fixed) |
| `python3 scripts/verify_phase0.py` | 20 passed, 0 failed, 0 warnings |

**Not run, and why:** Docker (not in the sandbox); every Render, Cloudflare and GitHub Actions step and the approval gate (needs your accounts and GitHub); a real browser; Windows; the proxy-chain procedure (needs a real deployment and two networks). Dashboard menu labels in the runbook come from documentation. `render.yaml` was not validated by Render. Cloudflare Free-plan hard-stop behaviour, token minimum permissions and dashboard rollbacks were not verified.

## 5. User verification instructions

Follow `docs/setup/PHASE_2_VERIFICATION.md` in order (A to E are the gate; F recommended). Short form:
1. `python scripts/dev.py setup` then `python scripts/dev.py check` (expect 130 backend and 32 frontend tests).
2. Docker run as Render does, with the preflight checks and the container-log check (section B).
3. Frontend build and `npm run deploy:check` (section C).
4. Commit and push; report the CI result (section D).
5. Create free Cloudflare and Render accounts (no card) and the GitHub `production` environment; run **Actions, Deploy**; run the smoke test (`DEPLOYMENT.md` sections 3 to 5; verification section E).
6. Inspect: the demo-tier notice, the Build line on the status page, Render **Auto-Deploy Off**, no Cloudflare Git integration, no payment method, no second automatic deployment after a push.

Common errors and fixes: `DEPLOYMENT.md` section 11.

## 6. Risks and limitations (details in KNOWN_ISSUES KI-07 to KI-14)

- Nothing is verified against real providers until you run the steps (KI-07). The most likely first-run problems are dashboard label differences, a Cloudflare token missing a permission, or the Blueprint asking for something unexpected; each has a troubleshooting row, and any request for a card means stop.
- The free API sleeps, restarts and is not for real users (KI-13); the hosting gate is before Phase 5 and before external-user features.
- The proxy chain is not established (KI-09); client IPs must not be used for anything until it is. No code does.
- No Content-Security-Policy yet (KI-08).
- Wrangler enlarges the frontend install (KI-11); actions are pinned to major tags (KI-12).
- GitHub Free environment protections require a **public** repository; making it private breaks the deploy secrets (ADR-0012).
- Security notes: no secret appears in the repository (secret scan clean and extended to deploy hooks); CORS is not an access control; the diagnostic that logs client addresses is off by default and documented as temporary.

## 7. Documentation and continuity
Updated: README, `.env.example` files, ADR-0010 to ADR-0012, `DEPLOYMENT.md`, `PHASE_2_VERIFICATION.md`, provider checklist, module map, decision log (D-029 to D-037; D-015 marked superseded in part), amendments (AM-10), issues register (SI-13, SI-16), known issues (KI-04 closed; KI-07 to KI-13), traceability, roadmap tracker, test evidence, Document 09. Project Knowledge instructions and the Phase 3 handoff accompany the delivery.
Current checkpoint: Phase 2 implemented. Remaining: your verification and approval; first real deployment; proxy-chain procedure before Phase 5; hosting gate before Phase 5.

## 8. Suggested commit messages (you manage Git)
1. `Add exact-origin CORS, trusted-proxy setting and build commit to the API`
2. `Add Cloudflare Workers Static Assets config and hosting notice to the frontend`
3. `Add manual approved deploy workflow, Render blueprint, smoke test and proxy probes`
4. `Document Phase 2 hosting decisions, runbook and verification`

`.env`, `.wrangler/`, `.dev.vars`, `probe-*.json` and `render-logs*` are git-ignored and excluded from snapshots, so they cannot be committed by accident (the last two contain client IP addresses).

## 9. Approval request
Please run the gate items in `PHASE_2_VERIFICATION.md`, report the results (nothing secret), and tell me explicitly whether you approve Phase 2, or what to change. I will not start Phase 3 (Authentication and account boundary) until you do.

## 10. Post-delivery correction (2026-12-06): control-socket error in the container

**What you found.** During Windows Docker verification the container logged `[ERROR] Control server error: [Errno 13] Permission denied: '/home/cae'`. Health checks still passed.

**Cause.** Gunicorn 25.1+ opens a control socket (for the `gunicornc` management tool) by default, under `$XDG_RUNTIME_DIR` or `$HOME/.gunicorn`. The image creates its user with `--no-create-home`, so `$HOME` is `/home/cae`, which does not exist and cannot be created under the root-owned `/home`. This is **not** a Phase 2 regression: the Dockerfile user line and the gunicorn pin are identical in the Phase 1 snapshot. It was missed because my sandbox runs as root (gunicorn created the directory there) and I did not scan the logs for errors; that was a gap in my verification (TE-023), now corrected.

**Correction (minimal, one setting).** `control_socket_disable = True` in `backend/gunicorn.conf.py`. The socket is unused, so no home directory or writable path is needed. Gunicorn still runs as the non-root `cae` user, nothing in the Dockerfile or its permissions changed, and one unused local management endpoint is gone. I chose this over creating `/home/cae` because that would keep an unused endpoint and give the user a writable directory it does not otherwise have (D-038, with the alternative noted if `gunicornc` is ever wanted).

**Verification.** Reproduced the exact error as uid 999 with the old config; with the fix there are 0 error lines, no control-socket line, `/health` and `/ready` return 200 and no directory is created (TE-029). New automated guards: a config assertion; a real-gunicorn test (unprivileged user, unusable home) whose control run must reproduce the failure and whose project-config run must be clean (it fails when the fix is reverted, and passes as root and non-root); a CI step that fails the container job on any `[ERROR]`/`Traceback`/`Control server error` in the container log, with a guard test. Totals: **130 backend and 32 frontend tests pass**; Python 3.13 also passes; lint, types and workflow lint are clean.

**Not verified by me:** the Docker image rebuild and the new CI step (no Docker or Actions here). Please re-run `docs/setup/PHASE_2_VERIFICATION.md` section B (it now includes the log check) and confirm the line is gone. Files changed: `backend/gunicorn.conf.py`, `backend/tests/test_gunicorn_conf.py`, `backend/tests/test_gunicorn_runtime.py` (new), `backend/tests/test_deployment_config.py`, `.github/workflows/ci.yml`, and the records (decision log D-038, KI-14, TE-029, ADR-0010, runbook, verification guide, module map, tracker, traceability, Document 09).

