# ADR-0013: Authentication, account boundary and the minimal database baseline

- **Status:** Accepted (delegated)
- **Date:** 2026-12-11
- **Phase:** 3
- **Approval:** scope approved by the user (D-041, D-042); implementation choices delegated (D-044)
- **Related:** SI-04, FR-14, FR-15, Doc 03 s4.1, Doc 04 s3.1, s8, s10.1, Doc 07 step 2 and 4

## Context
Phase 3 needs sign-in with Google and GitHub through Supabase Auth, server-side token validation, a local account for each identity, and (D-042) the smallest database baseline that makes the account real.

## Decision
1. **Sign-in:** Supabase Auth, Google and GitHub only, OAuth with PKCE. The browser uses `@supabase/auth-js` (the client inside supabase-js; the data, storage and realtime clients are not shipped). The session is kept in `localStorage`, the library's documented behaviour for single-page apps (Doc 08 s7 allows this).
2. **Token check:** the API verifies every access token itself against the project's public keys (JWKS): ES256, RS256 or EdDSA only; signature, algorithm pinned to the key, expiry, issuer, audience, `role=authenticated`, not anonymous, provider google or github (from `app_metadata`, never `user_metadata`). Keys are cached 10 minutes; refetches are limited to one per 30 seconds; cached keys survive an outage for at most 1 hour. **No Supabase secret key exists anywhere in this application.**
3. **Credential:** `Authorization: Bearer` only. No cookies, so no CSRF surface. CORS stays exact-origin (ADR-0011).
4. **Account:** `app.users`, keyed by the token's subject, created on first use. Email is contact data, not identity. `status` allows suspension, checked on every request. Ownership failures read as "not found".
5. **Database:** schema `app`, not `public` (Supabase exposes `public` over HTTP). The API connects as `cae_app` (select, insert, update on `app.users` only); migrations connect as `postgres`. Both use the IPv4 session pooler (Render has no outbound IPv6). TLS is demanded for every remote host (`sslmode=require`).
6. **Migrations:** Alembic, run by the approved Deploy workflow before the API deploy; never at start-up. Each must stay compatible with the previous release, because rolling back the code does not downgrade the database.
7. **Fail fast:** in production the API does not start without `CAE_SUPABASE_URL` and `CAE_DATABASE_URL`.
8. **Browser hardening:** the build adds a Content-Security-Policy to `_headers` and refuses to compile any key that is not `sb_publishable_...`.

## Alternatives considered
- Ask Supabase to validate each token (`/auth/v1/user`): sees sign-out immediately, but adds a network call and an outage dependency to every request. Rejected.
- `jwt.PyJWKClient`: refetches on every unknown key id, so anyone could drive requests to Supabase. Rejected.
- Server-side sessions with an HTTP-only cookie: removes tokens from script reach, but needs CSRF protection and cross-site cookies between `workers.dev` and `onrender.com`, which browsers block. Rejected for this hosting.
- Tables in `public` with row-level security: one forgotten policy exposes data. Rejected.
- Running migrations from your machine: puts the production owner password on a laptop and skips the approval gate. Rejected.

## Consequences
- A signed-out token stays valid until it expires (1 hour by default). Suspension is immediate.
- A free Supabase project pauses after about 7 idle days and has no backups: sign-in and the account page stop until you restore it.
- `sslmode=require` encrypts but does not verify the server certificate; `verify-full` with Supabase's CA is a Phase 13 item (KI-21).
- No application rate limiting yet (needs Redis, Phase 5, and the proxy procedure, KI-09). Supabase rate-limits its own sign-in endpoints.
- Account deletion is not built. It will delete the account record and the Supabase identity (D-046); the server-side secret key it needs is designed in its own ADR.

## Verification
`backend/tests/test_tokens.py`, `test_jwks.py`, `test_users_me.py`, `test_migrations.py`, `test_config_identity.py`, `test_ownership.py`; `frontend/src/features/auth/auth.test.tsx`, `src/vite-csp.test.ts`; `docs/setup/PHASE_3_VERIFICATION.md`. Run by the user (D-043); see TEST_EVIDENCE.

## Affected artifacts
`backend/app/{auth,persistence,application,api}`, `backend/migrations`, `backend/sql`, `frontend/src/{lib/auth,features/auth}`, `frontend/vite-csp.ts`, `render.yaml`, CI and Deploy workflows, `compose.yaml`, smoke test, OpenAPI.
