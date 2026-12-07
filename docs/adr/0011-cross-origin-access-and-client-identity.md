# ADR-0011: Cross-origin browser access (CORS) and client identification

- **Status:** Accepted (approved by the user 2026-12-05 as D-032, including the proxy-count requirement)
- **Date:** 2026-12-05
- **Phase:** 2
- **Approval:** required and given
- **Related:** D-032; Doc 03 s16; Doc 04 s6, s11; Doc 07 s3; ADR-0005 (quotas)

## Context
The deployed frontend (`*.workers.dev`) and API (`*.onrender.com`) have different origins. The browser must be allowed to read the API's responses, and later phases must identify clients for authentication, authorization and rate limits.

## Decision
### 1. Direct browser-to-API calls with an exact-origin CORS allowlist
`CAE_CORS_ALLOWED_ORIGINS` is a comma-separated list of exact origins (`scheme://host[:port]`). Startup fails on a path, trailing slash, wildcard or malformed value, and in production on any non-https origin. Behaviour (`backend/app/api/cors.py`, `tests/test_cors.py`):
- an allowed origin is echoed back exactly; `Vary: Origin` is always set when an allowlist exists;
- other origins (and `null`) receive no CORS headers; a **preflight** from them is answered `403 CORS_ORIGIN_NOT_ALLOWED`;
- `Access-Control-Allow-Credentials` is never sent: clients authenticate with a bearer token in `Authorization`, not cookies;
- allowed methods are `GET, HEAD, OPTIONS` now; later phases add methods deliberately;
- no origins configured means the module does nothing (local development uses the Vite proxy);
- preview deployments cannot call the production API (there is no wildcard and no preview environment, D-034).

### 2. CORS is not authentication or access control
CORS only tells a **browser** which sites may read a response. `curl`, scripts and other servers ignore it, and a disallowed origin's request is still processed by the server (`test_cors_is_not_access_control_a_disallowed_origin_is_still_served`). Therefore, independently of CORS:

| Control | Enforced where | When |
|---|---|---|
| Authentication | API validates the Supabase JWT server-side on every protected endpoint; a user id in a request body is never trusted | Phase 3 |
| Authorization | Ownership and resource checks on every resource (Doc 04 s8); IDs are not authorization | Phases 3 to 4 onward |
| Quotas | Atomic, server-side, tied to the user (ADR-0005, D-022) | Phase 4 to 5 |
| Rate limits | Redis-backed; keyed by **user id** on authenticated routes (nearly everything, because analysis requires registration, D-021) and by client address only on the few unauthenticated routes | From Phase 5 (Redis) |

### 3. Client address: nothing is trusted until established (owner requirement)
`CAE_TRUSTED_PROXY_COUNT` defaults to `0`: no forwarded header is used (`remote_addr` stays the socket peer). A value `N` wraps the app in Werkzeug `ProxyFix(x_for=N)`, which takes the Nth entry from the right of `X-Forwarded-For` (each proxy appends the address it saw), so entries a client forges on the left cannot be chosen. It is bounded to 0 to 5. **The value stays 0 in production.** The proxy chain is not established, and one forged-header experiment would not establish it.

Documented provider behaviour (read, not assumed): Render's FAQ says to read `X-Forwarded-For` behind its proxies; community reports (not provider documentation) say Render appends to a client-supplied value rather than replacing it, which would make a naive read spoofable. This is unverified here and is exactly what the procedure tests. Gunicorn's `forwarded_allow_ips` is left at its default, so gunicorn itself does not act on forwarded scheme headers.

**Controlled procedure** (`docs/setup/DEPLOYMENT.md` section 8): temporary `CAE_LOG_FORWARDED_HEADERS=true` makes each request log the socket peer and raw forwarding headers; `scripts/probe_proxy_chain.py` sends labelled requests (clean, and with forged `X-Forwarded-For`, `X-Real-IP`, `Forwarded`, `CF-Connecting-IP`, `True-Client-IP`, using documentation addresses); `scripts/analyze_proxy_logs.py` joins them with the exported logs. It reports a **candidate** count only when all hold: at least 2 runs from 2 different client addresses; at least 3 clean samples per run, all logged; the client address at the same position from the right in every sample; and forged `X-Forwarded-For` values never displace it. Otherwise it prints `NOT ESTABLISHED. Keep CAE_TRUSTED_PROXY_COUNT=0` with the reasons. A candidate is evidence to weigh against the provider's documentation; the decision is recorded here and confirmed with a second probe after the change.

**Status: NOT ESTABLISHED.** No probe has been run against a real deployment. The count must not be raised before the owner completes the procedure and records the outcome here.

### 4. The proxy alternative, corrected
I first said a proxy would hide the client address. That was too strong: Vercel documents forwarding the visitor address on external rewrites and documents a secret-header origin lock for exactly this; a Cloudflare proxy would have its own forwarding semantics (not verified). A proxy makes identification **depend** on locking the origin down and on correct trust across two hops. Remaining reasons for direct CORS: fewer trust links; the API stays portable across frontend hosts; the frontend host's proxy timeouts and caching do not sit in front of a sleeping free API (Vercel does honour upstream `Cache-Control` on external rewrites, a risk for authenticated responses); rewrites are host-specific config. Neither option was a technical blocker.

## Alternatives considered
Proxy rewrite (above); a wildcard or regex origin allowlist (rejected: it makes a misconfiguration grant access); `flask-cors` (rejected for ~50 lines of tested code with a narrower policy and no new dependency).

## Consequences
- The API's origin is baked into the frontend at build time (`VITE_API_BASE_URL`); changing it means rebuilding.
- Browsers send a preflight for requests with an `Authorization` header; it is cached for 600 seconds.
- A CORS failure appears in page JavaScript only as a generic network error (browsers hide the reason); `docs/setup/DEPLOYMENT.md` lists how to tell it from an outage.
- The diagnostic logs client addresses while enabled; enable it only during the procedure and turn it off afterwards.

## Verification
`tests/test_cors.py` (16), `tests/test_proxy_and_diagnostics.py` (11), `tests/test_config.py`, analyzer and probe tests in `tests/test_deploy_scripts.py`; real gunicorn preflight 204 and 403 (TE-023). **Not run:** the procedure against a real Render deployment.

## Affected artifacts
`backend/app/api/cors.py`, `backend/app/config/settings.py`, `backend/app/__init__.py`, `backend/app/api/middleware.py`, `scripts/probe_proxy_chain.py`, `scripts/analyze_proxy_logs.py`, `backend/openapi/openapi.json`.
