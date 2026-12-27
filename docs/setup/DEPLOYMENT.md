# Deployment runbook (Phases 2 and 3)

**Phase 3 adds Supabase Auth and PostgreSQL.** Provider setup, the two new GitHub settings plus one secret, and the two new Render variables are in [`PHASE_3_SETUP.md`](PHASE_3_SETUP.md); do its sections 1 to 10 **before** the first Phase 3 deploy. The workflow now migrates the database before it deploys the API. Rolling back code does not downgrade the database.

How the project is deployed, how to set it up the first time, how to deploy and roll back, and what the limits are. Decisions: [ADR-0010](../adr/0010-hosting-and-deployment-topology.md) (hosting), [ADR-0011](../adr/0011-cross-origin-access-and-client-identity.md) (CORS and client identity), [ADR-0012](../adr/0012-deployment-pipeline-and-rollback.md) (pipeline).

> **Read this first.** The hosting is **temporary demo-tier** hosting (D-031, D-034). The API sleeps when idle and the first request after a quiet period takes about a minute. It is fine for you, friends and recruiters looking at an early build; it is not production-grade hosting. **Nothing here costs money. Do not add a payment card to any account.** If any step asks for a card or offers an upgrade, stop and tell the builder (D-029).

**Never paste a secret into chat, a commit, a screenshot or an issue.** The three secrets below go straight from the provider's page into GitHub's secret form.

## 1. What gets deployed

```mermaid
flowchart LR
  B[Browser] -->|HTML, JS, CSS| CF[Cloudflare Workers Static Assets<br/>codeatlas, workers.dev]
  B -->|JSON over HTTPS, CORS allowlist| R[Render free web service<br/>cae-api, Singapore]
  GH[GitHub Actions: Deploy workflow<br/>manual, approved, on main] -->|deploy hook with ref=commit| R
  GH -->|wrangler deploy| CF
```

| Piece | Where | Config in the repository | Secret or per-account value (never committed) |
|---|---|---|---|
| Frontend | Cloudflare Workers Static Assets, assets only | `frontend/wrangler.jsonc`, `frontend/public/_headers` | `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` |
| API | Render free web service (Docker) | `render.yaml`, `backend/Dockerfile`, `backend/gunicorn.conf.py` | `RENDER_DEPLOY_HOOK_URL`; `CAE_CORS_ALLOWED_ORIGINS` set in Render |
| Pipeline | GitHub Actions | `.github/workflows/deploy.yml`, `ci.yml` | the `production` Environment |

**Deployed resources (public identifiers, D-040; first deployed 2026-12-07):**

| Item | Value |
|---|---|
| Repository | `https://github.com/iahamedalii/codebase-archaeology-engine`, branch `main` |
| API (Render service `cae-api`, free, Singapore) | `https://cae-api-ec8f.onrender.com`; `GET /api/v1/health` reported commit `615e080e045a5a8007487fd60cc72d15fadadba7` after the first approved deployment |
| Frontend (Cloudflare Worker `codeatlas`) | `https://codeatlas.ahamedali.workers.dev`; first version `f6921c85-2522-4304-bc98-d672861cb9bc` |
| GitHub `production` environment | variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER=demo`; secrets `RENDER_DEPLOY_HOOK_URL`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID` (values are never recorded) |

The Worker is named `codeatlas` in `frontend/wrangler.jsonc`; earlier text and tests that mention `cae-web` use it only as a placeholder or example.

From Phase 3: Supabase Auth and Supabase PostgreSQL (free plan). Not deployed yet: queue, worker, graph, AI, analysis.

## 2. What has and has not been verified (status 2026-12-07)

| Verified by the builder (sandbox, Linux) | Executed by you and reported (the builder did not observe it) | **Not yet verified** |
|---|---|---|
| Backend 174 tests on Python 3.12 and 3.13, frontend 32 tests; lint, types, format, build (TE-021, TE-022, TE-038) | Windows checks before the push (145 backend passed, 1 platform skip, 32 frontend; TE-031); Docker build and run (found KI-14, since fixed) | **The corrected smoke test passing all 13 checks against the live site** (the Phase 2 gate evidence; KI-16) |
| Real gunicorn with Render-style `PORT` and `RENDER_GIT_COMMIT`, CORS preflight 204 and 403, bad config refuses to start, clean start as an unprivileged user with no home (TE-023, TE-029) | CI green on the push after the nine-file correction (TE-033); manual Deploy workflow reached the `production` approval, was approved (TE-034) | Browser confirmation of the demo-tier notice, the Build line and the wake-up message (you saw `CAE API - Alive`) |
| Wrangler dry run, SPA fallback and headers in Cloudflare's local runtime (TE-024) | Render deployment succeeded and its 9 API and CORS checks passed live; the API reported commit `615e080e...` (TE-034) | Rollback rehearsal; provider-side rollbacks |
| Smoke test, probe and analyzer end to end against local servers, including an emulator of Cloudflare's error-1010 block page; guard tests; workflow linting (TE-026, TE-030, TE-038) | Cloudflare deployment succeeded: Worker `codeatlas`, 3 assets uploaded, version `f6921c85-...` (TE-035); the frontend loads in a browser and reaches the API; `curl` shows the application headers (TE-037) | The proxy-chain procedure (section 8); Cloudflare Free-plan hard-stop behaviour |

The first full smoke run after both deployments passed **9 of 13** checks: the four frontend checks failed with HTTP 403 `error code: 1010` because Cloudflare rejected the script's default `Python-urllib` client identity (TE-036, KI-16). The script now sends an explicit identifying `User-Agent`; that correction is verified only in the sandbox until you run it (section 5).

Dashboard menu names below are from provider documentation and may have moved; each step ends with an outcome to check rather than relying on exact labels.

## 3. One-time setup (about 30 minutes, free)

Do the steps in this order: the API's allowed origin depends on the frontend URL, and the frontend build needs the API URL.

### 3.0 Prerequisites
1. Phase 2 is committed and pushed to `main`, and the `CI` workflow is green (it includes new jobs: container, deployment configuration).
2. The repository is **public** (GitHub Free environments need that; ADR-0012). Check the repository page shows "Public".

### 3.1 Cloudflare (frontend)
1. Create a free Cloudflare account (email and password; no card). Turn on two-factor authentication.
2. In the dashboard open **Workers & Pages** and, if asked, choose your **workers.dev subdomain** (for example `yourname`). Your frontend URL will be `https://codeatlas.<subdomain>.workers.dev`. Write it down; this is `WEB_ORIGIN`.
3. Find your **Account ID** (shown on the Workers & Pages overview or the account home page). This is `CLOUDFLARE_ACCOUNT_ID`.
4. Create an API token: **My Profile, API Tokens, Create Token**, template **Edit Cloudflare Workers**. Under account resources include only your account. Set an expiry (for example 90 days) and note the date. Copy the token once into your password manager. This is `CLOUDFLARE_API_TOKEN`.
5. Do **not** connect the repository to Cloudflare (no "Connect to Git", no Workers Builds). Deployment comes only from GitHub Actions.
- **Check:** you have a subdomain, an account ID and a token stored in your password manager.

### 3.2 Render (API)
1. Create a free Render account (no card). A free "Hobby" workspace is enough.
2. **New, Blueprint**, connect GitHub, and grant Render access to **only this repository**. Select the repository and branch `main`. Render reads `render.yaml` and shows one web service `cae-api` on the **Free** plan in **Singapore**.
3. When Render asks for `CAE_CORS_ALLOWED_ORIGINS`, enter your `WEB_ORIGIN` exactly (for example `https://codeatlas.yourname.workers.dev`: https, no trailing slash, no path).
4. Apply. **If Render asks for a payment method at any point, stop and tell the builder.** Render now builds and deploys the current `main` once; this first deploy is expected (the first Docker build takes several minutes).
5. Open the service **Settings**. Confirm **Auto-Deploy is Off**; if it shows anything else, set it to Off. Confirm the health check path is `/api/v1/health`.
6. Copy the service URL (for example `https://cae-api-xxxx.onrender.com`). This is `API_ORIGIN` (no path). If it differs from what you expect, that is fine; use the real one.
7. In Settings find **Deploy Hook** and copy the URL. This is `RENDER_DEPLOY_HOOK_URL`, a secret (anyone with it can trigger a deploy). Store it in your password manager.
- **Check (PowerShell):** `python scripts/smoke_test.py --api-origin <API_ORIGIN> --web-origin <WEB_ORIGIN> --api-only` after the first deploy finishes. The frontend is not deployed yet, so only API checks run. It waits for the cold start. Expect `[PASS]` lines for health, ready and the CORS checks.

### 3.3 GitHub (pipeline)
In the repository: **Settings, Environments, New environment**, name exactly `production`.
1. **Required reviewers:** add yourself. Leave **Prevent self-review OFF** (you are the only reviewer; otherwise nobody can approve).
2. **Deployment branches and tags:** select **Selected branches and tags** and add `main`.
3. If shown, turn **Allow administrators to bypass** off.
4. **Environment secrets** (add each; paste the value from your password manager into GitHub's form only):
   - `RENDER_DEPLOY_HOOK_URL`
   - `CLOUDFLARE_API_TOKEN`
   - `CLOUDFLARE_ACCOUNT_ID`
5. **Environment variables** (not secret):
   - `API_ORIGIN` = the Render URL, https, no path
   - `WEB_ORIGIN` = the workers.dev URL, https, no path
   - `HOSTING_TIER` = `demo`
- **Check:** the three secrets and three variables are listed on the `production` environment page.

## 4. Deploy

1. GitHub, **Actions, Deploy, Run workflow**. Branch `main`. Leave the commit empty to deploy the head of `main`.
2. The workflow resolves the commit and runs the full CI on it. It then pauses and asks for approval of `production`. Review the commit shown and **Approve**.
3. It triggers Render, waits until the API reports this exact commit (the first run includes a Docker build and a cold start, up to 15 minutes), builds the frontend for your API URL, deploys it, and smoke-tests both.
4. Success: the run summary lists the commit and both URLs.
- **If the very first run reports the frontend URL differs** from `WEB_ORIGIN`, fix `WEB_ORIGIN` in GitHub **and** `CAE_CORS_ALLOWED_ORIGINS` in Render, then run again.

## 5. Verify a deployment yourself (any time)

```powershell
python scripts/smoke_test.py --api-origin https://<your-api>.onrender.com --web-origin https://codeatlas.<subdomain>.workers.dev
```

Add `--expect-commit <40-char sha>` to require that exact commit. Exit code 0 means every check passed (16 checks for a full run: 5 API, 6 CORS, 5 frontend; with `--api-only` the 11 API and CORS checks).

The script identifies itself with an explicit `User-Agent` (`cae-smoke-test/1.0 (+https://github.com/iahamedalii/codebase-archaeology-engine)`) and prints it at the start of every run. Cloudflare rejects Python's default `Python-urllib/x` identity with HTTP 403 `error code: 1010` (KI-16). **Before the first run of the corrected script, check that Cloudflare accepts the new identity** (it must answer HTTP 200 with the application's HTML, not 403):

```powershell
curl.exe -i -A "cae-smoke-test/1.0 (+https://github.com/iahamedalii/codebase-archaeology-engine)" https://codeatlas.ahamedali.workers.dev/
```

Then run the smoke test. To use a different identity without changing code, pass `--user-agent "<text>"` (1 to 200 characters, no control characters). The deploy workflow uses the default. Then open the frontend in a browser: the demo-tier notice shows under the header; **System status** shows the service, version and a Build line with the first 7 characters of the commit. After the API has been idle 15+ minutes the status page shows the "taking longer than usual" explanation and then the result.

## 6. Configuration reference

| Setting | Where | Value now | Note |
|---|---|---|---|
| `CAE_ENV` | Render (`render.yaml`) | `production` | https-only origins enforced |
| `CAE_CORS_ALLOWED_ORIGINS` | Render dashboard | the frontend origin | exact origin; startup fails if malformed |
| `CAE_TRUSTED_PROXY_COUNT` | Render (`render.yaml`) | `0` | do not change until section 8 is done |
| `CAE_LOG_FORWARDED_HEADERS` | Render dashboard (temporary) | unset (off) | only during section 8 |
| `PORT` | Render sets it | 10000 | gunicorn binds it |
| `RENDER_GIT_COMMIT` | Render sets it | commit | exposed as `/api/v1/health` `commit` |
| `VITE_API_BASE_URL`, `VITE_HOSTING_TIER` | built into the frontend by the workflow | API URL, `demo` | build-time only; change means redeploy |
| `CAE_SUPABASE_URL` | Render dashboard | project URL (public) | the API will not start in production without it |
| `CAE_DATABASE_URL` | Render dashboard | **secret**, session pooler, `cae_app` role | same |
| `MIGRATION_DATABASE_URL` | GitHub `production` secret | **secret**, session pooler, `postgres` role | used only by the migration step |
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | GitHub `production` variables | public | compiled into the frontend as `VITE_...` |

## 7. Logs and health

- API logs: Render dashboard, service, **Logs** (JSON lines with `correlation_id`). Every response carries `X-Correlation-ID`; quote it when reporting a problem.
- `/api/v1/health` is liveness (process up, reports version and commit). `/api/v1/ready` is readiness (dependencies; there are none yet).
- Free-plan limits to remember: 750 instance hours per month per workspace (one service fits), sleeps after 15 idle minutes, ephemeral disk, and Render may restart it at any time.

## 8. Proxy-chain procedure (before any feature relies on client IP addresses)

Goal: find out, with controlled tests, how Render and any proxies in front of it present the client address, so that `CAE_TRUSTED_PROXY_COUNT` can be set safely later (ADR-0011). **Until you complete this and the result is recorded in ADR-0011, the count stays 0**, and a single experiment is never enough. You need two networks with different public IP addresses (for example home Wi-Fi and a phone hotspot). Do this before analysis submission opens to real users (Phase 7, D-053).

1. In Render, add `CAE_LOG_FORWARDED_HEADERS=true` to the service environment and let it restart.
2. On network A, note your public IP (any "what is my IP" page), then run:
   `python scripts/probe_proxy_chain.py --api-origin https://<your-api>.onrender.com --out probe-home.json`
3. Switch to network B, note that IP, and run the same with `--out probe-mobile.json`. A third network is welcome.
4. In Render **Logs**, copy the log lines that contain `probe-` (or use any export Render offers) into a local text file, `render-logs.txt`. These contain your IP addresses: **do not commit or share these files**.
5. Run: `python scripts/analyze_proxy_logs.py --logs render-logs.txt --run probe-home.json=<IP A> --run probe-mobile.json=<IP B>`
6. Read the result.
   - `NOT ESTABLISHED` with reasons: keep the count at 0. Fix what the reasons say (for example too few samples, missing log lines) and repeat.
   - `candidate trusted-proxy count = N`: this is evidence, not a setting. Compare it with Render's current documentation, then tell the builder the output so the decision is recorded in ADR-0011. Only then set `CAE_TRUSTED_PROXY_COUNT=N` in Render and re-run steps 2 to 5; with the setting on, the log's `flask_remote_addr` must equal your real IP for every probe, including those with forged headers.
7. Remove `CAE_LOG_FORWARDED_HEADERS` from Render and delete `probe-*.json` and `render-logs.txt`.

## 9. Secrets: rotation and revocation

| Secret | Rotate or revoke |
|---|---|
| `RENDER_DEPLOY_HOOK_URL` | Render service Settings: regenerate the hook, update the GitHub secret. If it is ever exposed, regenerate immediately. |
| `CLOUDFLARE_API_TOKEN` | Cloudflare **My Profile, API Tokens**: roll or delete the token, update the GitHub secret. Set a calendar reminder for its expiry. |
| `CLOUDFLARE_ACCOUNT_ID` | Identifier, not a credential; stored as a secret only to keep it out of logs. |
| Render and Cloudflare GitHub access | GitHub **Settings, Applications**: review what each can read; remove if unused. |

If a secret was committed or pasted anywhere: revoke it first, then tell the builder. The snapshot tool's secret scan also flags Render hook URLs.

## 10. Rollback

**Preferred (tested design, not yet run on real providers):** run **Actions, Deploy, Run workflow** with the **commit** input set to an earlier commit of `main` (find it in `git log`). It runs CI on that commit, waits for your approval, redeploys the API at that commit, proves it, rebuilds and redeploys the frontend, and smoke-tests. Commits from before Phase 2 cannot be deployed this way.

**Faster, provider-side (not exercised):**
- API: Render dashboard, service, **Events or Deploys**, roll back to a recent previous deploy (Render keeps only the most recent ones).
- Frontend: Cloudflare dashboard, the `codeatlas` Worker, **Deployments**, roll back to a previous version.
After a provider-side rollback, the repository and the live version differ; run the workflow for the commit you want to keep so they agree again.

Rolling back code does **not** downgrade the database (ADR-0013). Migrations are therefore written to stay compatible with the previous release: `0002` (Phase 4) only adds tables, a column with a default and a wider status check. Never run `alembic downgrade` against production; the free database has no backups (KI-20).

## 11. Troubleshooting

| Symptom | Likely cause and what to check |
|---|---|
| Status page says the API "could not be reached" right after idle | Cold start. Wait about a minute; the page waits up to 90 seconds. |
| Status page says "could not be reached" and the API is up | CORS: `CAE_CORS_ALLOWED_ORIGINS` does not exactly equal the frontend origin (scheme, host, no slash). Run the smoke test; `cors_allows_the_web_origin` fails. Browsers hide the real reason. |
| Frontend loads but calls the wrong API | The build used a different `VITE_API_BASE_URL`. Smoke check `web_bundle_points_at_the_api` fails. Fix `API_ORIGIN` and redeploy. |
| Workflow fails at "Check the production environment is configured" | A secret or variable is missing on the `production` environment (the message names it). |
| Workflow never asks for approval | `production` environment missing or required reviewers not set; or the repository is private on GitHub Free. |
| Deploy workflow says the commit is not part of main | Only commits already on `main` may be deployed. Push first. |
| "Render rejected the deploy hook call" | Hook regenerated or service deleted; copy the current hook into the GitHub secret. |
| API deploy "gave up" waiting for the commit | Build failed or is slow: read Render's deploy log. The Docker build on the free tier can be slow; run the workflow again. |
| `wrangler deploy` authentication error | Token expired, wrong account, or missing permission. Recreate with the **Edit Cloudflare Workers** template for your account. |
| Smoke test fails the four frontend checks with `HTTP 403` and the detail names `Cloudflare error 1010`; the site works in a browser and with `curl` | Cloudflare rejected the client's `User-Agent` signature (the old script announced `Python-urllib/x`; KI-16). Use the current `scripts/smoke_test.py` (explicit identity). Test the identity with the `curl.exe -A` command in section 5; if that string is itself rejected (403 `error code: 1010`), try `--user-agent "Mozilla/5.0 (compatible; cae-smoke-test/1.0; +https://github.com/iahamedalii/codebase-archaeology-engine)"`, then a browser-like value, and tell the builder which one worked. The deploy workflow only changes after you authorise it. Do not change a Cloudflare security setting to make the check pass. |
| Smoke test fails `cors_varies_on_origin`, but the API sends `Vary: Origin` | An older `scripts/smoke_test.py` kept only the last of several `Vary` header lines (Render adds its own `Vary: Accept-Encoding`). Fixed 2026-12-07 (KI-15); update the script. |
| Container log shows `Control server error ... Permission denied: '/home/...'` | Gunicorn's control socket wants a home directory the non-root user does not have. It is disabled in `backend/gunicorn.conf.py` (D-038); if it reappears, that setting was removed or overridden. |
| Container will not start; log shows `invalid CORS origin` | The allowlist has a path, trailing slash, wildcard, or (in production) `http://`. |
| After a deploy, one tab shows a blank page | Stale tab requesting an old asset (it gets HTML). Hard refresh. |
| Render asks for a card or to upgrade | Stop. Do not add one. Tell the builder (D-029). |

## 12. Cost and upgrade gate

Current cost: **$0**. Nothing paid may be enabled without your explicit approval (D-029). At the hosting decision gate (before Phase 5 and before real external-user functionality, D-031) the builder will present measured needs and options with fixed prices; the likely first paid step is Render Starter at $7 per service per month (always-on, no sleep), and the worker needs a paid plan regardless. Changing `plan:` in `render.yaml` is the only code change for the API upgrade.

## 13. Known limits of this deployment

Sleeps when idle; may restart anytime; ephemeral disk; stale-tab asset behaviour during rollout (KI-10); no monitoring or alerting beyond provider logs; single environment (no staging); the proxy chain is not established (ADR-0011); free-tier terms can change, so re-verify before relying on them.

## 14. The worker and Redis: not deployed (D-050, amended by D-058)

**Phase 6:** still nothing hosted. The image now includes git. The decision moves to Phase 7, with memory measured in the 512 MB local container. Migration `0004` is applied by the Deploy workflow. The five optional `CAE_GITHUB_APP_*` values are described in `GITHUB_APP_SETUP.md`.

Nothing here is active. `render.yaml` still contains only the free API, and a guard test keeps it that way, because syncing a Blueprint that contains a worker would create a billed service (D-029). The decision is taken at the start of Phase 6, with measured memory during clone and parse, and needs your approval of any cost.

**Facts checked on 2026-12-15 (provider pages; re-check before deciding):**

| Option | Price and limits |
|---|---|
| Render background worker | No free tier. Starter $7/month (512 MB, 0.5 CPU); Standard $25/month (2 GB, 1 CPU). Render renamed instance types to plan ids in August 2026 (`0.5c-512mb`, `1c-2g`): confirm the Blueprint spelling then. |
| Render Key Value (Redis) free | 25 MB, 50 connections, no persistence, reachable only from services in the same region and workspace: not from your laptop or CI. |
| Redis Cloud free | 30 MB, 30 connections, about 100 operations per second, 5 GB/month, TLS, no card. Reachable from anywhere. Candidate. |
| Upstash Redis free | Metered per command (500K/month): queue polling would use it up. Not suitable. |
| Hetzner VPS | The cheap 4 GB tier was reported unavailable in September 2026 (third-party; unconfirmed); the regular 4 GB plan is about EUR 19.5/month, self-managed. ADR-0010's "about EUR 6" is out of date. |

**What the worker needs at deploy time** (for the Phase 6 gate): the same image with the command `python -m app.workers`; `CAE_ENV=production`, `CAE_SERVICE_NAME=cae-worker`, `CAE_DATABASE_URL` (the `cae_worker` role, created once with `backend/sql/worker_role.sql`), `CAE_REDIS_URL` (a `rediss://` URL), `CAE_SUPABASE_URL` is not needed; a shutdown grace period of at least 40 seconds; no health check (the worker serves no HTTP; `queue` and `worker` readiness on the API read its presence key). Rough connection budget: API about 10 Postgres connections and 4 Redis; worker about 5 and 4; Redis Cloud free allows 30.

## Phase 8 release notes

- Nothing new to configure. **Do not set any `CAE_NEO4J_*` variable on Render**: production has no graph database, and graph reads answer `GRAPH_UNAVAILABLE` (`not_configured`).
- The deploy applies migration `0007` (two columns with defaults and grants). The previous API keeps working against it.
- Rolling back to Phase 7.5 where graph jobs exist (none in production): finish or cancel them first. The old worker leaves them queued, and the old API counts them against the active-run limit.

