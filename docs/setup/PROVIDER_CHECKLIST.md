# Environment and provider checklist

Answers Phase 0's "environment/provider checklist" deliverable (Doc 06 section 3) and Doc 07 section 4 step 0 (provider inventory). Do not store secret values here; names and facts only. Do not create paid resources or expose credentials before the phase that needs them (Doc 06 section 19). Facts marked *verified* were read from the cited page on 2026-11-30; provider pages change, so each is re-checked when the resource is created.

| # | Provider / tool | Purpose | Needed in | Facts verified in Phase 0 | Open risk | User action when needed |
|---|---|---|---|---|---|---|
| 1 | GitHub repository (remote) | Home of the project, later CI | Phase 0/1 | n/a | Name `codebase-archaeology-engine` approved; no license by decision (D-005, D-006) | Done: empty public repo exists (D-008). You own and manage it (D-019) |
| 2 | Local tools: Git, Python (pinned later), Node LTS, Docker | Local development | Phase 1 | Sandbox has Git 2.43, Python 3.12.3, Node 22, no Docker | Windows 11; Docker installed but unverified (D-007, SI-17) | Verify Docker (`LOCAL_ENVIRONMENT_PLAN.md`) |
| 3 | ~~Vercel~~ **Cloudflare Workers Static Assets** (D-030) | Frontend hosting | Phase 2 | Verified 2026-12-04 (see Phase 2 section below). Vercel Hobby is free but non-commercial personal use only; not used | Free plan hard limits to confirm at account setup | Create free account (no card); guided in `DEPLOYMENT.md` |
| 4 | Render web service (**Free, temporary**, D-031) | API hosting | Phase 2 to 4 | Workspace plans: Hobby $0, Pro $25/user/month (render.com/pricing.md). Free web services reportedly spin down after about 15 min idle (secondary sources, not confirmed on the official page) | Cold starts affect health checks and polling (SI-13) | Create account; guided later |
| 5 | Render background worker | Worker hosting | Phase 5 | Render's own article: background workers start at the Starter type, no Free tier. About $7/month Starter per secondary sources, unconfirmed | **Paid resource - needs your explicit approval (D-029); decide at the hosting decision gate before Phase 5 (D-031)** | Run the worker locally until a cost decision is made |
| 6 | GitHub Actions | CI | Phase 1-2 | not verified (SI-16) | - | None for Phase 1 smoke workflow beyond repo access |
| 7 | Supabase (Auth + Postgres) | Identity, authoritative DB | Phase 3-4 | not verified (SI-16) | Free-tier pausing, pooling, JWT validation method to verify | Create project; guided later |
| 8 | Google OAuth credentials | Google login via Supabase | Phase 3 | not verified | - | Guided later |
| 9 | GitHub OAuth App (login) | GitHub identity login via Supabase | Phase 3 | not verified | Must not be confused with the GitHub App (Doc 07 step 2) | Guided later |
| 10 | GitHub App (repository access) | Scoped private repository access | Phase 6 | not verified | Installation ownership verification (SI-12) | Guided later; private key never in chat |
| 11 | Redis Cloud (or local Redis) | RQ queue, rate limits | Phase 5 | Free plan: 30 MB, 30 concurrent connections, 5 GB/month bandwidth, 100 ops/sec ([Redis docs](https://redis.io/docs/latest/operate/rc/subscriptions/view-essentials-subscription/essentials-plan-details/)). No replication on free (secondary source) | Connection budget for API + worker (SI-15) | Create database; guided later |
| 12 | Neo4j AuraDB Free (or local Neo4j) | Graph projection | Phase 8 | Docs list 200,000 nodes and 400,000 relationships ([quotas](https://neo4j.com/docs/aura/quotas-and-limits/)); a marketing page still says 50,000 / 175,000, so confirm in console. Pauses after 3 days inactive (marketing page). Backups on Free documented inconsistently | Graph budget across saved analyses (SI-14); builder cannot run Neo4j here; Neo4j stays in the architecture (D-016) | Create instance; guided later |
| 13 | xAI API | AI assistant | Phase 12 | not verified (SI-16) | Model, pricing, limits, data handling to be evaluated | Create key; guided later; never paste the key in chat |

## Provider inventory template (Doc 07 step 0, item 6)

Keep this in your password manager or private notes, not in the repository: provider, purpose, account used, resource name, region, billing/free-tier limits, credential owner, deletion procedure.

## Sources read in Phase 0
- Render: https://render.com/articles/how-much-does-cloud-application-hosting-cost-for-small-businesses and https://render.com/pricing.md
- Neo4j: https://neo4j.com/docs/aura/quotas-and-limits/ and https://neo4j.com/free-graph-database/
- Redis: https://redis.io/docs/latest/operate/rc/subscriptions/view-essentials-subscription/essentials-plan-details/

## Verified in Phase 1 (2026-12-03)
- **GitHub Actions:** latest tags of `actions/checkout`, `actions/setup-node`, `actions/setup-python` are v7 (listed from the actions' GitHub repositories); their `action.yml` at v7 declares a Node 24 runtime and the inputs used (`node-version`, `python-version`, `cache`, `cache-dependency-path`). The workflow passes `actionlint` locally. Runner labels pinned to `ubuntu-24.04` and `windows-2025` because `ubuntu-latest` now points at a newer image. Public-repository minutes are free; no paid feature is used (D-015). **Execution of the workflow is not verified until you push.**
- **npm / PyPI:** versions and engine/peer constraints in ADR-0008 were read from the registries on 2026-12-03.
- **Not verifiable from the sandbox:** Docker Hub tags (`python:3.13-slim`); the first `docker build` on your machine is the check.

## Verified in Phase 2 (2026-12-04 and 2026-12-05, official pages; re-verify before relying on them)
- **Render free web service** (`render.com/docs/free`): spins down after 15 minutes without traffic and takes about a minute to wake; 750 free instance hours per workspace per month; ephemeral filesystem; can be restarted at any time; Render advises against free instances for production; no free background worker; a missing payment method suspends free services instead of billing them; free Postgres expires after 30 days. Paid: Starter $7 per service per month (always-on, 512 MB); Standard about $25 (2 GB); workspace Hobby $0 with bandwidth and build-minute allowances (pricing page).
- **Render deploy hooks** (`/docs/deploy-hooks`): a secret URL called with GET or POST; optional `ref=<commit>` deploys a specific commit. **Environment variables** (`/docs/environment-variables`): `RENDER_GIT_COMMIT` is available at runtime; `PORT` defaults to 10000 and services must bind `0.0.0.0:$PORT`. **Regions** (`/docs/regions`): Oregon, Ohio, Virginia, Frankfurt, Singapore; a service's region cannot be changed later. **Blueprint fields** used in `render.yaml` (`runtime`, `plan`, `region`, `branch`, `dockerfilePath`, `dockerContext`, `autoDeployTrigger`, `healthCheckPath`, `envVars` with `sync: false`) were confirmed in the Blueprint specification; the file itself was not validated by Render.
- **Cloudflare Workers Static Assets** (`developers.cloudflare.com/workers/static-assets/`): recommended for new projects over Pages; SPA mode `not_found_handling: "single-page-application"`; requests are billable only if a Worker script is invoked (assets-only deploys have none); `_headers` supported; Wrangler 4.171.0 requires Node 22.12+ and `deploy --dry-run` works without credentials (run locally). **Not verified:** Free-plan hard-stop behaviour, token permission minimum, dashboard rollback (confirm at account setup).
- **GitHub environments** (Docs, "Deployments and environments"): on GitHub Free, environment protection rules and secrets work for **public repositories only**; required reviewers, "prevent self-review" and deployment-branch restrictions are available there.
- **Excluded alternatives:** Fly.io Free plan launched 2026-11-23: $5 of monthly usage, card required, no hard cap (whole month moves to pay-as-you-go above $5). Cloud Run: free tier, but billing account required and no hard cap. Vercel Hobby: non-commercial only; forwards visitor IP on external rewrites and caches by upstream `Cache-Control`. Hetzner: price and availability volatile in 2026 (secondary sources). Prices from secondary sources are marked as such in ADR-0010.
- **Tooling:** `actionlint` 1.7.12 with `shellcheck` run locally on both workflows (clean). PyYAML 6.0.4 and Wrangler 4.171.0 added as locked development dependencies.

