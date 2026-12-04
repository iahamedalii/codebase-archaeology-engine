# ADR-0009: Local run model, Docker scope and environment files

- **Status:** Accepted (delegated)
- **Date:** 2026-12-03
- **Phase:** 1
- **Approval:** not required (delegated, Document 08 section 10)
- **Related:** D-007, AM-08, SI-17; Doc 02 s16.1; Doc 07 s4 steps 1 and 8

## Context
Windows 11 is the primary platform (D-007). Docker is installed but was only verified with `hello-world`. Phase 1 has no database, queue or graph service.

## Decision
1. **Native first.** The documented path is `python scripts/dev.py setup|api|web|check`, a standard-library Python runner (no bash). Docker is optional in Phase 1.
2. **Vite proxy.** The browser calls `/api/...` on the Vite dev server, which forwards to the API (`API_PROXY_TARGET`, default `http://127.0.0.1:5000`). No CORS configuration exists yet; production origins are a Phase 2 decision.
3. **Compose defines only `api`**, built from `backend/Dockerfile` (python:3.13-slim, unprivileged user, gunicorn, health check), published on `127.0.0.1:8000` only. No Postgres/Redis/Neo4j service is added until a phase uses it. The frontend is not containerised; Vercel hosts static output in Phase 2.
4. **Two environment files, never mixed.** Root `.env` holds backend `CAE_*` values; `frontend/.env` holds only `VITE_*` values, which are public by design. Only `.env.example` files are committed.
5. **Settings are the single reader of the environment** (`app/config`); a test enforces this.

## Alternatives considered
Compose with a hot-reload frontend service (bind-mount file watching on Windows is unreliable and could not be verified here); one shared `.env` (risks putting a secret next to public Vite variables).

## Consequences
The first run does not depend on Docker. Container behaviour is checked in CI on Linux and by you locally.

## Verification
Gunicorn run in the sandbox (TE-017); Docker build/run is NOT RUN in the sandbox (TE-018); CI is NOT RUN until pushed (TE-019).

## Affected artifacts
`scripts/dev.py`, `compose.yaml`, `backend/Dockerfile`, `.dockerignore`, `.env.example`, `frontend/.env.example`, `frontend/vite.config.ts`.
