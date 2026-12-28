# Test and verification evidence

Rules: `../CONVENTIONS.md` section 4. Only commands that were actually run are listed. Phase 0 has no application code, so there are no unit or integration tests yet; the checks below cover the documentation, tracking and governance baseline.

## TE-001 - Builder workspace capability probe
- **Date/environment:** 2026-11-30, builder sandbox (Ubuntu 24.04.5, x86_64, root).
- **Commands (summary):** listing `/mnt/project`; `sha256sum` of the ten project files; version checks for git, python3, pip, node, npm, docker, redis-server, redis-cli, psql, neo4j, java, zip, unzip, tar, curl, jq, make; `nproc`, `free -h`, `df -h`; `curl` status checks against PyPI, the npm registry, github.com, api.github.com, example.com; `git ls-remote https://github.com/tree-sitter/tree-sitter HEAD`; a throwaway venv with `pip install flask pytest`; `npm view vite version`; `apt-get update` then `apt-get install -s redis-server postgresql`; write/read/delete of a probe file in `/mnt/user-data/outputs`.
- **Result:** see `../setup/WORKSPACE_CAPABILITIES.md`. Docker, Neo4j, psql, redis-server and jq were not found. apt install was simulated only. `api.github.com` was intermittent (403 then 200).
- **Not covered:** cross-session persistence; actual installation of PostgreSQL or Redis; the user's local environment.

## TE-002 - Phase 0 verification script, first run (before the first commit)
- **Command:** `python3 scripts/verify_phase0.py`
- **Result:** 13 passed, 0 failed, 1 warning (no `.git` directory yet, so history was not checked). Checks: spec baseline matches manifest (9 files); no unlisted spec files; 9 spec documents; 27 required files exist; relative Markdown links resolve; no secret-like strings; traceability covers all 35 PRD FR/NFR ids; covers all 22 PRD acceptance criteria; tracker phases 0..14 match Document 06; every referenced SI-nn is defined (20); `.gitignore` and `.gitattributes` protections present; no application code present.
- **Not covered:** the content quality of the documents (needs your review); that the PRD-to-phase mapping is the mapping you intend.

## TE-003 - Negative tests: the script fails when it should
- **Method:** copy of the repository in `/tmp`, one deliberate defect at a time, `python3 scripts/verify_phase0.py`, then restore.
- **Results (all as expected, exit code 1 each time):** altering a spec file -> manifest mismatch; planting a fake GitHub-token-shaped string -> secret check fails; deleting FR-07 from the matrix -> "missing FR-07"; adding `backend/app.py` -> scope guard fails; adding a link to a missing file -> link check fails. The restored copy passed again (13 passed, exit 0).
- **Not covered:** secret formats other than those in the script's pattern list.

## TE-004 - Archive and clean-extraction check, revision 0 archive (superseded by TE-007)
- **Date:** 2026-11-30. **Status:** obsolete. **Procedure:** ZIP including `.git`; SHA-256; extract to an empty directory; `git fsck`; `git status --porcelain`; `git log --oneline`; `python3 scripts/verify_phase0.py`; compare the nine spec files with the originals.
- **Result:** the extraction passed (14 passed, 0 failed, 0 warnings; `git fsck` clean; nine spec files identical to the originals). That archive's `.git/config` carried Claude's identity (see TE-005); it has been removed from outputs and replaced by the revision 1 archive.
- **Not covered:** the attribution problem was not noticed by this check.

## TE-005 - Git attribution audit (read-only) - historical, superseded
- **Date:** 2026-12-01. **Status:** no longer applicable; kept as evidence. The user decided to own all Git operations and start a fresh history (D-019, D-020).
- **Result at the time:** four commits, every author and committer `Claude (AI builder) <noreply@anthropic.com>`; no remote; no tags, trailers or signatures; the first archive's local `.git/config` carried Claude's identity.

## TE-006 - Attribution-correction dry run - historical, superseded
- **Date:** 2026-12-01. **Status:** not needed after D-019 and D-020; the procedure was never applied to any repository of yours.
- **Result at the time:** on scratch copies with a fake identity the procedure kept commit count, file contents and messages and replaced author and committer; it never opened an editor and refused on a dirty working tree.

## TE-007 - Revision 1 archive check (with `.git`) - obsolete
- **Status:** that archive (which contained `.git` history authored as Claude) is obsolete and was removed from the delivery folder. Its replacement is verified in TE-010.

## TE-008 - Phase 0 verification script, run on the consolidated tree
- **Command:** `python3 scripts/verify_phase0.py` (run on a copy of the project without `.git`, i.e. as in the delivery ZIP).
- **Result:** 20 passed, 0 failed, 0 warnings. Checks: spec baseline matches the manifest (9 files, none unlisted); required files; relative links; no secret-like strings; all 35 PRD FR/NFR ids and 22 acceptance criteria in the traceability matrix; tracker phases 0..14 match Document 06; all SI references defined (20); ignore rules; scope guard (no application code); every ADR declares a status; decision ids unique; every referenced D-, P-, AM-, ADR- and TE- identifier defined (9 amendments). The only non-check line is an INFO that no `.git` exists, which is expected in a delivery ZIP.
- **Not covered:** document content quality; whether the ADR-0005 comparison reproduces your policy exactly (needs your review).

## TE-009 - Snapshot tooling tests (`scripts/snapshot.py`)
- **Date:** 2026-12-01. **Method:** scratch copy of the project in `/tmp` with deliberately planted files, then `make`, extraction and `verify`.
- **Results:** `make` built a ZIP plus a `.sha256` sidecar; the ZIP contained the manifest and no `.git`, `.env`, `.env.local`, `node_modules`, `.venv`, `.pem`, `.pyc` or other `.zip` files, and did contain `.env.example`; `zipfile.testzip()` reported no errors. `verify` on a clean extraction passed. After modifying `README.md`, deleting `AGENTS.md`, adding `newfile.txt` and adding a `.env`, `verify` reported exactly MODIFIED `README.md`, MISSING `AGENTS.md`, EXTRA `newfile.txt`, ignored the `.env`, and exited non-zero. Converting `README.md` to CRLF line endings still verified (PASS). `changes` listed Added, Modified and Removed correctly. With a GitHub-token-shaped string planted in the project, `make` refused and created no ZIP.
- **Not covered:** execution on Windows (Python is not yet confirmed on your machine); very large trees.

## TE-010 - Phase 0 ZIP (before approval): build, extraction and verification - superseded by TE-012
- **Procedure (run at delivery):** `python3 scripts/snapshot.py make` writes the ZIP and its `.sha256`; confirm no `.git` entries; extract into an empty directory; `python3 scripts/snapshot.py verify`; `python3 scripts/verify_phase0.py`; compare the nine spec files with the originals in Project Knowledge; compare file counts.
- **Result (2026-12-01):** the ZIP `codebase-archaeology-engine_phase0_final.zip` passed every check (sidecar hash OK, no errors, no `.git`, manifest match on extraction, 20 passed / 0 failed / 0 warnings, nine spec files identical to the originals). It has been replaced by the approved ZIP (TE-012).

## TE-011 - Phase 0 verification script, run after recording the approvals
- **Command:** `python3 scripts/verify_phase0.py` (on a copy of the project without `.git`).
- **Result:** 20 passed, 0 failed, 0 warnings. New content checked by the existing cross-reference checks: 25 decisions with unique ids, every referenced D-, P-, AM-, ADR- and TE- identifier defined, every ADR has a status.
- **Not covered:** document content quality.

## TE-012 - Approved Phase 0 ZIP: build, extraction and verification
- **Procedure (run at delivery):** `python3 scripts/snapshot.py make`; confirm no `.git` entries; extract into an empty directory; `python3 scripts/snapshot.py verify`; `python3 scripts/verify_phase0.py`; compare the nine spec files with the originals; list files changed since the previous ZIP with `python3 scripts/snapshot.py changes`.
- **Result:** reported in `PHASE_0_DELIVERY_VERIFICATION.md` and `PHASE_0_APPROVAL_UPDATE.md` next to the ZIP, because a ZIP cannot contain its own hash or the result of checking itself.

## Phase 1 (2026-12-03). Sandbox: Linux, Python 3.12.3, Node 22.23.5. No Docker, no browser, no Windows.

## TE-013 - Phase 1 start: snapshot reconstruction and Phase 0 baseline
- **Commands:** `sha256sum codebase-archaeology-engine_snapshot_20261203.zip`; `python3 scripts/snapshot.py verify`; `python3 scripts/verify_phase0.py`.
- **Result:** ZIP SHA-256 `03f91053eaa8ee779a20285d6ca26df7d331d58c390ee49e0b1fd10e6dc7c61e` matches your value; snapshot ID (SHA-256 of the manifest) `310f65ad91815e66cdb630224a3a6e878bc006c0d1f092e4d4cb719b1bd55fe3` matches; `snapshot.py verify` PASS with 44 files; `verify_phase0.py` 20 passed, 0 failed, 0 warnings, plus the expected "no .git" info line. Your README correction is present (the text `(approved, D-005)` is absent).
- **Not covered:** the approved Phase 0 ZIP was not supplied, so the exact set of differing files could not be listed with `snapshot.py changes`. Evidence that only README changed is indirect (same 44-file count, all checks pass).

## TE-014 - Backend checks
- **Commands (in `backend/`):** `python -m ruff check .`; `python -m ruff format --check .`; `python -m mypy`; `python -m pytest`.
- **Result:** ruff `All checks passed!`; `22 files already formatted`; mypy strict `Success: no issues found in 22 source files`; pytest **31 passed**. Tests cover settings (defaults, overrides, invalid values, immutability), health vs readiness (including a raising check that must not leak its message), the error envelope for 404/405/413/500 and `ApiError`, correlation-ID acceptance and replacement, JSON and console logging (no query string or Authorization header logged; traceback only in logs), OpenAPI route parity, and import-boundary rules.
- **Not covered:** Python 3.13 and Windows (CI matrix covers them once pushed).

## TE-015 - Frontend checks
- **Commands (in `frontend/`):** `npm run typecheck`; `npm run lint`; `npm run format:check`; `npm test`; `npm run build`; `npm audit`.
- **Result:** tsc clean; ESLint exit 0 (typescript-eslint strict-type-checked, jsx-a11y, react-hooks); Prettier clean; Vitest **4 files, 22 tests passed** (API client success/envelope/gateway/network/timeout/abort/invalid body/503 handling; operations vs OpenAPI contract; status page ok/failing check/error with correlation ID/unreachable API/re-check; routing, landmarks, skip link, not-found); Vite production build succeeded (JS 351.6 kB, CSS 8.9 kB); `npm audit` 0 vulnerabilities (all and production-only). Built CSS contains no default Tailwind palette classes (0 matches for `color-blue`, `color-red-`, `shadow-lg`).
- **Not covered:** real browser rendering, visual design, screen-reader behaviour, keyboard navigation beyond DOM-level assertions.

## TE-016 - Clean-copy install and full check
- **Procedure:** copy the project without `node_modules`, `.venv`, `dist` and caches into an empty directory; `python3 scripts/dev.py setup`; `python3 scripts/dev.py check`.
- **Result:** setup exit 0 (venv, `pip install -r backend/requirements-dev.txt`, `npm ci`); check exit 0 ending `All checks passed.` (31 backend tests, 22 frontend tests, build).
- **Not covered:** Windows; this is the Linux equivalent of the gate.

## TE-017 - Runtime smoke (sandbox)
- **Commands:** Flask dev server and Vite dev server started together; `curl` through the Vite proxy; gunicorn run with `CAE_ENV=production`; Vite alone with the API stopped.
- **Result:** `/api/v1/health` through `http://127.0.0.1:5173` returned 200 with the expected JSON; `/` and `/status` return 200 (SPA fallback); `/api/v1/ready` 200 `{"status":"ready","checks":{}}` under gunicorn with one JSON access-log object per request including `correlation_id`; unknown path returned the error envelope; with the API stopped the Vite proxy returned an empty 502, which the client maps to `API_UNAVAILABLE`.
- **Not covered:** a browser loading the pages.

## TE-018 - Docker build and run: NOT RUN
- No Docker in the sandbox. `backend/Dockerfile` and `compose.yaml` are unverified. Steps for you: `docs/setup/PHASE_1_VERIFICATION.md` step 5. The CI job `api-image` repeats the check on Linux after you push.

## TE-019 - GitHub Actions workflow
- **Run:** YAML parse and `actionlint` on `.github/workflows/ci.yml`: no findings.
- **NOT RUN:** execution on GitHub (needs your push). Action versions and runner labels were verified from the actions' repositories (see `setup/PROVIDER_CHECKLIST.md`).

## TE-020 - Documentation verifier after the governed change (D-028)
- **Command:** `python3 scripts/verify_phase0.py` in the working tree (with `node_modules`, `.venv`, `dist` present) and in the clean copy.
- **Result:** 20 passed, 0 failed, 0 warnings. Before the change the verifier failed on a tree with installed dependencies (it scanned `node_modules`, reporting broken links and a token-like test string inside a third-party package) and its scope guard forbade all application code. See D-028 for exactly what changed.

## TE-021 - Backend suite, Phase 2 (Python 3.12 and 3.13)
- **Commands:** `python3 scripts/dev.py check` (project venv, Python 3.12.3); and, in a separate `uv` environment on **Python 3.13.18**: `ruff check .`, `mypy`, `pytest -q` in `backend/`.
- **Result (both):** ruff clean; mypy "no issues found in 29 source files"; **174 passed** as of TE-038 (127 at first delivery, 130 after TE-029, 146 after TE-030, 174 after TE-038). 30 files formatted. New or extended files: `test_cors.py` (16), `test_proxy_and_diagnostics.py` (11), `test_config.py` (26), `test_gunicorn_conf.py` (7), `test_gunicorn_runtime.py` (1), `test_health_and_readiness.py` (6), `test_openapi_contract.py` (3), `test_deploy_scripts.py` (36), `test_deployment_config.py` (23); the rest are Phase 1 tests, unchanged except the health assertion.
- **What this does not show:** Windows, or behaviour behind a real proxy.

## TE-022 - Frontend suite, Phase 2
- **Commands:** `python3 scripts/dev.py check` (frontend part) and `npm audit` in `frontend/`.
- **Result:** typecheck, ESLint, Prettier clean; **32 passed** in 4 files (22 from Phase 1 plus the absolute API URL, no-credentials, `commit` contract, slow-API explanation, build commit, and hosting-notice tests); production build succeeds; `npm audit`: 0 vulnerabilities (445 packages after adding Wrangler).
- **Not run:** a real browser; the tests use jsdom with fake timers for the slow-API case.

## TE-023 - Real gunicorn with Render-style environment (no Docker)
- **Run in the sandbox (Linux) with the project's actual `gunicorn.conf.py`:** `PORT=10555`, `RENDER_GIT_COMMIT=<40 hex>`, `CAE_ENV=production`, `CAE_CORS_ALLOWED_ORIGINS=https://codeatlas.example.workers.dev`.
- **Observed:** the server listened on 10555; `/api/v1/health` returned `"commit"` equal to the supplied hash; a preflight from the allowed origin returned `204` with `Access-Control-Allow-Origin`, methods, headers, `Max-Age: 600`, `Vary: Origin`; a preflight from another origin returned `403`.
- **Fail-fast:** `CAE_CORS_ALLOWED_ORIGINS='*'` and `http://x.example` in production each stopped gunicorn with exit code 3 and the validation message ("invalid CORS origin" / "must use https").
- **Not run:** the Docker image build and container; `docker` is not available here.
- **Correction (2026-12-06):** this run did **not** show a defect that your Docker verification then found. The sandbox runs as **root**, so gunicorn silently created `/home/cae` and the control-socket error could not occur, and I did not scan the log for errors. See TE-029.

## TE-024 - Cloudflare configuration in the local Workers runtime
- **Commands:** `npx wrangler deploy --dry-run` (no credentials) and `npx wrangler dev` with `curl` checks, in `frontend/` after `npm run build` (Wrangler 4.171.0).
- **Observed:** the dry run read the assets directory and exited cleanly; `wrangler dev` reported "Parsed 2 valid header rules"; `/` and `/status` returned 200 with `x-content-type-options`, `x-frame-options: DENY`, `referrer-policy`, `permissions-policy`; a hashed `/assets/*.js` returned `Cache-Control` immutable; a missing `/assets/missing.js` returned `index.html` with 200 (KI-10); `/_headers` was not served as content.
- **Not run:** any real `wrangler deploy`, workers.dev URL, Free-plan limits, dashboard rollback.

## TE-025 - Deployment guard tests and mutation checks
- **Command:** `pytest tests/test_deployment_config.py` (23 tests) reading the real `render.yaml`, both workflows, `wrangler.jsonc`, `_headers`, `Dockerfile`, `.gitignore`, `.env.example`.
- **Mutation checks (real files edited, then restored):** (1) Render `autoDeployTrigger` set to `commit`: 1 test failed as intended; (2) a `push` trigger added to `deploy.yml`: 1 failed; (3) the hook URL echoed and the plan changed to `starter`: 2 failed. All 21 then-existing tests passed after restoring; a 22nd (ignored proxy-procedure outputs) was added afterwards.
- **Meaning:** these protect the no-duplicate-deployment, no-paid-plan and no-leaked-secret rules; they do not prove how GitHub or Render behave.

## TE-026 - Smoke, probe and analyzer scripts end to end
- **Command:** `pytest tests/test_deploy_scripts.py` (20 tests at the time; 36 after TE-030). `smoke_test.py` ran over real HTTP against this project's Flask app and a local static server that mimics the deployed frontend.
- **Passes against a correct deployment**; **fails** (with the specific check named) for missing CORS, a different allowed origin, a different commit, an unreachable API (one result, no further checks), and a bundle built for another API. The analyzer was tested with synthetic Render-style logs: it names a candidate only for two networks with consistent evidence and refuses for one network, a repeated IP, too few samples, a varying position, missing log lines, and forged entries that displace the client IP; the probe's requests all appear, uniquely labelled, in the API's own log.
- **Not run:** against Render or Cloudflare.

## TE-027 - Workflow linting
- **Command:** `actionlint` 1.7.12 with `shellcheck` on `.github/workflows/ci.yml` and `deploy.yml`.
- **Result:** one shellcheck warning (unused loop variable in `ci.yml`) was found and fixed; final run clean (exit 0). **Not run:** execution on GitHub.

## TE-028 - Documentation verifier and snapshot tooling
- **Command:** `python3 scripts/verify_phase0.py` in the working tree and the clean copy of the delivery; `python3 scripts/snapshot.py make` and `verify`.
- **Result:** see the delivery verification report next to the ZIP (the ZIP cannot contain its own hash). The tooling change is D-037: `.wrangler/` ignored, `.dev.vars` excluded, deploy-hook URLs flagged by the secret scan, amendment count relaxed to a minimum.

## TE-029 - Control-socket error found by the owner's Docker verification (corrected 2026-12-06)
- **Report:** `[ERROR] Control server error: [Errno 13] Permission denied: '/home/cae'` in the container log; the process runs as uid 999 `cae`, whose passwd home `/home/cae` does not exist (`useradd --no-create-home`). Health checks kept passing.
- **Root cause (read from the installed gunicorn 27.0.1 source):** since gunicorn 25.1 a control socket for the `gunicornc` management tool is created by default at `$XDG_RUNTIME_DIR/gunicorn.ctl`, else `$HOME/.gunicorn/gunicorn.ctl`, creating the directories. `/home` is root-owned, so creating `/home/cae` fails. The Dockerfile user line and the gunicorn pin are byte-identical in the Phase 1 snapshot, so this **predates Phase 2**.
- **Why my evidence missed it:** TE-023 ran as root in the sandbox (gunicorn created `/home/cae`, removed afterwards) and I did not scan the log for errors. That was a gap in my verification, not something the environment hid.
- **Reproduction (sandbox, uid 999 via `setpriv`, `HOME=/home/cae`, `XDG_RUNTIME_DIR` unset, current config):** the exact error line appeared; `/health` still returned 200.
- **Fix:** `control_socket_disable = True` in `backend/gunicorn.conf.py` (the socket is unused; no directory needed; Dockerfile permissions unchanged, still non-root, no home directory). Same reproduction afterwards: 0 error lines, no control-socket line, `/health` and `/ready` 200, no directory created.
- **Automated guards:** `test_the_unused_control_socket_is_disabled` (config flag); `test_gunicorn_runtime.py` starts **real gunicorn** as an unprivileged user with an unusable home, first with gunicorn's defaults (must reproduce the error, or it skips with the log) and then with the project config (must be 200 and error-free, and create no directory). Gunicorn auto-loads `./gunicorn.conf.py`, so the control run passes an explicit empty config (found while building this test). **Mutation check:** with the fix reverted the test fails showing the exact error; restored, it passes. It passes both when run as root (it drops to uid 65534) and as uid 999. A CI step now fails the `api-image` job if the container log contains `[ERROR]`, `Traceback` or `Control server error`, guarded by `test_ci_fails_when_the_container_logs_an_error`.
- **Result after the fix:** backend 130 passed on Python 3.12 and 3.13; ruff and mypy (29 files) clean; actionlint clean; frontend unchanged (32).
- **Not run:** the Docker image rebuild and the new CI step (no Docker or Actions here). Re-run `docs/setup/PHASE_2_VERIFICATION.md` section B on Windows.

## TE-030 - Smoke test lost repeated response headers (corrected 2026-12-07)
- **Report:** the first Render deployment's smoke test failed `cors_varies_on_origin`; the API's real response had `Vary: Origin` and a separate `Vary: Accept-Encoding` line. The API was correct.
- **Cause (reproduced first):** `http_fetch()` in `scripts/smoke_test.py` used a dict comprehension over `headers.items()`, keeping only the last line of any repeated header. Against a bare server sending two `Vary` lines, the old code returned `'Accept-Encoding'` for both a 200 and a 404 (the `HTTPError` path). `vary` was the only repeatable header the script reads.
- **Why I missed it:** my local servers sent a single `Vary` line, so no earlier test had a repeated header.
- **Fix:** `combine_headers()` (lowercase names; repeated lines joined in order with `, `, RFC 9110 section 5.3) used for both response paths. Files changed: `scripts/smoke_test.py`, `backend/tests/test_deploy_scripts.py`. Verified byte-identical to the delivered rev2: `cors.py`, `render.yaml`, both workflows, `Dockerfile`, `gunicorn.conf.py`, `wrangler.jsonc`.
- **Tests (16 new, 36 in the file):** helper unit tests; real `urllib` responses for 200, 404, 403, 500 with the lines in both orders; the real API behind a layer adding its own `Vary: Accept-Encoding` line (before and after the API's own), full smoke run passes; error responses keep both values; guards that single headers are unchanged and a `Vary` lacking `Origin` still fails.
- **Mutation check:** with the old `http_fetch` restored, 14 of the 36 fail (including the end-to-end tests for your scenario); with the fix, 36 pass.
- **Full checks after the fix:** `dev.py check` exit 0 (146 backend, 32 frontend; ruff, format, mypy 29 files; TypeScript, ESLint, Prettier, build); backend on Python 3.13.18: 146 passed; `ruff` clean on the script; `actionlint` clean; `npm audit` 0 vulnerabilities; `verify_phase0.py` 20 passed.
- **Not run:** the script against the real deployment (yours to re-run); no ZIP, snapshot, commit or push was made.

## Provenance note for TE-031 to TE-037
These entries record what **you** reported on 2026-12-07 (Windows runs, GitHub Actions output, provider output, PowerShell diagnostics). The builder could not observe them and did not re-run them; they are recorded as reported, with the exact results given, and the original failures are kept as failures. TE-038 and TE-039 are the builder's own runs.

## TE-031 - Windows verification before the nine-file commit (user-reported, 2026-12-07)
- **Commands:** `python scripts/dev.py check` and `python scripts/verify_phase0.py` on Windows 11 (Python 3.13.7, Node 22.19.0).
- **Result:** Ruff pass; format 30 files; MyPy 29 files, no issues; backend **145 passed, 1 skipped** (the gunicorn runtime test module skips where gunicorn is not installed, by design: `pytest.importorskip`); frontend **32 passed**; TypeScript, ESLint, Prettier, production build pass; `verify_phase0.py` **20 passed, 0 failed, 1 warning** (uncommitted working-tree changes, expected at that moment).
- **Reading:** 145 passed plus 1 skipped equals the 146 tests the sandbox collected, so the two environments agree.

## TE-032 - Live smoke test of the corrected script before the frontend existed (user-reported)
- **Result, as recorded in the Phase 2 report and Document 09 at the time:** the 9 API and CORS checks passed against the live Render API (including `cors_varies_on_origin`); the 4 frontend checks failed, and requests to the workers.dev hostname returned the provider's not-found response because the Worker had not been deployed.
- **Status:** historical. That attribution was correct for that run. It is not the cause of the later failure in TE-036.

## TE-033 - Nine-file correction committed and pushed; CI (user-reported)
- The nine files (`backend/tests/test_deploy_scripts.py`, `scripts/smoke_test.py` and seven documents) were reviewed, committed and pushed to `main` after the Phase 2 baseline commit `3de27d0`. GitHub Actions `CI` for that push completed successfully (all jobs green, including `api-image`, whose container-log check guards KI-14).
- The commit hash of that push was not stated. The deployment in TE-034 ran from `615e080e045a5a8007487fd60cc72d15fadadba7`; the `cors_varies_on_origin` PASS in that run shows the deployed `scripts/smoke_test.py` already contained the header-combining fix (inference). Confirm with `git log` that `615e080` is, or descends from, the nine-file commit.

## TE-034 - Manual Deploy workflow: approval, Render deployment, API and CORS checks (user-reported)
- The Deploy workflow was started manually on `main`, paused at the `production` environment, was approved by you, and proceeded. The Render deployment **succeeded**.
- `/api/v1/health` reported the deployed commit `615e080e045a5a8007487fd60cc72d15fadadba7`.
- **Passed (9):** `api_health_runs_expected_commit`, `api_ready` (HTTP 200), `api_error_envelope` (HTTP 404), `cors_allows_the_web_origin`, `cors_sends_no_credentials_header`, `cors_varies_on_origin`, `cors_withholds_header_from_other_origins`, `cors_preflight_allowed` (HTTP 204), `cors_preflight_rejected_for_other_origins` (HTTP 403).
- Targets: API `https://cae-api-ec8f.onrender.com`; Render Auto-Deploy Off; deploy hook, Cloudflare token and account ID are `production` environment secrets (values not recorded); `HOSTING_TIER=demo`.

## TE-035 - Cloudflare deployment through Wrangler 4.171.0 (user-reported)
- **The deployment step succeeded.** Assets directory `frontend/dist` on the runner; 5 files read; **3 new or modified assets uploaded** (`/index.html`, `/assets/index-Dxd-NdCa.css`, `/assets/index-DcD-EMwt.js`), all successfully; Worker `codeatlas` uploaded; triggers deployed; URL `https://codeatlas.ahamedali.workers.dev`; Version ID `f6921c85-2522-4304-bc98-d672861cb9bc`.
- The Worker name in `frontend/wrangler.jsonc` is `codeatlas` (the specification's example name was `cae-web`).

## TE-036 - Integrated smoke test after both deployments: FAILED (user-reported; historical, not to be rewritten)
- **Result: 9 passed, 4 failed; the workflow ended with exit code 1.** The deployment succeeded; the post-deployment verification did not.
- **Failed:** `web_root`: HTTP 403; `web_deep_link_serves_the_app`: HTTP 403 for `/status`; `web_security_headers`: `nosniff=None`, `x-frame-options=SAMEORIGIN`; `web_bundle_points_at_the_api`: no `/assets/*.js` script found in index.html.
- **Passed:** the 9 API and CORS checks listed in TE-034.
- **Cause:** see TE-037 and KI-16.

## TE-037 - Manual diagnosis of the frontend and a local rerun (user-reported), with the builder's corroboration
| Test | Command (PowerShell) | Result |
|---|---|---|
| A | `curl.exe -i https://codeatlas.ahamedali.workers.dev/` | HTTP 200; the React `index.html` referencing `/assets/index-DcD-EMwt.js` and `/assets/index-Dxd-NdCa.css`; `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy: strict-origin-when-cross-origin`, the expected `Permissions-Policy` |
| B | `curl.exe -I .../assets/index-DcD-EMwt.js` | HTTP 200, `Content-Type: text/javascript` |
| C | `curl.exe -i -A "Python-urllib/3.13" .../` | **HTTP 403**, body `error code: 1010`, `X-Frame-Options: SAMEORIGIN`, `Referrer-Policy: same-origin`, none of the application's headers |
| D | `curl.exe -i -A "Mozilla/5.0 ... Chrome/142.0.0.0 Safari/537.36" .../` | HTTP 200, correct HTML and application headers |
| E | opened the site in a browser | The application loaded; System status showed `CAE API - Alive` (so Cloudflare serves the frontend and the browser reaches the Render API) |
| F | `python scripts/smoke_test.py --api-origin ... --web-origin ...` (before the correction) | 9 passed, 4 failed again: the same client identity is rejected |
- **Reading:** C reproduces the failure pattern exactly; A, B and D show the site serves correctly to other clients. `curl`'s own default identity is accepted, so the rejection is of the specific `Python-urllib` signature.
- **Builder corroboration (2026-12-07):** an independent fetch of the site through the builder's web-fetch tool, which has its own client identity, returned the application's HTML (title "Codebase Archaeology Engine"). This supports "the site is serving"; it does **not** test the corrected smoke-test identity.
- **Not verified here:** the exact error-1010 rule (Cloudflare Browser Integrity Check, a managed rule, or an account setting) was not inspected. The builder made no change to any Cloudflare setting.

## TE-038 - User-Agent correction: builder's sandbox verification (Linux, 2026-12-07)
- **Change:** `scripts/smoke_test.py` sends an explicit identifying User-Agent on every request; `--user-agent` overrides it; 403 error-1010 responses are named in the check details (outcomes unchanged). `backend/tests/test_deploy_scripts.py` gained 28 tests. No other source or configuration file changed (`ci.yml`, `deploy.yml`, `render.yaml`, `wrangler.jsonc`, `Dockerfile`, `gunicorn.conf.py` and `cors.py` are byte-identical to the supplied ones).
- **Targeted:** `pytest tests/test_deploy_scripts.py`: **64 passed** (36 before). They cover: the default identity is honest and not a browser or the Python default; both the 200 and `HTTPError` paths send it; callers can replace it (any header-name case) without a duplicate; every request of a smoke run, to both servers, carries it; the configured value reaches a custom transport; against an emulator of the observed Cloudflare block page (403, `error code: 1010`, `SAMEORIGIN`, no app headers) the default identity passes all **13** checks, while `Python-urllib/3.13` reproduces **9 passed, 4 failed** with the same four checks and the cause named in each detail; a broken frontend is still reported; only the real block page is recognised; the option rejects empty, oversized and header-injecting values; the command line passes it through; repeated-header combining still works.
- **Mutation check:** with the identity injection removed (urllib's default restored) 9 of the 64 fail, including the emulator test; restored, 64 pass.
- **Full checks:** `python scripts/dev.py check` (Python 3.12.3) exit 0: ruff, format (30 files), mypy (29 files) clean; **174 backend passed**; TypeScript, ESLint, Prettier clean; **32 frontend passed**; build OK. Backend on Python 3.13.18: ruff, mypy clean, **174 passed**. With gunicorn made unimportable (the Windows condition): **173 passed, 1 skipped**, the shape your Windows run should show. `actionlint` with shellcheck: clean. `npm audit`: 0 vulnerabilities. `verify_phase0.py`: see TE-039.
- **Not run:** the corrected script against the live site (no network route from the builder's sandbox to `workers.dev` or `onrender.com`); a Windows run of the new tests; the GitHub Actions run of the corrected workflow.

## TE-039 - Reconstruction of the supplied handoff snapshot (builder, 2026-12-07)
- **Finding:** `GitHub-Codebase-Archaeology-Engine-Phase2-Handoff.zip` is **flat**: 136 entries, none with a directory component, three duplicate names (`README.md`, `__init__.py`, `context.py`), no `.git`, and no `.env.example` or `frontend/.env.example`.
- **Method:** every file was matched to its path by SHA-256 against the embedded `SNAPSHOT_MANIFEST.sha256` (the rev2 manifest): 122 matched exactly, 13 differ from rev2 and were placed by unique file name (no ambiguity remained), and the two missing templates were restored from rev2 (their hashes equal the manifest's; **their current state in your repository is unknown**). The reconstructed tree passed the full check unchanged: ruff, mypy, 146 backend, 32 frontend, `verify_phase0.py` 20 passed.
- **Differences from rev2:** the Worker rename to `codeatlas` (`frontend/wrangler.jsonc`, comments in `render.yaml` and `settings.py`, README), the nine files of the correction (the two code files byte-identical to what the builder delivered; the documents edited after delivery), UTF-8 byte-order marks added to `DEPLOYMENT.md`, `PHASE_2_VERIFICATION.md` and `TEST_EVIDENCE.md` (removed again: `.editorconfig` requires plain UTF-8).
- **Limit:** the source commit cannot be read from the ZIP. The commits quoted here (`3de27d0`, `615e080e...`) come from your message.

## TE-040 - Phase 2 closing verification (user-reported, 2026-12-10)
Reported by the user in the Phase 2 approval and Phase 3 start messages; the builder did not observe or re-run it.
- **Commit:** `80f59b6` on `main`.
- **Windows:** 173 backend passed, 1 skipped; 32 frontend passed; `verify_phase0.py` 20/20.
- **Live integrated smoke test:** **13 passed, 0 failed** (the User-Agent correction D-039 verified live; KI-16 closed).
- **GitHub Actions:** CI and the manual Deploy workflow both green.
- **Browser:** demo-tier notice, Build line and `CAE API - Alive` on `/status`.
- **Settings:** Render Auto-Deploy Off; Cloudflare Git integration disconnected; no payment method added.
- **Outcome:** Phase 2 approved (D-041). TE-036 stays as the historical failure.

## TE-041 - Handoff snapshot check at Phase 3 start: FAILED (builder, 2026-12-11)
- **Command:** `python3 scripts/snapshot.py verify` and `sha256sum -c SNAPSHOT_MANIFEST.sha256` on the supplied `CodeAtlas-Latest-Source.zip`.
- **Result:** the archive was intact, but **14 files differed** from its manifest.
- **Cause (compared with public archives of the repository, read-only, no credentials):** the ZIP's 137 files were identical to commit `615e080` (before the User-Agent fix, D-039 to D-042 absent); its manifest matched the older commit `3de27d0`.
- **Resolution:** Phase 3 was built on the public `main` archive at `c35a1d0` (`80f59b6` plus the four-file Phase 2 approval commit), which matches the user's description. The specification manifest verified. The committed `SNAPSHOT_MANIFEST.sha256` on `main` is also stale (KI-17).

## TE-042 - Phase 3 static checks only; tests NOT RUN (builder, 2026-12-11, D-043)
- **Run, passing:** `ruff check`, `ruff format --check`, `mypy` (53 files); frontend `tsc --noEmit`, ESLint, Prettier, `vite build` with placeholder values (policy present in `dist/_headers`, no inline script); a build with a secret-style key refused; `pip-audit` on both lock files and `npm audit --omit=dev`: no known vulnerabilities; `scripts/verify_phase0.py`.
- **NOT RUN:** all pytest and Vitest suites, database migrations against any database, Docker, GitHub Actions, any provider, any browser. **Every new test is unexecuted.**
- **Superseded by TE-043:** you then ran them.

## TE-043 - Phase 3 verification (user-reported, 2026-12-12)
Reported by you in the Phase 3 approval message; the builder did not observe or re-run it. No test counts were given, so none are recorded.
- **Local, Windows:** backend pytest with PostgreSQL on port 54329 (database tests ran, not skipped); frontend Vitest; type checks, lint and format; `verify_phase0.py` 20/20.
- **API refusals (local):** 401 for a request without a token and 401 for an invalid token. Your report wrote the codes as "UNAUTHORIZED"; the API's codes are `UNAUTHENTICATED` and `INVALID_TOKEN`, and the live smoke test asserts those exact codes (below).
- **Browser, local:** Google and GitHub sign-in, sign-out, cancel and suspension flows.
- **One test changed after delivery (commit `b0f3146`):** `test_an_unreachable_database_is_a_safe_503` now reads the log with `caplog` instead of `capsys`. The builder's `capsys` ordering assumption was wrong; the test's intent (the error is logged, the token is not) is unchanged. This is the only difference between the delivered ZIP and `b0f3146`.
- **Production setup:** least-privilege `cae_app` role created in Supabase; Render and GitHub `production` values set.
- **GitHub Actions:** CI passed, including **Backend with PostgreSQL**; the manual Deploy workflow succeeded, with migrations running before the API deploy.
- **Live:** `scripts/smoke_test.py` **16 passed, 16 checks** (includes `api_requires_authentication` and `api_rejects_an_invalid_token`); `/status` Ready with `auth_keys` and `database` ok; Google and GitHub sign-in work at `https://codeatlas.ahamedali.workers.dev`; **zero Content-Security-Policy errors** in the browser console on `/`, `/status` and `/account`.
- **Outcome:** Phase 3 approved (D-045). Closes KI-08.

## Not run
- **Corrected smoke test against the live deployment (all 13 checks): not run.** This is the pending Phase 2 gate evidence. Command and expectations: `setup/PHASE_2_VERIFICATION.md` section E.
- **Builder side (no capability here):** Docker, Render, Cloudflare and GitHub Actions executions (your reports above are the only evidence of them), live HTTP to the deployed hosts, a real browser, Windows. Remaining steps for you: `setup/PHASE_2_VERIFICATION.md` (browser confirmation of the demo-tier notice and Build line, rollback rehearsal F).
- **Proxy-chain procedure** against a real deployment: not run (ADR-0011, KI-09).
- Neo4j, Supabase, Redis, xAI: no such code or accounts exist yet.

## TE-044 - Phase 4 start: snapshot and baseline verification (builder, 2026-12-13)
- **Snapshot:** `codebase-archaeology-engine_phase3_approved.zip`, SHA-256 `49ec70daf76c6e83fc5b8b6d63da2dc11f6299ca688f96a26ce5c0703f3d6b67`: all 186 files matched `SNAPSHOT_MANIFEST.sha256`; no unsafe paths, symlinks or `.git`.
- **Cross-check:** a read-only download of the public repository showed the ZIP equal to `main`, differing from `b0f3146` only in documentation and the manifest.
- **Static baseline before any change:** `verify_phase0.py` 20/20; ruff check, ruff format check and mypy (53 files) clean.
- Closes KI-17.

## TE-045 - Phase 4 builder checks; tests NOT RUN (builder, 2026-12-14, D-043)
- **Run, passing:** `ruff check`, `ruff format --check`, `mypy` (strict, 67 source files); `verify_phase0.py`; `snapshot.py verify` on the delivered folder.
- **Run, passing (permitted by D-047), PostgreSQL 16.x, throwaway cluster, UTF-8, with a `cae_app` role present so the grant block executed:** `alembic upgrade head` from empty; `alembic check` (no drift); `downgrade base`; `upgrade 0001`, one `users` row inserted by hand, `upgrade head`, `check`; `downgrade 0001` and `upgrade head`.
- A first attempt failed because the builder had created the cluster with `SQL_ASCII` encoding; it was recreated as UTF-8. No code change.
- **Also:** two ledger queries were compiled to SQL (no database) to confirm `FOR NO KEY UPDATE` and the refund subquery.
- **NOT RUN:** every test suite (backend and frontend), `sql/runtime_role.sql`, the use cases against a database, Python 3.13, PostgreSQL 17, Docker, CI, the Deploy workflow, anything live. Frontend code is unchanged and its checks were not run.

## TE-046 - Phase 5 starting state (builder, 2026-12-15)
- `codebase-archaeology-engine_phase4.zip` (SHA-256 `04d1d7b7...cabe4d`) verified against its `SNAPSHOT_MANIFEST.sha256`: `scripts/snapshot.py verify` PASS and `sha256sum -c` 205 of 205; no `.git`, no `.env`. The nine specification documents and `docs/09` in the ZIP are identical to Project Knowledge; the Phase 5 handoff is identical to the copy you attached.
- Your Phase 4 verification, as reported (D-049): ruff and format clean, mypy clean, backend 387 passed / 1 skipped, frontend 56/56, `verify_phase0.py` 20/20, migration to `0002` with 13 tables, CI green including PostgreSQL 17, Deploy with migration, live smoke test 16/16, Supabase read-only checks. The builder did not run any of these.

## TE-047 - Phase 5 builder checks and manual smoke runs; tests NOT RUN (builder, 2026-12-17, D-043, D-055)
- **Run, passing:** `ruff check`, `ruff format --check`, `mypy` (strict, 104 source files); frontend `typecheck`, `lint`, `format:check`, `build`; `verify_phase0.py` 20/20; `pip-audit` of the new lock (no known vulnerabilities); YAML parse of `compose.yaml` and the CI workflow.
- **Run, passing (permitted by D-055), throwaway PostgreSQL 16 and Redis 8 in the sandbox:** `alembic upgrade head` (to `0003`), `check` (no drift), `downgrade 0002`, `upgrade`, `downgrade base`, `upgrade` on a clean database; `sql/worker_role.sql` run on a database whose tables already exist (the role can select, can update `jobs.state`, can delete runs, cannot delete the ledger).
- **Manual smoke, separate roles (`cae_app` for the API side, `cae_worker` for the worker), real RQ worker in forking mode on Linux:** a rehearsal run completes; a transient failure retried twice with backoff, then failed and refunded as `platform_failure`; a running job cancelled (refunded before parsing); a worker killed with SIGKILL mid-job, the lease expiring, a new worker recovering the attempt (`WORKER_LOST`) and finishing the cancel; a worker sent SIGTERM handing its job back (attempt `abandoned`, `WORKER_SHUTDOWN`, not counted) and a second worker taking it; the supervisor settling a cancel requested while no worker held the job; the cleanup executor deleting a hidden run (Postgres and Redis steps done, Neo4j and workspace pending as designed); the HTTP endpoints (401, 400, 404 for another account, 429 `ACTIVE_RUN_LIMIT`, idempotent replay, cancel twice, usage, delete while busy, submission off) via the Flask test client with the test identity provider.
- **Found and fixed during the smoke runs:** background processes do not survive between sandbox calls (a tooling matter, not a product defect); a workspace cleanup step would have stayed pending in production for lack of a configured root (a default root was added).
- **NOT RUN (yours):** every automated test suite, backend and frontend (including the new `test_job_lifecycle`, `test_job_runner`, `test_dispatch`, `test_cleanup_executor`, `test_admission`, `test_api_analyses`, `test_queue_redis`, `test_worker_process`, `test_worker_role`, `test_phase5_config_and_guards`, `test_readiness_advisory`, and the frontend tests); anything on Windows, Python 3.13, PostgreSQL 17, Docker, CI, the Deploy workflow, anything live; a native Windows worker (`SimpleWorker`); the Docker worker.

## TE-048 - Phase 5 verification round 1 and the fixes (you, then the builder, 2026-12-18 and 2026-12-19)
- **Your run (Windows 11, Python 3.13.7, Node 22.19.0, Docker PostgreSQL 17, Redis on 63790):** `dev.py setup`, `doctor`, `db`, `redis`, `migrate` (to `0003`) passed; ruff, format, mypy clean; `verify_phase0.py` 20/20; frontend typecheck, lint, format and build passed; **backend 14 failed, 517 passed, 3 skipped, 2 errors; frontend 1 failed, 69 passed.**
- **Six causes, all in code or tests written this phase, none in the design:**
  1. `latest_jobs_by_run` used the deprecated `.distinct(column)` form; under the test configuration (`filterwarnings = error`) every call raised, which broke `GET /analyses` and `GET /analyses/{id}` (HTTP 500) and ten tests that read runs. **Fixed:** `select(Job).ext(distinct_on(Job.run_id))`; the statement compiles to `SELECT DISTINCT ON (app.jobs.run_id)`.
  2. My test assumed retrying an *active* analysis answers 409. The Phase 4 rule is that an active one is returned (`already_active`, 202). **Fixed the test** (now two tests: active returns 202 `already_active`; a completed one answers 409 `RETRY_NOT_ALLOWED`).
  3. `sql/runtime_role.sql` lacked the four `jobs` column grants that migration `0003` gives the API role, and a Phase 4 test still listed `update app.jobs set state` as forbidden (it is now allowed by design, KI-32). **Fixed:** the script has the grant; the forbidden list now holds `stage` and `finished_at`.
  4. The render guard test looked for lines starting `type:`, but YAML list items start `- type:`. **Fixed the test.**
  5. Three tests built an app from an already-finished generator, so the connection pool was closed and then silently reopened and never closed (psycopg `ResourceWarning`, reported later at an unrelated test). **Fixed:** a `make_app` fixture closes every app, including its Redis client, after the test.
  6. The frontend hook test signed nobody in, so the hook correctly refused to call the API. **Fixed:** the test now uses a signed-in test gateway.
- **Builder's checks after the fixes:** ruff, format, mypy clean; frontend typecheck, lint, format, build pass; the HTTP scenarios that failed (get, list, retry active, retry completed, delete busy, delete finished, get deleted) re-run with `python -W error` on a fresh PostgreSQL 16 and all answer as designed. **NOT RUN (yours):** all pytest and vitest suites again, on Windows.
- **Why my smoke runs did not catch cause 1:** they ran with warnings as warnings. The test suite makes them errors. Ad-hoc smoke runs now use `python -W error` (recorded in the Phase 6 handoff).

## TE-049 - Phase 5 verification and approval (you, reported 2026-12-22)
- Snapshot `codebase-archaeology-engine_phase5_r2.zip`; no local code fixes after `r2`.
- Windows 11: backend 535 passed, 3 skipped (POSIX/Gunicorn), including queue and worker tests against local PostgreSQL and Redis; frontend 70 passed; ruff, mypy, `verify_phase0.py` 20/20.
- Five live local rehearsals passed (success; transient retry ending in a platform-failure refund; permanent failure without refund; cancel before parsing with refund; cancel after parsing without). Force-killed worker: recovered on restart.
- Docker Linux worker (`mode=fork`): full rehearsal; `docker stop` released the hanging job to `queued`, `attempt=0/3`, finished after restart.
- Native Windows: Ctrl+C did not interrupt a hanging rehearsal job (KI-36).
- `main` pushed; CI and manual Deploy green with live smoke checks. Supabase: `alembic_version` 0003, `jobs.not_before` present, `cae_app` has the four `UPDATE` column grants.

## TE-050 - Phase 6 starting state (builder, 2026-12-22)
- ZIP SHA-256 `374d734d557ce827aec4eaa7f092cc6a1324e5afe70c033aaf36f8ac9371b71a`; manifest verify PASS (253 of 253), also with `sha256sum -c`; snapshot id `7ff4d1a8bd9383d8ee75f5bfadcd84df85468ca421a741fed5401501fcabd532`.
- Project Knowledge documents 01 to 09 and the uploaded handoff are identical to the snapshot (line endings ignored).
- Public `main` (codeload tarball) has no added, modified or removed file against the manifest.
- Manual smoke runs on throwaway PostgreSQL 16 (UTF-8) and Redis, `python -m app.workers --simple`, hanging rehearsal, SIGINT: job released in about 1 s. Worker exit took about 1 s in some runs and more than 45 s in others; a stack dump shows the main thread joining the RQ pub/sub thread (KI-35). Idle-after-claim worker RSS about 93 MB.
- A first run of the script failed because the builder created the cluster with SQL_ASCII encoding; a script error, not a product defect.
- **NOT RUN:** all automated test suites, linters and builds; Windows; Docker.

## TE-051 - Phase 6 builder checks (builder, 2026-12-23)
- `ruff check`, `ruff format --check`, `mypy` (Linux and `--platform win32`): pass, 124 files. `pytest --collect-only`: 627 tests collected.
- Frontend: `prettier --check`, `tsc`, `eslint`, `vite build`: pass. `verify_phase0.py`: 20 of 20.
- Manual smoke runs, throwaway PostgreSQL 16 and Redis, git against local fixture repositories: `0004` upgrade, `alembic check`, downgrade and re-upgrade; acquisition by default branch with every fixture entry classified; disk limit, missing repository and revision, too many files; cancel during a stand-in long git command (stopped in 4 s, requested at 3 s, no process or file left); sweeper; connect flow, picker, state reuse, open-state limit and disconnect over HTTP with GitHub replaced by a stand-in; five worker stops.
- **NOT RUN:** every automated test suite; anything against real GitHub; Windows; Docker (including the new image and the 512 MB measurement); a browser; CI; deployment.

## TE-052 - Phase 6 verification and approval (you, reported 2026-12-24)
- Windows 11, local, no paid service. `verify_phase0.py` 20/20; frontend 75 passed, typecheck, lint, build.
- Three test-file regressions from the builder's Phase 6 snapshot, patched by you before approval: `test_github_client.py` (the `slug` argument was inside a `# noqa` comment) and `test_migrations.py` (two tables missing from `EXPECTED_TABLES`).
- CI: all 9 jobs passed after the patch; the PostgreSQL and Redis job: 627 passed, 0 failed.
- Real GitHub: public default branch and pinned tag (pallets/click, 8.1.7) with 40-character commit and 100-commit history; four refusals; App connect, private acquisition, uninstall revoked access; submodule excluded; 200 MB cap (torvalds/linux, django/django); cancel mid-copy (scikit-learn); deletion; `cae-workspaces` empty afterwards.
- Worker stop: native Windows printed the stop message on the first Ctrl+C and exited on the second (a single press was not timed out). Docker worker stopped on one Ctrl+C.
- Docker worker capped at 512 MB, acquiring numpy/numpy (about 185.6 MB): peak cgroup memory 148.0 MiB (28.9%), resting `docker stats` 92 MiB, not OOM-killed, workspace empty.
- Deploy (reported with the plan approval, 2026-12-24): succeeded on free tiers from the green Phase 6 commit, API on Render and frontend on Cloudflare; no worker deployed. Your message said "Cloudflare Pages"; this project deploys as a Workers Static Assets site (D-030), so it is recorded as that.

## TE-053 - Phase 7 starting state (builder, 2026-12-24)
- ZIP SHA-256 `6e81434a1a442bdc53a90181614eef8c42ae601be28025db6519c21d9537e75f`, equal to the supplied checksum file; no unsafe paths, symlinks or `.git`.
- `snapshot.py verify` PASS (296 of 296). Raw bytes differ only by CRLF line endings in the two patched test files.
- Project Knowledge documents 01 to 09 equal the snapshot (line endings ignored); `spec/SPEC_MANIFEST.sha256` OK; the uploaded handoff equals the repository copy. `verify_phase0.py` 20/20.
- Found: five files under `.github/modernize/` (VS Code Java-modernisation extension hooks, ignored by their own nested `.gitignore`) are in the ZIP and manifest; one holds a local user path (KI-45). `dev.py` overrides `CAE_REDIS_URL` from `.env` with its default (KI-44). `CAPABILITY_COVERAGE.md` still says nothing is implemented.
- Parser research in a throwaway environment, outside the repository: `tree-sitter` 0.27.0 with grammars python 0.25.0, javascript 0.25.0, typescript 0.23.2, java 0.23.5, cpp 0.23.4 (MIT; Windows and Linux wheels). numpy 16.8 MB of source parsed in 5.8 s at 50 MB peak RSS. A 1 MB input of repeated `a<` drove C++ to 3.1 GB and TypeScript to 1.2 GB; under a memory limit the process dies and cannot catch it.
- **NOT RUN:** every automated test suite; Windows; Docker; deployment.

## TE-054 - Phase 7 builder checks (2026-12-24 to 25, Linux sandbox, Python 3.12.3, PostgreSQL 16, Redis 7)
- Test files added or changed (D-060): `test_engine_extraction.py`, `test_engine_results.py`, `test_parser_process.py`, `test_analysis_job.py`, `test_dev_script.py`, `test_acquisition.py`, `test_migrations.py`, `test_worker_role.py`, `test_runtime_role.py`; together 136 passed on the finished code.
- `alembic upgrade head`, `check` (no drift), `downgrade 0004`, `upgrade head`: succeeded on a throwaway database.
- `ruff check`, `ruff format --check`, `mypy` (Linux and `--platform win32`): clean.
- Frontend: `format:check`, `lint`, `typecheck`, `build` passed.
- **Outside the permission, recorded:** `npm run check` was run and included the whole frontend suite (76 passed); `test_module_boundaries.py`, unchanged, was included in two backend runs (passed).
- Smoke, real `python -m app.workers` (forking) cloning from GitHub: click 3.5 s, petclinic 2.5 s, express 2.1 s, numpy 15.1 s, fmt 5.3 s, zod 5.0 s; none failed; parser memory cap reported as enforced. Highest summed RSS of worker, parser and git 242 MB (counts shared pages more than once; not a cgroup figure). Three large runs: 45,261 symbols in 20.5 MB with indexes, 13,214 imports in 4.3 MB, 6,000 excerpts in 4.0 MB. Deleting the numpy run: 1.1 s.
- Found and fixed during these checks: memory held between files made a later legitimate file fail (retry in a fresh child); C function-pointer fields listed as methods (test added).
- Hostile inputs: repeated `a<` at 128 KB and 1 MB (C++) and 1 MB (TypeScript) stopped by the limit; the next file parsed.
- **NOT RUN:** the full backend suite; anything on Windows (including the Job Object limit and `dev.py` there); Docker image, Compose and the 512 MB container; a browser; CI; deployment and migration `0005` on Supabase.

## TE-055 - Phase 7 local verification (you, Windows 11, reported 2026-12-25)
- ZIP SHA-256 matched; `snapshot.py verify` 320/320; `dev.py setup` installed the parsers; Redis on 16379 without an override.
- `ruff`, format, `mypy`, `verify_phase0.py` 20/20; frontend typecheck, lint, build, 76 tests. Backend: **709 passed, 4 skipped, 2 failed** (`test_github_connections.py`, `test_inventory.py`: builder's stale assertions).
- `test_parser_process.py`: 6/6, no runaway memory.
- Migration to `0005`; click (179 files, 2,107 symbols, 11 s), spring-petclinic (134, 245, 5.4 s), numpy (849 / 223 partly, 33,896 declarations, 10,925 imports, 54 s), fmt; spot checks matched; no memory-limit warnings; a private repository worked.
- Cancel mid-parse and deletion clean. **One Ctrl+C did not stop the native worker within 60 s** (KI-36).
- Docker worker at 512 MB: numpy completed, peak about 219 MiB, settled 76.7 MiB.
- Not done, by your choice: commit, push, deploy.

## TE-056 - Phase 7.5 starting state (builder, 2026-12-25)
- Uploaded ZIP SHA-256 `83559506df1bbf693093eb066e18ee2d34ce10a9666f885ed61a793947601da7`, equal to the delivered one; no unsafe paths, links, `.git` or secret files; `snapshot.py verify` 320/320.
- Both reported failures confirmed in the source. Found: the Phase 7 redaction missed unquoted secrets (`password: x`, `ENV K=v`, `export K=v`, bearer tokens, `#define`).

## TE-057 - Phase 7.5 builder checks (2026-12-25, Linux, Python 3.12.3, PostgreSQL 16, Redis 7)
- Backend test files added or changed, and unchanged ones covering changed code (D-061): 517 passed, 0 failed, on the finished code (27 files in two runs).
- `alembic upgrade head`, `check` (no drift), `downgrade 0005`, `upgrade head`: succeeded on a throwaway database.
- `ruff check`, `ruff format --check`, `mypy` (Linux and `--platform win32`): clean.
- Frontend: format, lint, typecheck, build clean; `vitest` on `features/repositories` and `lib/api`: 29 passed.
- Smoke, real worker with `CAE_WORKER_IDLE_WAIT_SECONDS=5`, cloning from GitHub: redis 12.5 s, curl 9.8 s, acme.sh 3.8 s, nvm 1.6 s; none failed; one SIGINT stopped the idle worker in 1.2 s. Highest summed RSS 228 MB (not a cgroup figure).
- Found and fixed during these checks: one-line `class A {};` not recognised as C++; the new excerpt route lacked `@require_account` (it failed closed with a 500); C bitfield macros listed as methods; shell expansions, variable URL passwords and keyword `"token"` values redacted needlessly.
- **NOT RUN:** the full backend and frontend suites; anything on Windows, including the Ctrl+C fix; Docker; a browser; CI; deployment; migrations `0005` and `0006` on Supabase.

## TE-058 - Phases 7 and 7.5 verification (you, Windows 11, reported 2026-12-27)
- Snapshot SHA-256 matched; `snapshot.py verify` 327/327. `dev.py setup` installed `tree-sitter-c` 0.24.2 and `tree-sitter-bash` 0.25.1; `dev.py migrate` reached `0006`.
- Backend `ruff check`, `ruff format --check`, `mypy` (151 files) passed; `pytest` 784 passed, 4 skipped (Windows), 0 failed. Frontend typecheck, lint, format, build passed; `vitest` 77/77 (10 files). `verify_phase0.py` 20/20.
- `curl/curl` `e31d22f8650c2d7673f1db78aa1f404f8bdbd133`: completed; 4,801 entries, 4,799 analysed; 918 complete / 306 partly parsed; 11,056 declarations; 4,998 imports; 2,000 excerpts (5 redacted); 482 of 999 configuration and document files kept (12 redacted).
- `acmesh-official/acme.sh` `f5e0d74f8472e1088ee9c9b116da1e1ef609fe75`: completed; 358 entries, 357 analysed; 309 shell files (300 complete / 9 partly); 1,822 functions; 17 unresolved imports; 1,822 excerpts (20 redacted); 46 of 46 documents kept (1 redacted).
- `redis/redis`: refused for exceeding the 200 MB repository limit, as expected.
- Ctrl+C (KI-36): idle worker exited at once; mid-parse on `numpy/numpy` exited at once, the run returned to the queue and completed after restart.
- Docker worker limited to 512 MB: `numpy/numpy` completed, no out-of-memory; peak 224.3 MiB (43.81%).
- Committed and pushed; CI green; manual Deploy applied `0005` and `0006` to Supabase, deployed API and frontend; live smoke test passed; production submission still off.

## TE-059 - Phase 8 starting state (builder, 2026-12-27, Linux sandbox)
- `snapshot.py verify`: PASS, 327 of 327. `sha256sum -c` differs for one file only, `backend/tests/test_github_client.py`, which has CRLF endings in the ZIP (the manifest hashes text with LF); its LF form matches.
- `docs/spec/SPEC_MANIFEST.sha256`: all OK. The attached handoff and the Project Knowledge copies of documents 01 to 09 match the snapshot, ignoring line endings.
- ZIP SHA-256 as received: `3b7141b155722df1087e01181b466392d36ab7c8502bcf00053b5ef80f0daa60`.
- Sandbox: PostgreSQL 16 and Redis 7 are installable; no Docker; `dist.neo4j.org` is not reachable and no Neo4j server package was found, so Neo4j cannot run here (SI-17).
- No application tests run: no code has changed.

## TE-060 - Phase 8 builder checks (builder, 2026-12-27, Linux sandbox: Python 3.12.3, PostgreSQL 16, Redis 7, Node 22.24.0)
- `ruff check`, `ruff format --check` passed; `mypy` no issues in 167 files.
- Backend tests covering changed code: 44 of 50 test files, in two batches because of the 5-minute command limit: 432 passed + 15 skipped, and 266 passed + 23 skipped; then `test_github_client.py` 12 passed after its line-ending fix. Test files edited after the batches (lint fixes) were rerun: 101 passed, 38 skipped. **The 38 skips are the real-Neo4j variants.** The first attempt at one batch failed with duplicate-table errors because a command that had just timed out was still migrating the same database; the clean rerun passed.
- Not run (unchanged code): `test_engine_extraction`, `test_git_client`, `test_inventory`, `test_jwks`, `test_parser_process`, `test_tokens`.
- The suite collects 878 tests (788 before Phase 8).
- Frontend: `typecheck`, `lint`, `format:check`, `vitest` 79/79 (10 files), `build` passed.
- Cypher: all 28 statements passed the syntax and semantic check of `@neo4j-cypher/language-support` 2.0.0-next.6 (used outside the repository); two broken control queries were reported. This is not execution.
- Real processes: worker on PostgreSQL and Redis with `CAE_NEO4J_URI` pointing at a closed port: the run reached `core_completed`, one quota reservation, the graph job failed after 3 attempts with `GRAPH_UNAVAILABLE`, projection `failed`, no traceback. `app.workers.graph setup` against it exited 1 with its explanation.
- NOT RUN: any real Neo4j, Docker/Compose, GitHub Actions, Windows, a browser, Aura (KI-56).

## TE-061 - Phase 8 verification (you, Windows 11, reported 2026-12-28)
- `dev.py setup`, `db`, `redis`, `migrate` (to `0007`) and `graph` (`neo4j:5.26.35-community`, constraints and indexes) succeeded.
- `dev.py check` with local PostgreSQL, Redis and Neo4j: ruff, format (168 files), mypy (167 files) passed; backend **874 passed, 4 skipped** (Windows-only skips; no graph test skipped); frontend typecheck, lint, format, 79 tests, build passed; `verify_phase0.py` 20/20.
- Real repositories: 14 projections verified after backfill; `numpy/numpy` built 42,180 nodes and 43,372 edges in about 4 to 5 s; nodes hold only `analysis_id`, `id`, `kind`; overview and expand endpoints checked.
- Neo4j stopped: run completed, graph failed cleanly, one charge, rebuilt after restart. Volume wiped: graphs recovered. Deletion: 0 nodes left. Unconfigured: `503 GRAPH_UNAVAILABLE` (`not_configured`), built after restoring the address.
- CI passed with real Neo4j and 0 skipped graph tests. Deploy applied `0007` (no Neo4j variables); live smoke passed after re-running the smoke job: an edge propagation delay on the new `/assets/index-*.js` (KI-62).

## TE-062 - Phase 9 starting state (builder, 2026-12-28, Linux sandbox, Node 22.24.0)
- ZIP SHA-256 `64832407525ecdf287a7deebb645a777a639b608cb15f582110e61d73b5e6511`; 348 files match `SNAPSHOT_MANIFEST.sha256` by `sha256sum -c` and `scripts/snapshot.py verify`; no missing, changed or extra file; no `.git`, `.env` or symlink. Manifest SHA-256 `4a92ab02fe7e5798cb7d95c5007cb11b73d5f6974269f2e53176e228d3f2aaa3`.
- The nine specification files and Document 09 match the Project Knowledge copies; the uploaded handoff matches the one in the ZIP.
- Frontend: typecheck, lint, format check and build passed. One 506.54 kB script (147.34 kB gzip), over Vite's 500 kB warning.
- NOT RUN: all tests (no code changed), backend checks, Docker, a browser.

## TE-063 - Phase 9 implementation (builder, 2026-12-28, Linux sandbox; Python 3.12.3, PostgreSQL 16.16, Redis 7, Node 22.24.0)
- Backend: ruff, format and mypy (168 files) clean. New and affected test files: **295 passed, 32 skipped** (every skip is a graph test needing Neo4j). 901 tests are collected; the full suite was not run.
- Frontend: typecheck, lint, format check, **96 tests passed**, build passed with no size warning (entry script 481.03 kB, 142.06 kB gzip; it contains the API address).
- Folder listing on a seeded run of 20,000 files: root 25 ms, subfolders 8 to 15 ms.
- Real stack: API and worker analysed `pallets/click` (234 files; code not executed). Screenshots at 1440, 768 and 390 px; no horizontal overflow; keyboard order followed the page. Sign-in was replaced by a local signing key and a scratch entry script outside the repository.
- NOT RUN: the full backend suite, Neo4j tests, Windows, Docker, CI, Deploy, live smoke, real sign-in, a private repository, a built graph in a browser, screen readers.
