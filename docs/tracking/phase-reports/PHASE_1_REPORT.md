# Phase 1 report - Local skeleton and reproducibility

Format: Document 08 section 11. Date: 2026-12-03. Phase 1 was authorised by you on 2026-12-03 (D-026). **Phase 2 has not been started.**

## Phase and status
- **Phase 1 - Local skeleton and reproducibility. Status: IMPLEMENTED; awaiting your verification and approval.** *(Status update 2026-12-07: approved by you on 2026-12-04 after your own verification, D-035. The text below is the report as delivered on 2026-12-03.)* Not "complete": the gate requires you to verify on Windows 11, which has not happened.
- **Requirements touched (traceability rows updated to IN PROGRESS, never beyond the Phase 1 part):** FR-21 (error envelope foundation), NFR-01, NFR-02, NFR-08 (API entry only), NFR-09, NFR-10, NFR-11, NFR-12, NFR-13 (groundwork), NFR-14 (tokens).
- **Not in scope and not built:** authentication, database, Redis/RQ, Neo4j, deployment, AI, repository analysis.
- **Spec issues:** SI-03 resolved (ADR-0007); SI-16 partly resolved; SI-17 partly answered.

## Implementation
**Backend (`backend/`).** `create_app(settings)` application factory; `Settings` (pydantic-settings, `CAE_*`, validated, immutable); `/api/v1/health` (liveness) and `/api/v1/ready` (readiness via a registry; no checks yet so it is vacuously ready); error envelope `{error:{code,message,details,correlation_id}}` for HTTP errors, `ApiError` and unexpected exceptions (stable code map independent of the Python version); `X-Correlation-ID` accepted only if 8-64 safe characters, otherwise replaced; one structured access-log line per request without query string, headers or body; `nosniff`; request-size limit (413). Hand-maintained `openapi/openapi.json` with a parity test. Boundary test enforces the layering in `docs/MODULE_MAP.md`.

**Frontend (`frontend/`).** Vite 8 + React 19 + TypeScript 6 strict; Tailwind 4 with Design Constitution tokens (defaults cleared); React Router; TanStack Query; shell with skip link and landmarks; Home, System status (live health and readiness, error and correlation-ID display, "Check again"), Not found. A single API client (`lib/api`) turns every failure into `ApiError` (network, timeout, gateway down, unreadable body, envelope), treats 503 from `/ready` as data, and validates response shapes at runtime.

**Tooling.** `scripts/dev.py` (doctor, setup, api, web, check; stdlib only; Windows-safe). Locked dependencies (`uv pip compile --universal`). Docker: `backend/Dockerfile` (unprivileged user, gunicorn, health check), `compose.yaml` (API only), `.dockerignore`. CI: `.github/workflows/ci.yml` (backend on Ubuntu 3.12/3.13 and Windows 3.13; frontend on Ubuntu and Windows; API container health check; repository scripts).

**Decisions.** D-026 to D-028; ADR-0007 (no component/icon library, tokens), ADR-0008 (toolchain and pins), ADR-0009 (local run model, Docker scope, env files).

**Governed change to an existing tool (D-028).** `scripts/verify_phase0.py` now ignores installed-dependency/build directories (it previously failed in any tree with `node_modules`) and its scope guard allows code in `scripts/`, `backend/`, `frontend/`. Nothing else in it changed; it still reports 20 passed, 0 failed, 0 warnings.

## Concepts learned
- **Application factory and configuration.** `create_app(settings)` builds an app from an explicit settings object instead of a module-level global, so tests create isolated apps (`Settings(env="test")`) and processes (flask, gunicorn) share one entry (`app.wsgi`). Settings are read once, validated at startup (a bad `CAE_LOG_LEVEL` fails immediately, not at first use) and immutable. Trade-off: slightly more wiring than a global `app`, in exchange for testability and no hidden state.
- **Layering and dependency direction.** `config` and `observability` know nothing about Flask or `api`; `api` may use both; only the factory composes everything. A test reads imports to enforce this, so the rule survives refactors. Alternative: an import-linter dependency (more tooling for the same guarantee at this size).
- **Request lifecycle, middleware, error handling.** Flask runs `before_request` -> route -> error handlers -> `after_request` -> `teardown`. Correlation ID is created first, stored in `g` and a ContextVar (so log lines anywhere carry it), echoed last. All errors funnel into one envelope; unexpected exceptions return a fixed safe message while the traceback goes only to the log. Why: clients and the UI can rely on one shape, and internals never leak (NFR-05).
- **Health versus readiness.** Health: "is the process alive?" (a failing health check makes an orchestrator restart it). Readiness: "can it serve useful work?" (a failing check removes it from traffic without a restart). They must not be merged, or a database blip would restart healthy processes.
- **Dependency injection at small scale.** Settings and the readiness registry are attached to the app and read through typed accessors; later phases register database/Redis/Neo4j checks without touching the health route.
- **Client/server boundary.** The browser only talks to `/api/v1`; in development Vite proxies it, so one origin and no CORS. Only `lib/api` calls `fetch`. Server data lives in TanStack Query's cache (not global state), and response shapes are validated at runtime because TypeScript types vanish at the network boundary.
- **Reproducible installs.** Ranges in `*.in`, exact versions in lock files, `npm ci`, `engine-strict`; a universal lock carries OS markers so Windows and Linux get the right packages.

**Short exercise (10 minutes).** (1) In `backend/app/api/v1/health.py` register a failing check in a Python shell: `get_readiness().register("demo", lambda: False)` inside `app.app_context()` and call `/api/v1/ready` with the test client: observe 503 while `/health` stays 200. (2) Send `X-Correlation-ID: short` and then `X-Correlation-ID: my-trace-12345` to any endpoint and compare the response header. (3) Add `from flask import request` to `app/config/settings.py` and run `pytest`: the boundary test names the violation.

## Verification evidence
| Check | Command | Result |
|---|---|---|
| Snapshot and Phase 0 baseline | `sha256sum`, `snapshot.py verify`, `verify_phase0.py` | PASS, 20/0/0 (TE-013) |
| Backend lint, format, types, tests | ruff check, ruff format --check, mypy, pytest | clean; **31 passed** (TE-014) |
| Frontend types, lint, format, tests, build, audit | `npm run typecheck`, `lint`, `format:check`, `test`, `build`, `npm audit` | clean; **22 passed**; build OK; 0 vulnerabilities (TE-015) |
| Clean-copy install and full check | `dev.py setup`, `dev.py check` | exit 0 (TE-016) |
| Runtime smoke | Flask + Vite + gunicorn + curl | OK (TE-017) |
| CI workflow syntax | PyYAML, actionlint | clean (TE-019) |
| Verifier after governed change | `verify_phase0.py` | 20/0/0 (TE-020) |

**NOT RUN:** anything on Windows; Python 3.13; Docker build/run (TE-018); GitHub Actions execution (TE-019); browser rendering and visual review; screen reader and manual keyboard checks. `docker info` after Docker Desktop started was not re-run by anyone.

**Baseline comparison caveat.** The approved Phase 0 ZIP was not supplied, so I could not list exactly which files differ from it; your README correction is present and the 44-file count and all checks match (TE-013).

## User verification instructions
Follow `docs/setup/PHASE_1_VERIFICATION.md` (steps 0 to 6, expected outputs, troubleshooting). Summary: extract the ZIP into a fresh folder, `python scripts/snapshot.py verify`, `python scripts/dev.py doctor`, `setup`, `check`, then run `api` and `web`, open <http://127.0.0.1:5173/status>, stop and restart the API, optionally `docker compose up --build`, and after pushing, check the Actions tab.

## Risks and limitations
- Windows, Python 3.13, Docker and CI are unverified until you run them (KI-04, KI-06).
- ESLint 9 is end-of-support per ESLint's notice; TypeScript and jsdom lag the newest versions for stated reasons (KI-01, KI-02, ADR-0008).
- Frontend API types are hand-written, checked only at operation level (KI-03).
- No CORS or production origins are configured; that is Phase 2 (ADR-0009).
- Readiness has no checks yet, so `Ready` currently means only "the process started with valid settings".
- No dark mode; fonts are system fonts (delegated; revisit after you have seen the UI).
- Security: no secrets exist; `npm audit` clean; Python dependencies were not scanned (no `pip-audit` run) - scheduled in Phase 13 or sooner if you wish.

## Files changed since the previous snapshot (`codebase-archaeology-engine_snapshot_20261203.zip`)
**Created (70):**

- `.dockerignore`
- `.env.example`
- `.github/workflows/ci.yml`
- `backend/Dockerfile`
- `backend/app/__init__.py`
- `backend/app/api/__init__.py`
- `backend/app/api/context.py`
- `backend/app/api/errors.py`
- `backend/app/api/middleware.py`
- `backend/app/api/v1/__init__.py`
- `backend/app/api/v1/health.py`
- `backend/app/config/__init__.py`
- `backend/app/config/settings.py`
- `backend/app/observability/__init__.py`
- `backend/app/observability/context.py`
- `backend/app/observability/logging.py`
- `backend/app/observability/readiness.py`
- `backend/app/version.py`
- `backend/app/wsgi.py`
- `backend/openapi/openapi.json`
- `backend/pyproject.toml`
- `backend/requirements-dev.in`
- `backend/requirements-dev.txt`
- `backend/requirements.in`
- `backend/requirements.txt`
- `backend/tests/conftest.py`
- `backend/tests/test_config.py`
- `backend/tests/test_errors_and_correlation.py`
- `backend/tests/test_health_and_readiness.py`
- `backend/tests/test_logging.py`
- `backend/tests/test_module_boundaries.py`
- `backend/tests/test_openapi_contract.py`
- `compose.yaml`
- `docs/MODULE_MAP.md`
- `docs/adr/0007-component-library-and-icons.md`
- `docs/adr/0008-phase-1-toolchain-and-version-pins.md`
- `docs/adr/0009-local-run-docker-and-environment-files.md`
- `docs/setup/PHASE_1_VERIFICATION.md`
- `docs/tracking/phase-reports/PHASE_1_REPORT.md`
- `frontend/.env.example`
- `frontend/.npmrc`
- `frontend/.prettierignore`
- `frontend/.prettierrc.json`
- `frontend/eslint.config.js`
- `frontend/index.html`
- `frontend/package-lock.json`
- `frontend/package.json`
- `frontend/src/app/Shell.tsx`
- `frontend/src/app/queryClient.ts`
- `frontend/src/app/routes.test.tsx`
- `frontend/src/app/routes.tsx`
- `frontend/src/features/system/HomePage.tsx`
- `frontend/src/features/system/NotFoundPage.tsx`
- `frontend/src/features/system/StatusPage.test.tsx`
- `frontend/src/features/system/StatusPage.tsx`
- `frontend/src/lib/api/client.test.ts`
- `frontend/src/lib/api/client.ts`
- `frontend/src/lib/api/errors.ts`
- `frontend/src/lib/api/index.ts`
- `frontend/src/lib/api/operations.test.ts`
- `frontend/src/lib/api/operations.ts`
- `frontend/src/lib/api/types.ts`
- `frontend/src/main.tsx`
- `frontend/src/styles/index.css`
- `frontend/src/test/helpers.tsx`
- `frontend/src/test/setup.ts`
- `frontend/src/vite-env.d.ts`
- `frontend/tsconfig.json`
- `frontend/vite.config.ts`
- `scripts/dev.py`

**Modified (13):**

- `README.md`
- `docs/09_Project_Status_and_Continuity.md`
- `docs/DECISION_LOG.md`
- `docs/README.md`
- `docs/setup/LOCAL_ENVIRONMENT_PLAN.md`
- `docs/setup/PROVIDER_CHECKLIST.md`
- `docs/tracking/KNOWN_ISSUES.md`
- `docs/tracking/REQUIREMENTS_TRACEABILITY.md`
- `docs/tracking/ROADMAP_TRACKER.md`
- `docs/tracking/SPEC_AMENDMENTS.md`
- `docs/tracking/SPEC_ISSUES_REGISTER.md`
- `docs/tracking/TEST_EVIDENCE.md`
- `scripts/verify_phase0.py`

**Removed: none.**

## Suggested Git commit messages (you manage Git)
1. `feat(backend): add Flask application factory, settings, health/readiness, error envelope and structured logging`
2. `feat(frontend): add React/Vite/Tailwind shell, design tokens, routing and system status page`
3. `build: add dev runner, locked dependencies, API Dockerfile, Compose file and CI smoke workflow`
4. `chore(verify): let the documentation verifier ignore installed dependencies and allow Phase 1 code (D-028)`
5. `docs(p1): add module map, ADR-0007 to ADR-0009, Phase 1 report, verification guide and tracking updates`

## Documentation and continuity
Updated: Document 09, ROADMAP_TRACKER, REQUIREMENTS_TRACEABILITY, SPEC_ISSUES_REGISTER, SPEC_AMENDMENTS, DECISION_LOG, KNOWN_ISSUES, TEST_EVIDENCE, `setup/PROVIDER_CHECKLIST.md`, `setup/LOCAL_ENVIRONMENT_PLAN.md`, `docs/README.md`, README. New: MODULE_MAP, ADR-0007 to ADR-0009, PHASE_1_VERIFICATION, this report. Unchanged: CAPABILITY_COVERAGE (no analysis or AI capability was touched), CONVENTIONS, `docs/spec/`.

## Approval request
Please verify Phase 1 on your machine and approve it, or list what to fix. I will not start Phase 2 until you approve it in a later conversation.
