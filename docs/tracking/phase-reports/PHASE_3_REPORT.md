# Phase 3 report: Authentication and account boundary

## 1. Phase and status
**Implemented; not verified; not approved.** By your instruction (D-043) the builder ran no tests. Static checks pass (TE-042).

| Requirement (Doc 06 s6) | State |
|---|---|
| Supabase Auth, Google and GitHub | code and setup guide; needs your provider setup |
| API token validation, local account mapping | done |
| Session lifecycle, protected routes, `/users/me` | done |
| Ownership helpers and tests | rule and tests written; no owned resource exists until Phase 4 |
| Login/logout and account UI | done |
| Minimal database baseline (D-042) | done |

## 2. Implementation
Browser → Google/GitHub → Supabase → `/auth/callback` (PKCE) → access token → `Authorization: Bearer` → API verifies it against Supabase's public keys → account found or created in `app.users` by token subject → JSON.

- **Backend:** `app/auth`, `app/persistence`, `app/application`, `app/api/auth.py`, `/api/v1/users/me`, readiness checks `auth_keys` and `database`.
- **Database:** Alembic `0001`, `sql/runtime_role.sql`.
- **Frontend:** `features/auth`, `lib/auth`, build-time CSP.
- **Delivery:** migration step in Deploy, PostgreSQL job in CI, `db` service in Compose, `dev.py db|migrate`, smoke test 16 checks.
- **Decisions:** ADR-0013.

## 3. Concepts
- **Authentication vs authorization.** The token proves who you are; the account's status and the ownership rule decide what you may do.
- **Verifying a JWT.** The signature uses Supabase's private key; the API needs only the public one. Checking the signature alone is not enough: expiry, issuer, audience, role and algorithm each close a distinct attack.
- **Why a token outlives sign-out.** Local verification has no call home. The trade is speed and independence against up to an hour of lag.
- **OAuth with PKCE.** The code returned in the URL is useless without a secret the same browser created before leaving.
- **Idempotent first sign-in.** Two tabs can arrive together; `ON CONFLICT DO NOTHING` plus a unique constraint makes the database, not application timing, guarantee one account.
- **Least privilege.** The API's database role cannot delete rows or change the schema.

Try it: decode a token's middle part (base64) from your own browser's storage and match each claim to a check in `tokens.py`. Do not paste tokens into websites.

## 4. Verification evidence
TE-042 (static only). Every test is NOT RUN.

## 5. Your verification
`docs/setup/PHASE_3_SETUP.md`, then `docs/setup/PHASE_3_VERIFICATION.md`.

## 6. Risks and limitations
KI-18 to KI-21 (token lifetime, no rate limiting or account deletion, free-plan pausing, TLS without certificate verification). The CSP is untested in a browser (KI-08). Frontend bundle grew to about 136 kB gzipped.

## 7. Continuity
ADR-0013, decision log (D-043, D-044, P-019), tracker, traceability, known issues, module map, README, status file. Remaining: your verification, fixes it reveals, approval.

## 8. Approval request
Please run the verification and report the results. Phase 4 will not start without your approval.
