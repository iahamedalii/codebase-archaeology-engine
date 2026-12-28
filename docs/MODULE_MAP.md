# Module map (Phase 8)

Only modules that exist are listed. The first tables describe the Phase 4 base; later sections add to it.

## Backend (`backend/`)

| Path | Responsibility | May import |
|---|---|---|
| `app/__init__.py` | Application factory `create_app(settings)`: builds Settings, logging, middleware, error handlers, blueprints | everything below |
| `app/wsgi.py` | WSGI entry (`app.wsgi:app`) for `flask run` and gunicorn | `app` |
| `app/version.py` | The one version string | nothing |
| `app/config/` | `Settings` (pydantic-settings): typed, validated, immutable, `CAE_*` environment. The only code that reads the environment | nothing in `app`, no Flask |
| `app/observability/` | JSON/console log formatters, correlation-ID ContextVar, readiness registry | nothing in `app` except `version`, no Flask |
| `app/auth/` | Verifies Supabase access tokens: `tokens.py`, `jwks.py` (cached public keys), `identity.py` | nothing in `app`, no Flask |
| `app/persistence/` | SQLAlchemy engine and sessions; `models.py` (every table, schema `app`); queries in `users.py` (with the account lock), `analyses.py`, `ledger.py`, `cleanup.py` | nothing in `app`, no Flask |
| `app/application/` | Use cases: `accounts.py`, `ownership.py`, `analyses.py` (submit, retry, read), `quota.py` (spend and refund), `deletion.py`; `errors.py`, `store.py`. Not yet reachable over HTTP | `auth`, `persistence`, `observability` |
| `app/api/auth.py` | `@require_account`: bearer token to account | `api`, `application`, `auth` |
| `migrations/`, `alembic.ini`, `sql/` | Schema migrations (release step) and the runtime database role | `config`, `persistence` |
| `app/api/context.py` | Typed accessors for objects attached to the Flask app | `config`, `observability`, `auth`, `application` |
| `app/api/errors.py` | Error envelope, `ApiError`, handlers for HTTP and unexpected errors | `observability` |
| `app/api/middleware.py` | Correlation ID in/out, access log, `nosniff`; optional temporary forwarded-header diagnostics | `api.context`, `observability` |
| `app/api/cors.py` | Exact-origin CORS and preflight (ADR-0011); a no-op when no origins are configured | `api.context`, `api.errors` |
| `app/api/v1/` | Blueprint mounted at `/api/v1`; `health.py` has `/health` and `/ready`; `users.py` has `/users/me` | `api`, `config`, `observability` |
| `openapi/openapi.json` | Hand-maintained API contract (health with `commit`, ready, error envelope, CORS note) | n/a |
| `gunicorn.conf.py` | Container server settings: binds `$PORT`, worker count, maps `RENDER_GIT_COMMIT` to `CAE_BUILD_COMMIT` (the one place that reads platform variables), disables the unused control socket (D-038) | n/a (not part of `app`) |
| `tests/` | pytest; `test_module_boundaries.py` enforces the "may import" column above | n/a |

The import rules are enforced by a test that reads source files; a violation fails the build.

### Request lifecycle

1. `before_request` accepts a safe `X-Correlation-ID` or creates one, stores it in `g` and a ContextVar.
2. The route runs (thin handler; no business logic yet).
3. Any `ApiError`, `HTTPException` (404, 405, 413 ...) or unexpected exception becomes the envelope `{"error": {code, message, details, correlation_id}}`; tracebacks go to the log only.
4. `after_request` echoes the correlation ID, sets `nosniff`, and writes one access-log line (method, path, status, duration; never query string, headers or body).

## Frontend (`frontend/src/`)

| Path | Responsibility |
|---|---|
| `main.tsx` | Mounts React with the query client and router |
| `app/` | `routes.tsx` (route table), `Shell.tsx` (header, nav, skip link, `<main>`), `queryClient.ts` |
| `features/auth/` | `AuthProvider`/`useAuth`, `RequireAuth`, sign-in, callback and account pages |
| `lib/auth/` | `AuthGateway` interface; `supabase.ts` is the only file that imports the provider library |
| `features/workspace/` | One run: `RunLayout` (identity, state), Overview, Files (tree and detail), Coverage (Phase 9) |
| `features/ui/` | `Panel`, `Facts`, loading and show-more pieces |
| `features/system/` | Home, System status (with the "waking up" explanation and Build line), Not found, `HostingNotice` (demo-tier disclosure), `useAfterDelay` |
| `lib/api/` | The only code that calls `fetch`: `client.ts` (timeout, envelope to `ApiError`), `operations.ts` (typed calls), `types.ts`, `errors.ts` |
| `styles/index.css` | Design tokens (Tailwind v4 `@theme`) |
| `test/` | Vitest setup and helpers |

Client/server boundary: pages never call `fetch` or build URLs; they use TanStack Query with functions from `lib/api`. Server data lives in the query cache, not in global client state.

## Phase 8 additions (dependency graph, ADR-0019)

| Path | Responsibility |
|---|---|
| `backend/app/analysis/graph.py` | Pure rules: which nodes and edges a run's stored rows give, and the size limits |
| `backend/app/application/graph_store.py` | What the application needs from a graph database (the port) |
| `backend/app/integrations/neo4j_graph.py` | The only code that speaks Cypher: fixed query strings, parameters only |
| `backend/app/application/graph_projection.py` | The graph job: clear, write in batches, validate, mark |
| `backend/app/application/graph_maintenance.py` | The sweeper (backfill, repair, lost graphs) and the deletion cleaners |
| `backend/app/application/graph_status.py`, `graph_queries.py` | What a person is told; bounded, owner-only reads and retry |
| `backend/app/persistence/graph.py` | Projection records, graph jobs and the rows a graph is built from |
| `backend/app/api/v1/graph.py` | `/analyses/{id}/graph`, `/graph/expand`, `/graph/retry` |
| `backend/app/workers/graph.py` | `python -m app.workers.graph setup`: constraints and indexes |

## Phase 7 additions (analysis engine)

| Path | Responsibility |
|---|---|
| `backend/app/analysis/ir.py` | The shared representation and its checked wire form |
| `backend/app/analysis/engine.py`, `languages/` | Grammars and one extractor per language family. Loaded only by the parser process |
| `backend/app/analysis/resolution.py`, `redaction.py`, `snippets.py` | Pure rules: import targets, secret redaction, excerpt selection |
| `backend/app/analysis/headers.py`, `documents.py` | Is a `.h` file C or C++; text excerpts of configuration and documents (Phase 7.5) |
| `backend/app/application/parsing.py` | Parse the listed files, then assemble rows; the parser interface |
| `backend/app/application/results.py`, `persistence/results.py` | Read and write symbols, imports and excerpts |
| `backend/app/integrations/parser_child.py`, `parser_process.py` | The memory- and time-limited parser process (ADR-0018) |
| `frontend/src/features/workspace/FileDetail.tsx` | A file's declarations, excerpts and imports |

## Phase 6 additions (acquisition)

| Path | Responsibility |
|---|---|
| `backend/app/analysis/inventory.py` | Pure rules: what each entry is and why it is left out; coverage. May import nothing in `app` |
| `backend/app/application/acquisition.py` | The analysis job's acquisition: access, resolve, fetch, list, store, remove |
| `backend/app/application/connections.py` | GitHub connection and what it may reach (ADR-0016) |
| `backend/app/application/repository_input.py` | Owner and name from typed text; never fetched |
| `backend/app/application/github.py`, `git.py` | Interfaces the adapters implement |
| `backend/app/integrations/github_client.py`, `git_client.py`, `workspace.py` | GitHub REST, the restricted git runner, run directories. May import `analysis`, `application` |
| `backend/app/persistence/github.py`, `files.py` | Queries for connections and the inventory |
| `backend/app/api/v1/github.py` | `/github/*` |
| `frontend/src/features/repositories/`, `github/`, `privacy/` | The repositories page and saved results, the two GitHub return pages, what is stored |

## Phase 5 additions (queue, worker, jobs)

| Path | Responsibility |
|---|---|
| `backend/app/application/job_lifecycle.py` | The state machine: claim, stage, heartbeat, finish, retry, release, recovery. Compare-and-set, fenced by attempt |
| `backend/app/application/job_runner.py` | Runs one claimed job: handler, heartbeat thread, ending. Plain Python, used by RQ and by tests |
| `backend/app/application/job_errors.py` | What a handler may raise (`TransientJobError`, `PermanentJobError`, cancel, shutdown, lease lost) |
| `backend/app/application/dispatch.py` | Publishes dispatch records to the queue; finds jobs whose message was lost |
| `backend/app/application/cleanup_executor.py` | Runs recorded deletions, one transaction per store step |
| `backend/app/application/admission.py` | Request rate, active runs per account, platform backlog |
| `backend/app/application/jobs.py`, `usage.py`, `services.py` | Job status and cancel request; the usage overview; the services container |
| `backend/app/persistence/jobs.py` | Every job statement (compare-and-set), dispatch and admission queries |
| `backend/app/integrations/` | `redis_queue.py` (RQ publisher, rate limiter, per-run cleaner, worker presence), `workspace.py` |
| `backend/app/workers/` | `__main__` (the process), `runtime.py` (wiring, stop flag, supervisor), `tasks.py` (the RQ function), `rehearsal.py` and `rehearse.py` (development only) |
| `backend/app/composition.py` | Settings to policies and services, for the API and the worker alike |
| `backend/app/api/v1/analyses.py`, `jobs.py`, `usage.py`, `common.py` | The new endpoints |
| `backend/sql/worker_role.sql` | The `cae_worker` role, created by hand when a worker is first deployed |
| `frontend/src/features/analyses/` | `polling.ts` (backoff with jitter, stops at a terminal state), `useJobStatus.ts` |

Dependency rule additions (`test_module_boundaries.py`): `integrations` may import only `application`; `workers` is a composition root and may import every layer.

## Deployment files (Phase 2)

| Path | Responsibility |
|---|---|
| `render.yaml` | Render Blueprint for the API: free plan, Singapore, Docker, auto-deploy off, no secrets |
| `frontend/wrangler.jsonc` | Cloudflare Workers Static Assets: assets only, SPA fallback |
| `frontend/public/_headers` | Baseline security headers and immutable caching for `/assets/*` |
| `.github/workflows/ci.yml` | CI; also callable by the deploy workflow (`workflow_call`) |
| `.github/workflows/deploy.yml` | The only deployment path: manual, approved, on `main` (ADR-0012) |
| `scripts/smoke_test.py` | Post-deployment checks: API, CORS, frontend, bundle target, commit; sends an explicit identifying User-Agent on every request (D-039), combines repeated response headers |
| `scripts/probe_proxy_chain.py`, `scripts/analyze_proxy_logs.py` | Controlled proxy-chain procedure (ADR-0011) |
| `backend/tests/test_deployment_config.py` | Guard tests over the real deployment files |

