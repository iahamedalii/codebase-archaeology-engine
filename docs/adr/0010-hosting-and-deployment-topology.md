# ADR-0010: Hosting and deployment topology (Phases 2 to 4)

- **Status:** Accepted (approved by the user 2026-12-05 as D-029, D-030, D-031, D-034)
- **Date:** 2026-12-05
- **Phase:** 2
- **Approval:** required and given (hosting provider choice and cost policy)
- **Related:** D-029, D-030, D-031, D-034, AM-10; SI-13, SI-16; Doc 02 s16.2; Doc 07 s4 step 9; supersedes the cost posture of D-015

## Context
Phase 2 deploys a minimal frontend and API. The project is a learning, real-use and portfolio system (the owner's 2026-12-04 statement): the deployed application must be genuinely usable by friends and inspectable by recruiters, and nothing may be presented as production-grade when it is not. The owner's cost rule (D-029): no blanket ban on paid hosting, but nothing paid or usage-billed is activated without explicit approval; prefer predictable costs and safeguards against surprise charges.

Production-quality **engineering** (tests, health checks, configuration, rollback, honest documentation) is delivered in Phase 2. Production-grade **hosting** is a separate, budget-dependent property; this ADR states precisely what the chosen hosting does and does not provide.

## Decision
| Part | Choice | Cost | Why |
|---|---|---|---|
| Frontend | **Cloudflare Workers Static Assets**, assets only (no Worker script), deployed with a pinned Wrangler from GitHub Actions. Cloudflare's Git integration stays disconnected. | $0 | Cloudflare recommends Workers for new projects; static assets need no server code; no cold start; no non-commercial clause found; the SPA fallback and `_headers` were exercised in Cloudflare's local runtime (TE-024). |
| API | **Render free web service** (Docker, Singapore region, `autoDeployTrigger: off`), **temporary** for Phases 2 to 4. | $0, no payment method | Matches Document 02; Render's own documentation says a missing payment method suspends free services rather than billing them. |
| CI/CD | GitHub Actions, one manual deploy workflow (ADR-0012). | $0 (public repository) | Single, auditable pipeline. |
| Database, queue, graph, worker, AI | **Not deployed in Phase 2.** | n/a | Out of scope. |

### Limits that must be disclosed (D-034)
Render free web services spin down after 15 minutes without traffic and take about a minute to wake; they can be restarted at any time; the filesystem is ephemeral; Render says not to use free instances for production; there is no free worker type. The frontend therefore shows a demo-tier notice (`VITE_HOSTING_TIER=demo`) and a "waking up" explanation on the status page. This hosting is **not** the intended hosting for real external users.

### Hosting decision gate (D-031)
Before Phase 5 (the worker cannot run on a free Render plan) and before any real external-user functionality is exposed, hosting is reassessed with measured numbers (worker RAM during clone and parse) and the owner approves any paid choice. Candidates then: Render paid instances (Starter $7 per service per month, always-on; Standard $25 for 2 GB; both fixed monthly prices), or a single small VPS (roughly EUR 6 per month for 4 GB, with a capped monthly price but self-managed). Services that move automatically to uncapped pay-as-you-go billing are excluded unless a hard spend cap exists (D-029).

## Alternatives considered
| Option | Verdict |
|---|---|
| Vercel Hobby (frontend) | Free but restricted to non-commercial personal use; works today, but removes the option of ever offering the project more widely without a plan change. Cloudflare has no such restriction in what I read. |
| Cloudflare Pages (frontend) | Works, but Cloudflare's current documentation recommends Workers for new projects; choosing Pages risks a later migration. |
| Render Starter ($7/month) for the API now | Always-on, but until Phases 6 to 9 the app has no features for anyone to use; paying now only keeps a status page warm. The upgrade is a one-line change (`plan:`) at the gate. |
| Fly.io Free plan (launched 2026-11-23) | $5 of monthly usage, card required, and passing $5 moves the whole month to uncapped pay-as-you-go. Rejected by D-029. |
| Google Cloud Run | Generous free tier and short cold starts, but a billing account is required, there is no hard cap, and an always-on worker is expensive (about $47/month at 1 vCPU and 1 GiB, per a secondary source). Excluded for now. |
| Single VPS (for example Hetzner) | Best RAM per dollar and a capped price, but you own patching, firewall, TLS and backups, and it departs from the managed topology in Document 02. A candidate at the Phase 5 gate. |

## Consequences
- First request after idle takes about a minute; the status page explains this. Smoke tests tolerate it.
- Render's free hours (750 per workspace per month) are shared by every free service in the workspace; a single service fits.
- Render does not allow changing a service's region later; Singapore was chosen for latency from India. Data residency is not a concern while no data is stored.
- The `*.workers.dev` hostname exposes the Cloudflare account's workers.dev subdomain.
- Version skew: while a new frontend version propagates, a stale browser tab may request an asset that no longer exists and receive `index.html` (SPA fallback applies to every unknown path). A refresh fixes it (KI-10).
- No Content-Security-Policy yet (needs the API origin and a real-browser check): KI-08.
- The container's user has no home directory, and gunicorn 25.1+ wants one for an unused control socket, so the socket is disabled (D-038, KI-14). Found by the owner's Docker verification; it predated this phase.

## Verification
Local, this phase: a real gunicorn run as an unprivileged user with no home directory (TE-029; the first run, TE-023, was as root and missed this), Wrangler dry run and `wrangler dev` (SPA fallback, `_headers`, immutable caching); real gunicorn run with Render-style `PORT` and `RENDER_GIT_COMMIT`; end-to-end smoke test against local servers (TE-021 to TE-026). **Not run (as of the original decision):** any real deployment, Docker, Render, Cloudflare or GitHub Actions execution; those are the owner's steps in `docs/setup/DEPLOYMENT.md`.

**Update 2026-12-07 (owner's reports, TE-033 to TE-037):** both providers were deployed through the approved workflow. The Render API serves and passes the API and CORS checks live; Cloudflare published Worker `codeatlas`; the free-tier behaviour described here (sleep, restarts) was not separately observed. Cloudflare answers the `Python-urllib` client signature with HTTP 403 `error code: 1010` (KI-16), which affects automated clients of the site, not browsers. No cost was incurred and no payment method was added.

## Provider facts used (verified 2026-12-04 and 2026-12-05 from official pages; re-verify before relying on them)
Render: `render.com/docs/free`, `/docs/deploy-hooks`, `/docs/environment-variables`, `/docs/regions`, pricing page. Cloudflare: `developers.cloudflare.com/workers/static-assets/` (index, SPA routing, headers, migrate-from-Pages). GitHub: Docs "Deployments and environments". Fly.io: changelog 2026-11-23 and pricing docs. Vercel: Hobby plan and rewrites docs. Secondary sources (marked as such above) were used only for Cloud Run and Hetzner price indications.

## Affected artifacts
`render.yaml`, `frontend/wrangler.jsonc`, `frontend/public/_headers`, `.github/workflows/deploy.yml`, `docs/setup/DEPLOYMENT.md`, `docs/setup/PROVIDER_CHECKLIST.md`, D-029 to D-034, AM-10.
