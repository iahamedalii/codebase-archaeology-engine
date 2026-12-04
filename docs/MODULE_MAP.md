# Module map (Phase 1)

Only modules that exist are listed. Directories from Document 02 sections 3.2 and 4.2 (`application/`, `domain/`, `persistence/`, `integrations/`, `analysis/`, `workers/`, most `features/`) are created in the phase that needs them, not before.

## Backend (`backend/`)

| Path | Responsibility | May import |
|---|---|---|
| `app/__init__.py` | Application factory `create_app(settings)`: builds Settings, logging, middleware, error handlers, blueprints | everything below |
| `app/wsgi.py` | WSGI entry (`app.wsgi:app`) for `flask run` and gunicorn | `app` |
| `app/version.py` | The one version string | nothing |
| `app/config/` | `Settings` (pydantic-settings): typed, validated, immutable, `CAE_*` environment. The only code that reads the environment | nothing in `app`, no Flask |
| `app/observability/` | JSON/console log formatters, correlation-ID ContextVar, readiness registry | nothing in `app` except `version`, no Flask |
| `app/api/context.py` | Typed accessors for objects attached to the Flask app | `config`, `observability` |
| `app/api/errors.py` | Error envelope, `ApiError`, handlers for HTTP and unexpected errors | `observability` |
| `app/api/middleware.py` | Correlation ID in/out, access log, `nosniff` | `observability` |
| `app/api/v1/` | Blueprint mounted at `/api/v1`; `health.py` has `/health` and `/ready` | `api`, `config`, `observability` |
| `openapi/openapi.json` | Hand-maintained API contract (Phase 1: health, ready, error envelope) | n/a |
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
| `features/system/` | Home, System status, Not found pages |
| `lib/api/` | The only code that calls `fetch`: `client.ts` (timeout, envelope to `ApiError`), `operations.ts` (typed calls), `types.ts`, `errors.ts` |
| `styles/index.css` | Design tokens (Tailwind v4 `@theme`) |
| `test/` | Vitest setup and helpers |

Client/server boundary: pages never call `fetch` or build URLs; they use TanStack Query with functions from `lib/api`. Server data lives in the query cache, not in global client state.
