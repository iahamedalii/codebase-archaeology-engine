# 09 — Project Status & Continuity

**Project:** GitHub Codebase Archaeology Engine  
**Document status:** Living status file. Phase 0 APPROVED (2026-12-01). Phase 1 APPROVED (2026-12-04, D-035). **Phase 2 IMPLEMENTED; final deployment verification and user approval pending.** Phase 3 not started.
**Last checkpoint:** 2026-12-07 (Phase 2 delivered 2026-12-05; control-socket error corrected 2026-12-06, D-038; smoke-test false failure corrected 2026-12-07, KI-15).
**Purpose:** Durable continuity file for future builder/assistant sessions. Update it after every phase, major decision, setup event or verified test.

**Baseline:** the original pre-implementation version of this file had SHA-256 `6fbe09f4cf3d3481a6017a89b8b00f79a26bcc52d0d9f5335b086d2658b651c6`.  
**Location note:** this file replaces the Project Knowledge copy of Document 09; re-upload it there after each phase (ADR-0002). Detail lives in `docs/tracking/`.

## 1. Current project state

- **Project:** GitHub Codebase Archaeology Engine (portfolio/learning project). Repository name `codebase-archaeology-engine`; no license by decision. Specification package unchanged (`docs/spec/`); approved decisions overlay it (`docs/DECISION_LOG.md`, `docs/tracking/SPEC_AMENDMENTS.md`).
- **Current phase:** **Phase 2 - Early deployment and CI/CD groundwork: IMPLEMENTED**, not yet approved. Local Windows checks have passed (145 backend tests passed, one platform-specific Gunicorn runtime test skipped, and 32 frontend tests passed). Docker verification has been performed. The Render API is deployed and healthy; its health, readiness and CORS checks passed against the live service. The Cloudflare token and GitHub `production` environment (three secrets and three variables) are configured, but the Cloudflare frontend has not yet been deployed and the manual GitHub Actions deployment workflow has not yet been executed. The first live smoke-test run passed all nine API/CORS checks; its four frontend checks failed because the frontend was not deployed yet. The corrected full smoke test and real-browser inspection remain pending. The proxy-chain procedure remains pending (KI-07, KI-09). Phase 3 has not started and will not until you approve Phase 2.
- **Completed phases with approval evidence:** Phase 0, approved 2026-12-01 (D-025). Phase 1, approved 2026-12-04 after your Windows, Docker, browser and CI verification (commit `34e517d` on `main`, D-035). Phase 2 plan and decisions D-029 to D-034 approved 2026-12-05; implementation authorised the same day.
- **What exists now:** everything from Phase 1, plus: exact-origin CORS (`backend/app/api/cors.py`), `CAE_TRUSTED_PROXY_COUNT` (default 0) with a temporary forwarded-header diagnostic, `/api/v1/health` reporting the build `commit`; `backend/gunicorn.conf.py` (binds `$PORT`, maps `RENDER_GIT_COMMIT`); `render.yaml` (free, Singapore, auto-deploy off); `frontend/wrangler.jsonc` and `public/_headers` (Cloudflare Workers Static Assets, assets only); a demo-tier hosting notice, a "waking up" explanation and a Build line in the frontend; `.github/workflows/deploy.yml` (the only deployment path: manual, approved, on `main`) and an extended `ci.yml` (reusable, container started the Render way, deployment-configuration job); `scripts/smoke_test.py`, `probe_proxy_chain.py`, `analyze_proxy_logs.py`; guard tests over the deployment files. Sandbox/Linux evidence records 146 backend and 32 frontend tests passing. Your Windows verification recorded 145 backend passed, one platform-specific test skipped, and 32 frontend passed. The Render API is deployed; the Cloudflare frontend is not yet deployed. Still no authentication, database, queue, graph, AI or analysis code.
- **Decisions in force:** D-001 to D-038. Phase 2: D-029 (cost policy: nothing paid or usage-billed without your explicit approval; supersedes the cost posture of D-015), D-030 (Cloudflare Workers Static Assets), D-031 (Render Free, temporary, reassess before Phase 5 and before external-user features), D-032 (exact-origin CORS; trusted proxy count 0 until established), D-033 (one manual approved deploy workflow), D-034 (one environment, limits disclosed), D-035 (Phase 1 approval; project purpose and standards), D-036 (delegated choices), D-037 (governed tooling change), D-038 (gunicorn control socket disabled after your Docker verification found an error in the container log; KI-14). ADR-0001 to ADR-0012 all Accepted; amendments AM-01 to AM-10. Earlier decisions stand: ZIP workflow with you owning Git and GitHub (D-019); registration required for any analysis (D-021); quota policy (D-022); retention rules (D-013).
- **Project purpose and standards (D-035):** a learning, real-use and portfolio project that friends use and recruiters may inspect; no mocks, fakes or placeholders; real integrations, health checks, logging and tests; limitations always documented; essential quality is not traded for a free tier; no enterprise over-engineering, but nothing that has to be undone later.
- **Open items:** finish reviewing and updating the current documentation changes; commit and push them; confirm CI passes for the pushed commit; run the manual GitHub Actions Deploy workflow on `main` and approve the `production` environment when prompted; deploy the Cloudflare frontend through that workflow; pass all 13 live smoke checks; inspect the deployed site in a browser; then explicitly approve Phase 2. Rollback rehearsal is optional/recommended. Before Phase 5: the hosting decision gate (D-031) and proxy-chain procedure (KI-09). Later: P-007 (Phase 3), P-013 (Phase 6), P-012 (Phase 8). Known issues: `docs/tracking/KNOWN_ISSUES.md` (KI-01 to KI-15).
- **Workflow:** you own all Git and GitHub operations; the builder delivers a ZIP without `.git` and secrets each phase; you give the builder the latest snapshot at each phase start (ADR-0002).
- **Environment:** Windows 11; Git 2.51.0, Python 3.13.7, Node v22.19.0, npm 11.8.0, Docker 29.2.1, Compose v5.0.2, WSL2 (Ubuntu); Docker and GitHub Actions verified by you for Phase 1. Builder sandbox: Python 3.12.3 (and 3.13.18 via uv), Node 22.23.5, no Docker, no browser, no access to provider dashboards.

## 2. Specification package

| # | Document | Status |
|---|---|---|
| 01 | Master PRD | Present; copied to `docs/spec/`, checksummed |
| 02 | System Architecture & Technical Design | Present; copied to `docs/spec/`, checksummed |
| 03 | System Flows & Workflow Specification | Present; copied to `docs/spec/`, checksummed |
| 04 | Data, API & Integration Contracts | Present; copied to `docs/spec/`, checksummed |
| 05 | UI/UX & Design Constitution | Present; copied to `docs/spec/`, checksummed |
| 06 | Implementation Roadmap & Acceptance Gates | Present; copied to `docs/spec/`, checksummed |
| 06a | Roadmap Audit Addendum | Present; supplements 06 (ADR-0001); copied to `docs/spec/`, checksummed |
| 07 | Quality, Security, Testing, Deployment & Setup Guide | Present; copied to `docs/spec/`, checksummed |
| 08 | AI Builder Master Instructions | Present; copied to `docs/spec/`, checksummed |
| 09 | Project Status & Continuity | This file (living) |

Documents 01 and 02, flagged in the original checkpoint as needing confirmation, are present in Project Knowledge and were copied verbatim. The PRD's reference to an "Integration Strategy & Dependency Map" has no matching document (SI-01). Twenty conflicts, gaps and risks are recorded in `docs/tracking/SPEC_ISSUES_REGISTER.md`.

## 3. Product scope

### Included
- Repository overview and structure.
- File/module inventory and supported-language detection.
- Symbols, classes, functions and relationships.
- Dependency/import graph and reverse dependencies.
- Circular dependency detection.
- Potential unused/dead-code candidates with uncertainty.
- Evidence-based architecture grouping and boundary findings.
- Bounded repository evolution/history.
- Repository-scoped search and navigation.
- Architecture graph and reports.
- Contextual AI Q&A grounded in analysis and references.
- Public-repository preview and registered-user workflows.
- GitHub App for scoped private repository access.
- Persisted, version-aware analysis results.

### Excluded unless explicitly approved
- Security scanning as primary product.
- Routine execution of repository code, scripts, build systems or tests.
- Automatic refactoring or code modification.
- Code generation.
- IDE replacement.
- Microservices, Kubernetes and elaborate infrastructure.
- Billing/subscription platform.
- Unbounded analysis or full clone/history for every repository.
- Recursive submodule retrieval or LFS object retrieval initially.
- Arbitrary AI tools, web/X search or code execution in initial repository Q&A.

## 4. Languages

Initial five:
- Python
- JavaScript
- TypeScript
- Java
- C++

Support level and coverage limitations must be documented per language. Parser extraction does not imply complete semantic/call-graph analysis.

## 5. Architecture baseline

- **Architecture:** modular monolith; API and background worker deployed as separate processes/services.
- **Backend:** Flask/Python.
- **Frontend:** React + TypeScript + Vite + Tailwind CSS; minimal, restrained interface.
- **Auth:** Supabase Auth (Google/GitHub identity); server-side token validation.
- **Private repository access:** GitHub App; distinct from GitHub login.
- **PostgreSQL:** authoritative app and analysis records/results.
- **Neo4j:** analysis-scoped graph projection/traversal.
- **Redis/RQ:** queue, coordination, rate limiting and justified cache.
- **AI provider:** xAI API initial candidate; exact model chosen after current documentation and representative evaluation.
- **Deployment direction (updated by AM-10):** Cloudflare Workers Static Assets for the frontend (D-030); Render free web service for the API, temporary for Phases 2 to 4 (D-031); the worker host is decided at the hosting gate before Phase 5 with measured needs and your approval of any cost; Supabase Postgres/Auth; Neo4j Aura; Redis-compatible managed service; GitHub Actions as the single deployment path (D-033). Provider/free tier/cost must be re-verified before each use.
- **Local development:** reproducible environment, Docker/Compose or documented services, separate API and worker.

## 6. Critical design decisions

- PostgreSQL is authoritative; graph is a rebuildable projection.
- Redis is not durable application state.
- Repository analysis is asynchronous.
- Job state is durable in PostgreSQL; duplicate delivery and worker recovery are handled.
- Analysis executions are versioned and not silently overwritten.
- Commit hash is immutable revision identity.
- Reopening a saved analysis does not consume a new analysis quota.
- Explicit re-analysis creates a new execution.
- Temporary repository workspaces are cleaned.
- Exclusions, parser coverage, unsupported files, submodules and LFS are reported.
- Routine analysis does not execute repository content.
- AI context is bounded and retrieved from persisted analysis; source is untrusted.
- Findings are evidence-based and uncertainty-aware.
- UI Design Constitution prohibits generic AI SaaS styling and unapproved decorative patterns.
- Builder implements one phase at a time, writes tests, documents, user runs/verification, approval before next phase.
- User decisions of 2026-12-01 (see `docs/DECISION_LOG.md`): capped source snippets only (no whole files); PostgreSQL authoritative with separately tracked graph projection; registration required to analyze (no anonymous analysis or preview), default two new analyses per rolling 24 hours with outcome-based accounting (before parsing refunded, after parsing begins charged, platform faults always refunded); disconnecting the GitHub App keeps saved analyses; GitHub App installation ownership validation is mandatory; no paid hosting yet; you own Git and GitHub and the builder delivers ZIPs without `.git`.

## 7. Backend and engineering learning objectives

The project should deliberately expose and explain:
- Flask application factory, modular architecture, service/repository layers, validation and error handling.
- REST API, OpenAPI, versioning, request/response contracts.
- Authentication versus authorization, OAuth, token validation, resource ownership.
- SQL, relational modeling, constraints, transactions, indexes, query optimization, ORM and Alembic.
- Redis, queues, RQ, producer/consumer, concurrency, idempotency, retries, cancellation, leases, graceful shutdown and recovery.
- Graph databases, Neo4j, Cypher, traversal, projection, indexes/constraints and cross-store consistency.
- Git revisions, commit identity, snapshots and bounded history.
- AST parsing, Tree-sitter candidate, IR, static-analysis limitations, evidence and heuristics.
- Frontend API/client/server-state patterns, polling, query cache and graph UI.
- Docker, environment configuration, CI/CD, deployment and observability.
- Security: SSRF, secrets, path traversal, resource exhaustion, injection, authorization, prompt injection.
- AI: retrieval/context assembly, RAG, token budgets, provider abstraction, model selection, grounding, evaluation, usage/cost and failure handling.

The AI builder must explain relevant concepts during implementation and provide a phase walkthrough; the user is not expected to write the code manually.

## 8. AI assistant baseline

- Repository analysis context only; not arbitrary access to all source.
- Retrieval from PostgreSQL/Neo4j as appropriate, bounded and analysis-scoped.
- Grounded answer with validated file/symbol/finding references.
- Prompt-injection defense: repository content is data, not instructions.
- Initial provider candidate xAI API; model ID configurable and evaluated.
- No built-in provider tools or code execution initially.
- Cost/usage limits and privacy disclosure.
- Conversation and analysis ownership checks.
- Provider timeout, rate-limit and failure handling.

## 9. Setup and integration checklist

Setup is phase-based; do not create or expose credentials prematurely.

- [x] Git repository and development workspace (yours).
- [x] Git, Node, Python, Docker/Compose installed (your report, 2026-12-03). Pinned ranges: Python 3.12-3.13, Node 22.13+ or 24+ (ADR-0008). Editor: your choice.
- [ ] Supabase project, Auth, provider callback and redirect URLs.
- [ ] Google provider credentials if implemented.
- [ ] GitHub OAuth provider credentials for identity login (separate from App).
- [ ] GitHub App, minimal read permissions, callback/setup URL, private key, test installation.
- [ ] PostgreSQL connection, migrations and test DB.
- [ ] Redis-compatible service, RQ, queue and worker.
- [ ] Neo4j Aura/local, credentials, constraints and test projection.
- [ ] xAI API account/key, model evaluation and quota/cost guardrails.
- [x] GitHub Actions CI runs on push (your report, 2026-12-04).
- [x] Cloudflare account, workers.dev subdomain, account ID and scoped API token configured (no payment method); token and account ID stored as GitHub `production` environment secrets. Frontend deployment still pending.
- [x] Render account and `cae-api` service deployed; API health/readiness and CORS verified. Auto-Deploy remains Off; deploy hook stored as GitHub `production` environment secret.
- [x] GitHub `production` environment configured with reviewer, `main` deployment branch rule, three secrets and variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`.
- [ ] Run the approved GitHub Actions deployment workflow; deploy Cloudflare frontend; pass all 13 live smoke checks and inspect in browser. Rollback rehearsal recommended.
- [ ] Proxy-chain procedure (section 8) before Phase 5.
- [ ] Worker deployment: decided at the hosting gate before Phase 5 (D-031).
- [ ] Setup and operations instructions verified by user.

Do not place actual credentials in this file or chat. Use secret manager/environment configuration.

## 10. Implementation phase order

0. Repository and decision baseline.
1. Local skeleton and reproducibility.
2. Early deployment and CI/CD groundwork.
3. Authentication and account boundary.
4. PostgreSQL data foundations and migrations.
5. Background job/worker lifecycle.
6. Repository acquisition.
7. Analysis engine foundations and five-language adapters.
8. Persisted analysis and Neo4j projection.
9. Core workspace UI.
10. Graph, search and navigation.
11. Findings, architecture and history.
12. AI assistant.
13. QA/security hardening.
14. Release, deployment and portfolio.

One phase at a time. Approval gate before proceeding.

## 11. Builder reporting contract

At each phase:
- Inspect existing state before implementing.
- Implement only the approved phase.
- Write and run tests where possible; never fake test evidence.
- Provide exact user verification commands and expected results.
- Explain concepts and trade-offs.
- Update docs, `.env.example`, ADRs and this status file.
- Report changed files, tests, issues, limitations and next step.
- Ask for approval before advancing.

## 12. Current next steps

1. Finish updating and reviewing the Phase 2 documentation in the local repository; do not push until the related documents are consistent.
2. Commit and push the reviewed working-tree changes. Confirm the GitHub Actions CI workflow passes for that commit.
3. Open GitHub Actions → Deploy, run the manual workflow on `main`, and approve the `production` environment when GitHub requests approval. The workflow will deploy the Render API at the selected commit, deploy the Cloudflare frontend, and run the integrated smoke test. Do not deploy Cloudflare separately.
4. Confirm all 13 live smoke checks pass and inspect the deployed frontend in a browser, including its demo-tier notice and Build commit. Confirm Render Auto-Deploy remains off and Cloudflare Git integration remains disconnected. Stop if any paid upgrade or payment method is requested.
5. Optionally rehearse a rollback (`PHASE_2_VERIFICATION.md` F).
6. Review the evidence and explicitly approve Phase 2 before starting Phase 3. The builder does not start Phase 3 before that.

## 13. Status updates

| Date | Phase | Status | Evidence / next step |
|---|---|---|---|
| 2026-11-30 | Specification package | Checkpoint | Documents 03-09 generated; start Phase 0 after package review |
| 2026-11-30 | Phase 0 | Executed, awaiting approval | First archive (obsolete: it contained `.git`); TE-002 to TE-004 |
| 2026-12-01 | Phase 0 | Revised after user decisions | ADR-0003 to ADR-0006, D-005 to D-017, amendments AM-01 to AM-08 |
| 2026-12-01 | Phase 0 | Consolidated | ADR-0001 approved; ZIP workflow (D-019); P-014 obsolete (D-020); registration (D-021); snapshot tooling (TE-009); ZIP verified (TE-010) |
| 2026-12-01 | Phase 0 | **APPROVED** | D-022 (quota policy), D-023 (SI-01), D-024 (ADR-0002 wording), D-025 (approval); approved ZIP verified (TE-011, TE-012); Phase 1 waits for the user's setup and explicit go-ahead |
| 2026-12-03 | Phase 1 | Authorised | D-026; snapshot `03f91053...` verified (TE-013) |
| 2026-12-03 | Phase 1 | **IMPLEMENTED, awaiting your verification** | D-027, D-028, ADR-0007 to ADR-0009; sandbox checks TE-014 to TE-017, TE-020; Windows, Docker, CI and browser NOT RUN (TE-018, TE-019, KI-04) |
| 2026-12-04 | Phase 1 | **APPROVED** | Your verification: Windows 11, 53 tests, Docker Compose, browser, commit `34e517d`, CI green; D-035 |
| 2026-12-05 | Phase 2 | Hosting reassessed; plan approved | ADR-0010 to ADR-0012 drafted; D-029 to D-034 approved; implementation authorised |
| 2026-12-05 | Phase 2 | **IMPLEMENTED, awaiting your verification** | D-036, D-037, AM-10; sandbox checks TE-021 to TE-028; Docker, Render, Cloudflare, GitHub Actions, browser and the proxy-chain procedure NOT RUN (KI-07, KI-09) |
| 2026-12-06 | Phase 2 | **Corrected, still awaiting your verification** | Your Docker run found `Control server error ... /home/cae`; present since Phase 1; fixed by D-038 with real-process tests (TE-029, KI-14); ZIP re-issued; Docker rebuild NOT RUN by the builder, re-run `PHASE_2_VERIFICATION.md` B |
| 2026-12-07 | Phase 2 | **Second correction; deployment verification in progress** | Your first live smoke test exposed a false CORS failure caused by dropping repeated `Vary` headers; fixed with header combining and 16 regression tests (TE-030, KI-15). Live Render API/CORS checks subsequently passed (9 checks); four frontend checks were expected to fail because Cloudflare frontend was not deployed. GitHub `production` environment configured; manual deployment workflow not yet run. Phase 2 remains open |

## 14. Continuity details (Document 08 section 12)

- **Current architecture/decisions:** unchanged baseline plus amendments AM-01 to AM-10. ADR-0001 to ADR-0012 are Accepted. Phase 1 implemented the Flask application-factory layout (`config`, `observability`, `api`) and the frontend `app`, `features/system`, `lib/api` layout; Phase 2 added `api/cors.py`, `gunicorn.conf.py`, deployment files and scripts. Boundaries are in `docs/MODULE_MAP.md` and enforced by a backend test.
- **Pending setup credentials/resources (names only, no secrets):** Phase 2 provider setup is configured: Cloudflare account, `workers.dev` subdomain, `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`; Render `cae-api` service and `RENDER_DEPLOY_HOOK_URL`; GitHub `production` environment with `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER` and the required secrets. The Cloudflare frontend deployment remains pending. Later, in order: Supabase project, Google and GitHub login credentials (Phase 3), GitHub App, Redis, Neo4j, xAI key. See `docs/setup/PROVIDER_CHECKLIST.md`. No payment method may be added anywhere without your approval (D-029).
- **Tests and results:** `docs/tracking/TEST_EVIDENCE.md` TE-021 to TE-030. Sandbox/Linux: backend 146 passed on Python 3.12.3 and 3.13.18; frontend 32 passed; lint, types, format, build clean; `npm audit` 0 vulnerabilities; `actionlint` with shellcheck clean; guard tests mutation-checked. User's Windows `python scripts/dev.py check`: 145 backend passed, one Gunicorn runtime test skipped because Gunicorn is not installed in that environment, 32 frontend passed; Ruff, formatting, MyPy, TypeScript, ESLint, Prettier and production build passed. `verify_phase0.py`: 20 passed, 0 failed, 1 warning for expected uncommitted changes. Live Render smoke test: nine API/CORS checks passed; four frontend checks failed because frontend deployment is pending. Manual deployment workflow, full 13-check live smoke test, browser inspection and proxy-chain procedure remain pending.
- **Known issues:** `docs/tracking/KNOWN_ISSUES.md` KI-01 to KI-15 (KI-04, KI-14 and KI-15 closed); specification items in `docs/tracking/SPEC_ISSUES_REGISTER.md` (SI-03 resolved; SI-13 decided with a Phase 5 gate; SI-16 partly resolved; SI-17 partly answered).
- **Git state:** user's current local `main` includes the Phase 2 baseline commit `3de27d0` (`Implement Phase 2 deployment and CI/CD foundation`). Nine paths currently have uncommitted modifications: `backend/tests/test_deploy_scripts.py`, `scripts/smoke_test.py`, and seven documentation files. These changes have not yet been committed or pushed. Render's currently deployed API reports commit `3ad215a6e615ef5471b6f152e6363b79758d3ffb`; the deployment workflow will redeploy the pushed target commit when run.
- **Snapshot identity:** each ZIP contains `SNAPSHOT_MANIFEST.sha256`; `python scripts/snapshot.py verify` compares a folder with it. The Phase 2 ZIP hash and snapshot ID are in the delivery verification report delivered next to the ZIP (a ZIP cannot contain its own hash).
- **Files changed in Phase 2:** listed in `docs/tracking/phase-reports/PHASE_2_REPORT.md`.
- **Environment state:** the builder's sandbox does not persist between conversations; resume by uploading the latest snapshot and verifying it first.
- **Next exact step:** finish the remaining documentation updates (including this file), inspect the complete Git diff, run the final local verification, then commit and push. After CI passes, execute the manual GitHub Actions Deploy workflow, approve the `production` environment, deploy the Cloudflare frontend, pass all 13 live smoke checks and inspect the site. Phase 2 remains unapproved until you explicitly approve it. Before Phase 5: hosting decision gate and proxy-chain procedure.