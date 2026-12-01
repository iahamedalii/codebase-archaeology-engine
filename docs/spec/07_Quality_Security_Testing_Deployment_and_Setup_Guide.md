# 07 — Quality, Security, Testing, Deployment & Setup Guide

**Project:** GitHub Codebase Archaeology Engine  
**Status:** Baseline operational guide; provider UI labels/limits must be rechecked at the time of setup.  
**Purpose:** Provide quality/security expectations, a practical integration setup sequence, local operating procedures, deployment steps and verification/runbooks.

## 1. Quality strategy

Testing is layered; no single test suite proves correctness.

| Layer | Purpose | Examples |
|---|---|---|
| Unit | Validate isolated logic | URL validation, IR, graph algorithms, state transitions, quota calculations |
| Parser/engine | Validate language extraction and analysis | AST fixtures, imports, symbols, unsupported syntax, findings |
| DB integration | Validate persistence, transactions, migrations and queries | PostgreSQL constraints, SQLAlchemy, Alembic |
| Graph integration | Validate projection and traversal | Neo4j constraints, duplicate retry, bounded expansion, deletion |
| Worker integration | Validate job execution and recovery | RQ dispatch, claim, cancel, retry, crash recovery |
| API | Validate HTTP contracts/authz | schemas, status codes, ownership, rate limits |
| Frontend | Validate interactions/state | loading, polling, cancellation, graph, forms, responsive |
| E2E | Validate system workflow | login → connect → analyze → result → search/graph → delete |
| Security | Validate threats and boundaries | SSRF, authz, secrets, path traversal, prompt injection |
| Performance/resource | Validate bounded behavior | large repo, many files, memory, disk, graph expansion, API latency |
| Operational | Validate deploy and recovery | readiness, logs, migration, restart, rollback, cleanup |

## 2. Test and CI requirements

### 2.1 CI pipeline

On pull request and relevant branch updates:
1. Check formatting.
2. Run lint.
3. Run static type checks where applicable.
4. Run backend unit tests.
5. Run engine fixtures/tests.
6. Run frontend tests.
7. Run API/integration tests using managed CI services or containers where feasible.
8. Run build.
9. Run dependency/security checks.
10. Upload test/build evidence and artifacts when useful.

CI must not use real private repositories, production secrets or live AI calls by default. Use fixtures, mocked providers and dedicated test accounts/services only when necessary.

### 2.2 E2E test repository set

Maintain controlled repositories or fixture folders with:
- Each supported language and mixed-language repository.
- Import/dependency relationships and reverse dependencies.
- Cycle examples.
- Nested modules and classes/functions.
- Candidate unused symbols (including false-positive examples).
- Architectural boundary crossings.
- History change examples.
- Unsupported/dynamic constructs.
- Syntax errors and partial parsing.
- Generated/vendor/binary/large files.
- Submodule and LFS pointer examples.
- Symlink/path traversal and malicious archive tests.

Expected results should be explicitly maintained; tests must not infer success from a nonempty result.

## 3. Security model and threat review

### 3.1 Threats
- Unauthorized private repository access.
- Cross-user analysis/job/conversation/result access.
- GitHub token/key leakage.
- SSRF through URL or redirect handling.
- DNS rebinding and private-address resolution.
- Archive extraction path traversal, symlink escape and filesystem abuse.
- Resource exhaustion (large repository, history, file, parse, graph, queue, API or AI context).
- Malicious source content and prompt injection.
- SQL/Cypher injection.
- Secrets in logs/errors/config/source control.
- Webhook forgery/replay if webhooks are introduced.
- OAuth state/callback abuse.
- Unsafe deletion and cross-store inconsistency.
- Dependency/build supply-chain risk.

### 3.2 Required controls
- Server-side authorization for every resource and action.
- Least-privilege GitHub App permissions.
- Secret manager/environment variables; secret rotation procedure.
- OAuth state validation and supported PKCE/session protections.
- SSRF allowlisting, safe DNS/redirect handling and transport restrictions.
- Temporary checkout isolation, path normalization, symlink handling and cleanup.
- No routine execution of repository code.
- Bounded file, repository, history, parse, graph, memory, disk, time, queue and AI context.
- Parameterized SQL and Cypher; allowlisted graph relationship/query types.
- Sanitized error messages and protected logs.
- Rate limits for anonymous and registered users.
- AI input/data separation, injection tests and reference validation.
- Dependency scan and patching process.
- Deletion/cleanup reconciliation.

## 4. Setup sequence — before implementation needs each service

> This guide is deliberately step-by-step but provider menus and callback routes will be confirmed in the actual implementation. Never paste a secret into chat, screenshots, Git or a public issue. Use the project's `.env.example` as the source for exact variable names once the builder has created it.

### Step 0 — Prepare accounts and a safe workspace

1. Create or select a GitHub account/repository for the project.
2. Create accounts only for providers that are needed in the current phase; avoid creating all resources immediately if free tier expiry or billing is a concern.
3. Use a password manager to store credentials, API keys and app private keys.
4. Enable account MFA where offered.
5. Create a separate project/workspace for development, and never use production credentials in local tests.
6. Keep a provider inventory: provider, purpose, account, resource name, region, billing/free-tier limits, credential owner and deletion procedure. Do not store secret values in the inventory.
7. Before enabling paid services, confirm the cost and resource limits. Free tiers and trials change.

### Step 1 — Install local tools

At the phase where the builder finalizes versions, install:

- Git (and verify `git --version`).
- Node.js LTS and npm (verify `node --version`, `npm --version`).
- Python version chosen and pinned by project (verify `python --version`/`python3 --version`).
- Docker Desktop or compatible Docker Engine + Compose (verify `docker --version` and `docker compose version`).
- VS Code or another editor of choice.
- Optional: GitHub CLI, only if the workflow uses it.

Do not install arbitrary versions from blog posts; the builder will specify exact supported version ranges in `.tool-versions`/runtime files/README as appropriate. Do not run untrusted install scripts from a repository.

### Step 2 — Create Supabase project and configure Auth

1. Sign in to Supabase and create a project with a clear development name.
2. Choose region based on application/provider latency and data-location requirements; record the choice.
3. Save the project URL and public client key as documented by Supabase; these are configured separately from service-role keys.
4. Never expose a service-role key in the frontend, repository, chat or screenshots.
5. Open Authentication settings and inspect the site's URL and allowed redirect URLs. Configure the development frontend URL (the exact URL/port is set by the builder, commonly a localhost origin) and future deployment URL only when available.
6. Enable the Google provider if Google login is implemented. Create/configure its OAuth credentials following Supabase's official guide. Copy the provider callback URL from the dashboard; do not guess it. Configure provider callback and application redirect allowlist.
7. Enable GitHub provider for identity login if needed. **This uses a GitHub OAuth App/provider credential flow, not the repository-access GitHub App.**
8. Follow Supabase's current GitHub provider instructions: retrieve the Supabase Auth callback URL from the dashboard; register the OAuth application on GitHub with the correct homepage and authorization callback URL; copy Client ID and Client Secret into the Supabase provider configuration; enable the provider; save.
9. Leave device flow disabled unless a separately approved CLI workflow needs it.
10. Test sign-in, sign-out, expired session and callback redirects in local development.
11. Verify the API can validate the session token and that `/users/me` returns the expected local account mapping.
12. Test that a user cannot read another user's resource.

**Important separation:** Supabase Auth GitHub provider handles user identity. A GitHub App installation is separately configured in Step 3 to grant repository access.

Official setup references to recheck:
- Supabase GitHub Auth: https://supabase.com/docs/guides/auth/social-sign-in/auth-github
- Supabase Auth provider and redirect configuration docs in the current dashboard.

### Step 3 — Create the GitHub App (repository access)

Perform this when the private repository acquisition phase begins, preferably in a dedicated development app before any public launch.

1. In GitHub, navigate to Developer settings → GitHub Apps → New GitHub App (current UI may vary).
2. Give the App a distinct name and short description that identifies the Codebase Archaeology Engine.
3. Set the homepage URL to the local or deployed application URL as appropriate.
4. Configure the callback URL(s) only after the backend callback route is finalized. Use the exact callback URL from the builder's setup instructions. Do not use a wildcard callback unless explicitly justified and reviewed.
5. If the installation/user authorization flow requires a setup URL, set the exact route documented by the implementation; otherwise leave it unused. The setup URL and authorization callback are not interchangeable.
6. Choose **only** the repository permissions the implemented features require. Initial proposed baseline: Repository Contents — Read-only; Metadata — Read-only. Verify current GitHub permission mapping and whether additional permissions are required for any API used. Do not request write permission unless a feature and approved ADR justify it.
7. Do not enable organization/account permissions without a documented requirement.
8. Webhook activation is optional for the initial product. If the builder elects to use webhooks, it must document required events, signature validation, secret handling, delivery deduplication and replay defenses. Otherwise keep webhook functionality disabled.
9. Choose installation availability (only on the developer account during testing, or broader when intentionally preparing a public app). Keep it private during early testing where appropriate.
10. Create the App and record its App ID and Client ID as non-secret identifiers.
11. Generate a private key. Download it once and store it in the password manager or secure secret store. Never commit it or paste it into chat.
12. Configure the backend's required environment variables (exact names supplied by `.env.example`); store private key file or secret safely, not in a public frontend variable.
13. Install the App on a test account and select only the intended test repositories.
14. Verify installation callback, installation ID mapping, token minting, repository listing and read-only acquisition.
15. Test uninstall/revocation and permissions removal. New private acquisition must fail safely.
16. Verify logs do not contain private key, installation token or authorization code.

Official GitHub references to recheck:
- Register GitHub App: https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app
- Permissions: https://docs.github.com/en/apps/creating-github-apps/setting-up-a-github-app/choosing-permissions-for-a-github-app
- User access token: https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app
- Callback URL: https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app/about-the-user-authorization-callback-url

### Step 4 — PostgreSQL and migrations

1. Choose the development database: local Docker Postgres or the project's hosted Postgres configuration. The architecture should support local reproducibility.
2. If using Supabase hosted PostgreSQL, locate the current connection details and use the connection type appropriate to the runtime/provider (direct or pooled); verify connection restrictions and TLS requirements.
3. Copy the database connection string into the backend environment. Treat it as a secret; never place it in frontend environment variables or source control.
4. Confirm connection using the documented command/test.
5. Run Alembic migration command supplied by the project (for example, the project's documented migration script—not an improvised command).
6. Verify schema version and required constraints/indexes.
7. Run migration tests from an empty DB and a supported upgrade path.
8. Use a separate test database; do not run test cleanup against production.
9. Configure backups/retention when the hosted environment requires it; confirm how deletion and restoration work.

### Step 5 — Redis and RQ

1. Choose local Redis-compatible service for development or the selected managed provider.
2. Create a dedicated development instance/namespace and note host, port, TLS requirements and password.
3. Configure Redis connection URL in backend/worker environment only.
4. Confirm connection using the project's health/diagnostic command.
5. Start the API and worker separately.
6. Enqueue a test job, confirm it appears/executes, and verify durable job state in PostgreSQL.
7. Stop the worker, enqueue a job, restart it and verify recovery.
8. Test retry/cancel and ensure secrets are not logged.
9. Set Redis expiration and memory policies according to queue/cache requirements; avoid placing canonical records in Redis.

### Step 6 — Neo4j Aura (or approved local equivalent)

1. Verify current AuraDB Free availability, limitations, data region and deletion behavior; free-tier offerings change.
2. Create a development instance only when graph integration phase begins.
3. Set a strong database password and save it securely.
4. Copy the exact connection URI and credentials from the console.
5. Configure the backend/worker environment; never expose Neo4j credentials in the browser.
6. Verify connection from backend using the documented driver.
7. Create required constraints/indexes using the migration/setup script.
8. Run a test projection and bounded traversal.
9. Verify analysis namespace isolation, idempotent retry and deletion.
10. Confirm instance cost, idle/retention behavior and backup policy before use beyond testing.

Official reference: https://neo4j.com/docs/aura/

### Step 7 — xAI API key and model decision

1. Create or access an xAI API account and team console.
2. Confirm API billing/credits, available models, region and usage limits before creating requests.
3. Create an API key with the appropriate scope if available.
4. Store the key in backend/worker secret configuration only; never frontend or Git.
5. Confirm the current API model list and pricing from official docs/console. The initial candidate is the current code-capable Grok model; **the exact model ID is not permanently fixed by this document**.
6. Evaluate candidate models on a small, representative set of repository questions (dependency explanation, symbol flow, change impact, cycle explanation, uncertainty question) for answer quality, citation correctness, latency, token usage, cost and injection resilience.
7. Record the selected model ID, API endpoint/SDK, request limits, pricing snapshot, reasoning settings, timeout and prompt version in an ADR and environment configuration.
8. Test rate-limit/timeout/provider-unavailable behavior using mocked responses where possible; avoid uncontrolled live testing.
9. Set application quota/cost guardrails and monitor usage.
10. Disable provider built-in tools (web search, X search, code execution, etc.) unless a separately approved feature requires them. Initial repository Q&A should rely on application-retrieved analysis context.

Official references to recheck:
- Models: https://docs.x.ai/developers/models
- API overview: https://docs.x.ai/overview
- Pricing: https://docs.x.ai/developers/pricing
- Rate limits: https://docs.x.ai/developers/rate-limits
- Function calling (only if later needed): https://docs.x.ai/developers/tools/function-calling

### Step 8 — Frontend environment and local application

1. Clone the project repository.
2. Read README, setup guide, `.env.example` and current phase instructions before running commands.
3. Install pinned dependencies with the documented package manager and lockfile.
4. Copy `.env.example` to the appropriate local environment file (never commit it).
5. Populate only the required local values for the phase. Use public client keys only in frontend variables; no private secrets.
6. Start local services using the documented Compose/run command.
7. Start backend API and worker using separate commands/processes.
8. Start frontend dev server.
9. Verify API health, frontend routing, auth flow and integration status.
10. If a command fails, capture terminal output (redact secrets), environment version and phase; report it instead of improvising a destructive fix.

### Step 9 — Deployment providers (provisional topology)

The initial deployment direction is:
- Frontend: Vercel or approved static/web provider.
- API: Render Web Service or approved container host.
- Worker: Render Background Worker or approved host supporting long-running worker process.
- PostgreSQL/Auth: Supabase (or approved equivalent).
- Graph: Neo4j Aura (or approved equivalent).
- Redis/RQ: Redis Cloud or approved Redis-compatible service.
- CI/CD: GitHub Actions.
- AI: xAI API.

**Do not assume every provider has a free tier for the required service.** Free tiers, workers, memory, sleep, connection limits, credits, regions and pricing can change. Verify immediately before deployment and obtain approval if cost or topology changes.

#### 9.1 Frontend deployment
1. Create a deployment project linked to the repository.
2. Set framework/build/output settings according to Vite and the builder's deploy config.
3. Configure frontend environment variables for the public app/API URL and Supabase public client configuration only.
4. Add local, preview and production redirect/origin settings to Supabase Auth.
5. Deploy a preview, test login and API access, then promote/merge as documented.
6. Verify browser console/network logs do not reveal secret values.

#### 9.2 API deployment
1. Create web service/container from the repository.
2. Set build/start commands from the project's deployment files; do not manually guess commands.
3. Configure environment variables and secrets for Postgres, Redis, Supabase token validation, GitHub App, Neo4j, CORS/allowed origins and logging.
4. Configure health and readiness endpoints, resource limits and timeout behavior.
5. Run migrations as a controlled release step.
6. Deploy and test auth, repository access, job submission and health.
7. Review logs and service metrics; redact sensitive data.

#### 9.3 Worker deployment
1. Create a separate worker service using the same codebase/image and worker entrypoint.
2. Configure worker environment variables (DB, Redis, GitHub App, Neo4j, storage/resource limits and secrets).
3. Set concurrency, timeout, memory and shutdown behavior based on resource tests.
4. Deploy worker and verify queue claim/heartbeat.
5. Test job failure, retry and cancellation.
6. Confirm worker logs and API status reflect the same durable job.

#### 9.4 Managed service setup
- Supabase: auth redirect URLs, provider credentials, DB connection/SSL/pooling and backups as applicable.
- Redis: TLS/password, capacity, expiry, queue recovery.
- Neo4j: constraints, connection URI, access, data lifecycle.
- xAI: key, model ID, quotas, monitoring and billing controls.

#### 9.5 CI/CD secrets
- Secrets are added through provider/GitHub Actions secret management, not repository files.
- Use separate preview/dev/prod credentials.
- Minimize secret scope and rotate if exposed.
- CI should not run against private user repositories or live provider APIs unless explicitly designed and approved.

### Step 10 — Deployment smoke test

After a release, verify in this order:
1. Frontend reachable and correct environment.
2. API health and readiness.
3. Authentication login/logout.
4. `/users/me` and authorization boundary.
5. GitHub App connection and repository listing (test account only).
6. Public repository submission.
7. Queue/worker claim and status polling.
8. Acquisition commit hash and exclusions.
9. Analysis result persistence.
10. Graph projection and bounded graph query.
11. Search/symbol/findings.
12. Cancellation and retry.
13. AI assistant with one representative question (if enabled), evidence links and usage record.
14. Deletion and cleanup.
15. Logs, metrics, resource use, costs and no secrets.

## 5. Local runbook (template to be finalized in repository)

Exact commands are created by the builder and placed in README. The operating sequence should be:

1. Verify runtime versions.
2. Configure local environment file.
3. Start Postgres, Redis and Neo4j (or approved hosted/local combination).
4. Run migrations.
5. Start Flask API.
6. Start RQ worker in a separate terminal.
7. Start React frontend.
8. Login and verify connection status.
9. Submit a controlled repository fixture.
10. Inspect job state and worker logs.
11. Explore result, graph and search.
12. Test cancel/retry.
13. Stop processes gracefully.
14. Clean local temporary workspace and test data according to documented scripts.

## 6. Troubleshooting checklist

| Symptom | Check |
|---|---|
| Login redirect fails | Provider callback URL, Supabase allowed redirects, OAuth client credentials, local origin, state/session |
| API returns 401 | Token expiry, token validation config, frontend session, clock, provider redirect |
| Private repo unavailable | GitHub App installed on repo/account, permissions, installation ID, token expiry, access revocation |
| API accepts job but it stays queued | Redis connectivity, worker running, queue name, dispatch intent, worker logs |
| Worker claims but job stalls | stage logs, heartbeat, timeout/resource limits, dependency connectivity, cancellation state |
| PostgreSQL connection fails | URL, SSL/pool settings, service status, network restrictions, connection limit |
| Neo4j graph absent | connection URI, credentials, constraints, projection state, worker logs, graph namespace |
| Graph duplicates | stable IDs/constraints, projection retry, migration and MERGE semantics |
| AI unavailable | key, model ID, quota/billing, provider status, 429/timeout, server-side configuration |
| Analysis is partial | parser support, exclusions, file limits, syntax errors, submodule/LFS and coverage report |
| Temp files remain | cleanup status, worker crash, workspace ownership/age, retryable cleanup record |
| Deploy works but local fails | environment variable differences, runtime versions, local service config, redirect URL |

Never paste credentials or complete private repository source into diagnostic chat. Redact environment variables, authorization headers, tokens, keys, connection strings and personal data.

## 7. Observability and operational monitoring

- Structured logs with timestamp, level, service, correlation ID, job ID, analysis ID and stage where safe.
- No secrets, full authorization headers or unnecessary source excerpts in logs.
- Health endpoint: process is alive; readiness endpoint: required dependencies/config are available for intended operation.
- Metrics: queue length/age, job durations/failure/retry, worker count, resource usage, DB/graph latency, API error rates, AI usage/cost if available.
- Alerts are appropriate for a portfolio-scale project and should avoid paid tooling unless approved.
- Operational dashboard may be simple provider metrics/logs initially; do not create a complex observability stack without need.

## 8. Release and recovery runbook

1. Review release scope and tests.
2. Check migrations and compatibility.
3. Confirm provider resources/secrets/limits.
4. Deploy API and worker versions according to compatibility plan.
5. Apply migrations.
6. Run smoke tests.
7. Monitor job processing, errors and resource use.
8. If rollback: redeploy previous compatible code/config, assess whether migration is backward-compatible; do not blindly reverse data migrations.
9. If worker queue has stale jobs: inspect authoritative PostgreSQL state, reconcile dispatch and retry only safe work.
10. If graph projection fails: preserve PostgreSQL result; repair projection from persisted records where possible.
11. If secrets are exposed: revoke/rotate, assess access, clean repository/history where appropriate and document incident.
12. If deletion fails: preserve cleanup intent and retry safely; verify both DB and graph plus temporary workspace.

## 9. Cost and provider review

Before public release and periodically:
- Recheck free tier and pricing for web/worker, DB, Redis, graph, bandwidth, storage, sleep and trial expiry.
- Estimate resource use using controlled repositories.
- Review xAI token usage and model pricing.
- Set quotas and alerts/limits.
- Avoid paid resources unless the user approves.
- Record provider lock-in and migration options.

## 10. Security acceptance checklist

- [ ] Authentication tokens validated server-side.
- [ ] Resource-level authorization and cross-user tests pass.
- [ ] GitHub App least privilege and installation scope verified.
- [ ] Secrets absent from source, logs and frontend.
- [ ] OAuth state/callback protections verified.
- [ ] SSRF/redirect/private-address defenses tested.
- [ ] Path traversal, symlink, archive and temporary workspace tests pass.
- [ ] Repository content is never routinely executed.
- [ ] Resource limits are configurable and enforced.
- [ ] SQL/Cypher injection and graph expansion controls tested.
- [ ] Prompt injection, evidence validation and context limits tested.
- [ ] Quota and rate limits tested under concurrency.
- [ ] Deletion and cross-store cleanup are retryable.
- [ ] Dependency scanning and patch plan documented.
- [ ] User privacy, retention and provider-sharing disclosure is clear.

## 11. Setup guide maintenance

During implementation, replace illustrative setup steps/commands with actual tested steps, exact environment variable names (without secret values), current callback URLs, deployment configuration and screenshots only where useful. The builder must update this document or a linked operations guide after any integration change. A setup instruction is not considered complete until the user can follow it and the verification step succeeds.
