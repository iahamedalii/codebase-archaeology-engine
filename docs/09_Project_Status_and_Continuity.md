# 09 — Project Status & Continuity

**Project:** GitHub Codebase Archaeology Engine (Product name: CodeAtlas)  
**Document status:** Living status file. Phase 0 APPROVED (2026-12-01, D-025). Phase 1 APPROVED (2026-12-04, D-035). Phase 2 APPROVED (2026-12-10, D-041). **Phase 3 (Authentication and account boundary) APPROVED (2026-12-12, D-045).** Phase 4 (PostgreSQL data foundations): handoff prepared; **not authorized**.
**Last checkpoint:** 2026-12-12 (Phase 3 verified by you locally and live and approved: backend with PostgreSQL, frontend, `verify_phase0.py` 20/20, CI and Deploy green, smoke test 16/16, `/status` Ready, Google and GitHub sign-in live, zero CSP errors; commit `b0f3146` including your `caplog` test fix; P-019 decided, D-046; Phase 4 handoff prepared).
**Purpose:** Durable continuity file for future builder/assistant sessions. Update it after every phase, major decision, setup event or verified test.

**Baseline:** the original pre-implementation version of this file had SHA-256 `6fbe09f4cf3d3481a6017a89b8b00f79a26bcc52d0d9f5335b086d2658b651c6`.  
**Location note:** this file replaces the Project Knowledge copy of Document 09; re-upload it there after each phase (ADR-0002). Detail lives in `docs/tracking/`.

## 1. Current project state

- **Project:** GitHub Codebase Archaeology Engine / CodeAtlas (portfolio/learning project). Repository name `codebase-archaeology-engine`; no license by decision. Specification package unchanged (`docs/spec/`); approved decisions overlay it (`docs/DECISION_LOG.md`, `docs/tracking/SPEC_AMENDMENTS.md`).
- **Current phase:** none in progress. **Phases 0 to 3 are approved. Phase 4 (PostgreSQL data foundations) is not authorized;** its handoff is `docs/tracking/handoffs/PHASE_4_HANDOFF.md` and its starter message is `PHASE_4_STARTER_MESSAGE.md`. Pasting the starter message in a new conversation authorizes Phase 4.
- **Completed phases with approval evidence:**
  - **Phase 0:** Approved 2026-12-01 (D-025).
  - **Phase 1:** Approved 2026-12-04 after your Windows, Docker, browser and CI verification (commit `34e517d` on `main`, D-035).
  - **Phase 2:** Approved 2026-12-10 (D-041). Commit `80f59b6` on `main` passed Windows checks (173 backend passed, 1 skipped; 32 frontend passed; `verify_phase0.py` 20/20), live integrated smoke test **13 passed, 0 failed** (closing KI-16), and green GitHub Actions CI and manual Deploy workflows. Browser verified demo-tier notice, Build line, and `CAE API - Alive`. Render Auto-Deploy Off, Cloudflare Git integration disconnected, zero cost / no payment method added.
  - **Phase 3:** Approved 2026-12-12 (D-045). Commit `b0f3146` on `main` (the delivered code plus your one-test `caplog` fix). You ran the backend suite with PostgreSQL, the frontend suite, type, lint and format checks, `verify_phase0.py` (20/20), the API refusals and the local browser flows; CI (including **Backend with PostgreSQL**) and the Deploy workflow (migration before API deploy) passed; live smoke test **16/16**; `/status` Ready with `auth_keys` and `database` ok; Google and GitHub sign-in work on the live site; zero Content-Security-Policy errors (TE-043).
- **What exists now:** everything from Phase 1, plus: exact-origin CORS (`backend/app/api/cors.py`), `CAE_TRUSTED_PROXY_COUNT` (default 0) with a temporary forwarded-header diagnostic, `/api/v1/health` reporting the build `commit`; `backend/gunicorn.conf.py` (binds `$PORT`, maps `RENDER_GIT_COMMIT`, disables control socket); `render.yaml` (free, Singapore, auto-deploy off); `frontend/wrangler.jsonc` and `public/_headers` (Cloudflare Workers Static Assets, assets only); a demo-tier hosting notice, a "waking up" explanation and a Build line in the frontend; `.github/workflows/deploy.yml` (the only deployment path: manual, approved, on `main`) and an extended `ci.yml` (reusable, container started the Render way, deployment-configuration job); `scripts/smoke_test.py` (explicit identifying User-Agent, combined repeated headers), `probe_proxy_chain.py`, `analyze_proxy_logs.py`; guard tests over the deployment files. **Deployed:** the Render API (`https://cae-api-ec8f.onrender.com`) and the Cloudflare Worker `codeatlas` (`https://codeatlas.ahamedali.workers.dev`). Still no authentication, database, queue, graph, AI or analysis code. **Phase 3 adds:** token verification against Supabase public keys (`backend/app/auth`), SQLAlchemy and Alembic with `app.users` (`persistence`, `migrations`), the account use case and ownership rule (`application`), `GET /api/v1/users/me`, readiness checks for signing keys and the database, Google and GitHub sign-in with sign-in, callback and account pages (`frontend/src/features/auth`), a build-time Content-Security-Policy, a migration step in the Deploy workflow, a PostgreSQL CI job, a local PostgreSQL Compose service and a 16-check smoke test. Phase 3 is verified (TE-043). Still no repository access, queue, graph, AI or analysis code.
- **Decisions in force:** D-001 to D-046 (D-043: you run all tests; D-044: delegated Phase 3 choices; D-045: Phase 3 approved; D-046: account deletion will remove the `app.users` record **and** the Supabase identity, designed later with its own ADR because it needs a server-side Supabase secret key). ADR-0001 to ADR-0013 Accepted; amendments AM-01 to AM-10. Earlier decisions stand: D-029 (no paid or usage-billed service without your approval), D-030 to D-034 (hosting), D-035 (project purpose and standards), D-038 to D-042, and the data-model decisions Phase 4 must honor: D-010 (snippets), D-011 (graph status), D-012/D-021/D-022 (registration and quota accounting), D-013 (retention and deletion).
- **Project purpose and standards (D-035):** a learning, real-use and portfolio project that friends use and recruiters may inspect; no mocks, fakes or placeholders; real integrations, health checks, logging and tests; limitations always documented; essential quality is not traded for a free tier; no enterprise over-engineering, but nothing that has to be undone later.
- **Open items:** (1) Authorize Phase 4 by pasting its starter message into a new conversation; (2) before Phase 5: the hosting gate (D-031, KI-13, KI-20) and the proxy-chain procedure (KI-09); (3) later: P-013 (Phase 6), P-012 (Phase 8); (4) KI-17 closes when the Phase 4 start verifies its ZIP cleanly. Known issues: `docs/tracking/KNOWN_ISSUES.md` (KI-01 to KI-21; KI-08 closed).
- **Workflow:** you own all Git and GitHub operations; the builder delivers a ZIP without `.git` and secrets each phase; you give the builder the latest snapshot at each phase start (ADR-0002).
- **Environment:** Windows 11; Git 2.51.0, Python 3.13.7, Node v22.19.0, npm 11.8.0, Docker 29.2.1, Compose v5.0.2, WSL2 (Ubuntu); Docker, GitHub Actions, Supabase, Render and Cloudflare verified in use by you through Phase 3. Local PostgreSQL via `python scripts/dev.py db` (port 54329). Builder sandbox: Python 3.12.3, Node 22.23.5, no Docker, no browser, no access to provider dashboards; it does not persist between conversations.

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
- [x] Supabase project, Auth, provider callback and redirect URLs (Phase 3; verified live 2026-12-12, TE-043).
- [x] Google provider credentials (Phase 3; sign-in verified live).
- [x] GitHub OAuth provider credentials for identity login, separate from the GitHub App (Phase 3; sign-in verified live).
- [ ] GitHub App, minimal read permissions, callback/setup URL, private key, test installation (Phase 6).
- [x] PostgreSQL connection, migrations and test DB: minimal baseline (`app.users`, migration `0001`, least-privilege `cae_app` role) verified in Phase 3; the full schema is Phase 4.
- [ ] Redis-compatible service, RQ, queue and worker (Phase 5).
- [ ] Neo4j Aura/local, credentials, constraints and test projection (Phase 8).
- [ ] xAI API account/key, model evaluation and quota/cost guardrails (Phase 12).
- [x] GitHub Actions CI runs on push (verified Phases 1 & 2).
- [x] Cloudflare account, workers.dev subdomain, account ID and scoped API token configured (no payment method); token and account ID stored as GitHub `production` environment secrets. Worker `codeatlas` deployed through the approved workflow.
- [x] Render account and `cae-api` service deployed (`https://cae-api-ec8f.onrender.com`); API health/readiness and CORS verified live. Auto-Deploy Off; deploy hook stored as GitHub `production` environment secret.
- [x] GitHub `production` environment configured with reviewer, `main` deployment branch rule, three secrets and variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`.
- [x] Approved GitHub Actions deployment workflow run (approval requested and granted); Render and Cloudflare deployed and verified green on commit `80f59b6` (2026-12-10).
- [x] Pass all 13 live smoke checks with the corrected script (KI-16 closed) and inspect in a browser (demo-tier notice, Build line, `CAE API - Alive` verified 2026-12-10).
- [ ] Proxy-chain procedure (section 8) before Phase 5.
- [ ] Worker deployment: decided at the hosting gate before Phase 5 (D-031).
- [ ] Setup and operations instructions verified by user.

Do not place actual credentials in this file or chat. Use secret manager/environment configuration.

## 10. Implementation phase order

0. Repository and decision baseline — **APPROVED**
1. Local skeleton and reproducibility — **APPROVED**
2. Early deployment and CI/CD groundwork — **APPROVED**
3. Authentication and account boundary — **APPROVED**
4. PostgreSQL data foundations and migrations — **NEXT (handoff prepared, not authorized)**
5. Background job/worker lifecycle
6. Repository acquisition
7. Analysis engine foundations and five-language adapters
8. Persisted analysis and Neo4j projection
9. Core workspace UI
10. Graph, search and navigation
11. Findings, architecture and history
12. AI assistant
13. QA/security hardening
14. Release, deployment and portfolio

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

1. Replace `09_Project_Status_and_Continuity.md` in Project Knowledge with this file.
2. Commit the Phase 3 approval records and the Phase 4 handoff (apply the patch or use the ZIP), push, and let CI run.
3. Start a new conversation, upload `codebase-archaeology-engine_phase3_approved.zip` and `PHASE_4_HANDOFF.md`, and paste `PHASE_4_STARTER_MESSAGE.md` (this authorizes Phase 4). The builder verifies the ZIP, presents a plan and waits for your go-ahead.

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
| 2026-12-07 | Phase 2 | **Second correction; deployment verification in progress** | Your first live smoke test exposed a false CORS failure caused by dropping repeated `Vary` headers; fixed with header combining and 16 regression tests (TE-030, KI-15). Live Render API/CORS checks subsequently passed (9 checks); at that time the four frontend checks failed because the Cloudflare Worker was not yet deployed (TE-032; a different cause from TE-036). GitHub `production` environment configured; the workflow was run later the same day (rows below). Phase 2 remains open |
| 2026-12-07 | Phase 2 | Nine-file correction committed and pushed; CI green | Your report (TE-033). Baseline commit `3de27d0`; nine-file commit confirmed via `git log` as `615e080` |
| 2026-12-07 | Phase 2 | **Deployed through the approved workflow** | Manual Deploy on `main`; `production` approval requested and granted; Render deployed commit `615e080e045a5a8007487fd60cc72d15fadadba7` (API/CORS 9 checks PASS); Cloudflare Worker `codeatlas` published, version `f6921c85-2522-4304-bc98-d672861cb9bc` (TE-034, TE-035). Earlier, Render had reported commit `3ad215a6e615ef5471b6f152e6363b79758d3ffb` |
| 2026-12-07 | Phase 2 | **Integrated smoke test FAILED: 9 passed, 4 failed** | The 4 frontend checks got HTTP 403 (`web_root`, `web_deep_link_serves_the_app`, `web_security_headers`, `web_bundle_points_at_the_api`); workflow exit code 1 (TE-036). Not rewritten as a pass |
| 2026-12-07 | Phase 2 | Cause established by manual diagnosis | `curl` default identity, a browser identity and a browser all get the site; `Python-urllib/3.13` gets 403 `error code: 1010`; a local rerun failed the same way before the correction (TE-037, KI-16) |
| 2026-12-07 | Phase 2 | **User-Agent correction implemented; live verification pending** | D-039, 28 regression tests, mutation-checked; sandbox: 174 backend and 32 frontend tests, Python 3.13, actionlint, audit, `verify_phase0.py` (TE-038). Handoff ZIP reconstructed from its manifest (TE-039) |
| 2026-12-10 | Phase 2 | **APPROVED** | User applied patch, committed and pushed `80f59b6`; Windows checks 173 passed / 1 skipped, frontend 32 passed, `verify_phase0.py` 20/20; live integrated smoke test **13 passed, 0 failed**; GitHub Actions CI and manual Deploy workflow both green; browser confirmed demo-tier notice, Build line, and `CAE API - Alive`; Render Auto-Deploy Off, Cloudflare Git disconnected, no payment method added; KI-16 closed; D-041 |
| 2026-12-10 | Phase 3 | AUTHORIZED | Authentication and account boundary + minimal DB baseline (SQLAlchemy, Alembic, `users` table) per D-042 (closes P-007) |
| 2026-12-11 | Phase 3 | IMPLEMENTED (builder ran static checks only) | D-043, D-044, ADR-0013; static checks TE-042; tests NOT RUN; start ZIP was stale (TE-041, KI-17); setup and verification guides written |
| 2026-12-12 | Phase 3 | **APPROVED** | Your verification (TE-043): local and CI tests, production setup, Deploy with migration, live smoke test 16/16, live sign-in, zero CSP errors; commit `b0f3146`; D-045; P-019 decided (D-046) |
| 2026-12-12 | Phase 4 | Handoff prepared; **not authorized** | `docs/tracking/handoffs/PHASE_4_HANDOFF.md`, `PHASE_4_STARTER_MESSAGE.md` |

## 14. Continuity details (Document 08 section 12)

- **Current architecture/decisions:** unchanged baseline plus amendments AM-01 to AM-10. ADR-0001 to ADR-0012 are Accepted. Phase 1 implemented the Flask application-factory layout (`config`, `observability`, `api`) and the frontend `app`, `features/system`, `lib/api` layout; Phase 2 added `api/cors.py`, `gunicorn.conf.py`, deployment files and scripts. Boundaries are in `docs/MODULE_MAP.md` and enforced by a backend test.
- **Pending setup credentials/resources (names only, no secrets):** all configured and in use: Cloudflare (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`), Render service `cae-api` (`RENDER_DEPLOY_HOOK_URL`, `CAE_SUPABASE_URL`, `CAE_DATABASE_URL`, `CAE_CORS_ALLOWED_ORIGINS`), Supabase project (Auth with Google and GitHub, Postgres roles `postgres` and `cae_app`), GitHub `production` environment (secrets `RENDER_DEPLOY_HOOK_URL`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `MIGRATION_DATABASE_URL`; variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`), Google OAuth client, GitHub OAuth App (login). Values are never recorded. Later: GitHub App (Phase 6), Redis (Phase 5), Neo4j (Phase 8), xAI key (Phase 12). See `docs/setup/PROVIDER_CHECKLIST.md`. No payment method may be added anywhere without your approval (D-029); none has been.
- **Tests and results:** `docs/tracking/TEST_EVIDENCE.md` through TE-043. TE-040: your Phase 2 closing report (13/13 live). TE-041: the Phase 3 start ZIP failed its manifest check. TE-042: the builder's Phase 3 static checks. TE-043: your Phase 3 verification (local and live, 16/16 smoke test). No test counts were reported for Phase 3.
- **Known issues:** `docs/tracking/KNOWN_ISSUES.md` KI-01 to KI-21 (KI-08 closed by TE-043; KI-17 mitigated; KI-18 token lifetime, KI-19 rate limiting and account deletion, KI-20 free Supabase pausing and no backups, KI-21 TLS without certificate verification remain accepted); specification items in `docs/tracking/SPEC_ISSUES_REGISTER.md` (SI-04 and SI-08 resolved).
- **Git state:** repository `https://github.com/iahamedalii/codebase-archaeology-engine`, branch `main`. Phase 3 is commit `b0f3146` (delivered code plus your `caplog` test fix). The next commit records the Phase 3 approval and the Phase 4 handoff (documentation only).
- **Snapshot identity:** each builder ZIP contains `SNAPSHOT_MANIFEST.sha256`; `python scripts/snapshot.py verify` compares a folder with it. Always generate handoff snapshots with `python scripts/snapshot.py make` so directory paths are preserved.
- **Files changed in Phase 3:** listed in `docs/tracking/phase-reports/PHASE_3_REPORT.md` and visible in the delivery patch; the approval records are in `DECISION_LOG.md` (D-045, D-046) and `tracking/TEST_EVIDENCE.md` (TE-043).
- **Environment state:** the builder's sandbox does not persist between conversations; resume by uploading the latest snapshot (`python scripts/snapshot.py make`) and verifying it first.
- **Next exact step:** authorize Phase 4 by starting a new conversation with the Phase 4 starter message. The builder then verifies the ZIP, presents the data-model plan and waits for your go-ahead.