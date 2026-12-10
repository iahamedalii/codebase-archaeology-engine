# 09 — Project Status & Continuity

**Project:** GitHub Codebase Archaeology Engine (Product name: CodeAtlas)  
**Document status:** Living status file. Phase 0 APPROVED (2026-12-01, D-025). Phase 1 APPROVED (2026-12-04, D-035). **Phase 2 APPROVED (2026-12-10, D-041). Phase 3 (Authentication and account boundary) AUTHORIZED (2026-12-10, D-041, D-042).**  
**Last checkpoint:** 2026-12-10 (User-Agent correction `80f59b6` committed and pushed; Windows checks 173 passed / 1 skipped, frontend 32 passed, `verify_phase0.py` 20/20; live integrated smoke test passed 13/13; GitHub Actions CI and manual Deploy workflow both green; browser verified demo-tier notice, Build line, and `CAE API - Alive`; Render Auto-Deploy Off, Cloudflare Git integration disconnected, no payment method added; KI-16 closed; Phase 2 formally approved and Phase 3 authorized with P-007 approved as D-042).  
**Purpose:** Durable continuity file for future builder/assistant sessions. Update it after every phase, major decision, setup event or verified test.

**Baseline:** the original pre-implementation version of this file had SHA-256 `6fbe09f4cf3d3481a6017a89b8b00f79a26bcc52d0d9f5335b086d2658b651c6`.  
**Location note:** this file replaces the Project Knowledge copy of Document 09; re-upload it there after each phase (ADR-0002). Detail lives in `docs/tracking/`.

## 1. Current project state

- **Project:** GitHub Codebase Archaeology Engine / CodeAtlas (portfolio/learning project). Repository name `codebase-archaeology-engine`; no license by decision. Specification package unchanged (`docs/spec/`); approved decisions overlay it (`docs/DECISION_LOG.md`, `docs/tracking/SPEC_AMENDMENTS.md`).
- **Current phase:** **Phase 3 - Authentication and account boundary: AUTHORIZED (2026-12-10, D-041, D-042).** Includes pulling a minimal database baseline (SQLAlchemy session, Alembic baseline, `users` table) into Phase 3 per D-042 (resolving P-007 / SI-04).
- **Completed phases with approval evidence:**
  - **Phase 0:** Approved 2026-12-01 (D-025).
  - **Phase 1:** Approved 2026-12-04 after your Windows, Docker, browser and CI verification (commit `34e517d` on `main`, D-035).
  - **Phase 2:** Approved 2026-12-10 (D-041). Commit `80f59b6` on `main` passed Windows checks (173 backend passed, 1 skipped; 32 frontend passed; `verify_phase0.py` 20/20), live integrated smoke test **13 passed, 0 failed** (closing KI-16), and green GitHub Actions CI and manual Deploy workflows. Browser verified demo-tier notice, Build line, and `CAE API - Alive`. Render Auto-Deploy Off, Cloudflare Git integration disconnected, zero cost / no payment method added.
- **What exists now:** everything from Phase 1, plus: exact-origin CORS (`backend/app/api/cors.py`), `CAE_TRUSTED_PROXY_COUNT` (default 0) with a temporary forwarded-header diagnostic, `/api/v1/health` reporting the build `commit`; `backend/gunicorn.conf.py` (binds `$PORT`, maps `RENDER_GIT_COMMIT`, disables control socket); `render.yaml` (free, Singapore, auto-deploy off); `frontend/wrangler.jsonc` and `public/_headers` (Cloudflare Workers Static Assets, assets only); a demo-tier hosting notice, a "waking up" explanation and a Build line in the frontend; `.github/workflows/deploy.yml` (the only deployment path: manual, approved, on `main`) and an extended `ci.yml` (reusable, container started the Render way, deployment-configuration job); `scripts/smoke_test.py` (explicit identifying User-Agent, combined repeated headers), `probe_proxy_chain.py`, `analyze_proxy_logs.py`; guard tests over the deployment files. **Deployed:** the Render API (`https://cae-api-ec8f.onrender.com`) and the Cloudflare Worker `codeatlas` (`https://codeatlas.ahamedali.workers.dev`). Still no authentication, database, queue, graph, AI or analysis code.
- **Decisions in force:** D-001 to D-042. Phase 2 & Phase 3 start: D-029 (cost policy: nothing paid or usage-billed without your explicit approval; supersedes the cost posture of D-015), D-030 (Cloudflare Workers Static Assets), D-031 (Render Free, temporary, reassess before Phase 5 and before external-user features), D-032 (exact-origin CORS; trusted proxy count 0 until established), D-033 (one manual approved deploy workflow), D-034 (one environment, limits disclosed), D-035 (Phase 1 approval; project purpose and standards), D-036 (delegated choices), D-037 (governed tooling change), D-038 (gunicorn control socket disabled; KI-14), D-039 (smoke-test client identity: explicit identifying User-Agent; verified live 13/13; KI-16 closed), D-040 (deployed resource names: Render `cae-api`, Worker `codeatlas`), D-041 (Phase 2 formally approved; Phase 3 authorized), D-042 (P-007 approved: minimal SQLAlchemy/Alembic/`users` table baseline pulled into Phase 3). ADR-0001 to ADR-0012 all Accepted; amendments AM-01 to AM-10. Earlier decisions stand: ZIP workflow with you owning Git and GitHub (D-019); registration required for any analysis (D-021); quota policy (D-022); retention rules (D-013).
- **Project purpose and standards (D-035):** a learning, real-use and portfolio project that friends use and recruiters may inspect; no mocks, fakes or placeholders; real integrations, health checks, logging and tests; limitations always documented; essential quality is not traded for a free tier; no enterprise over-engineering, but nothing that has to be undone later.
- **Open items:** (1) Start Phase 3 (Authentication and account boundary + minimal DB baseline per D-042); (2) Log the 2026-12-10 live 13/13 smoke test, CI/Deploy green runs, and Phase 2 approval in `TEST_EVIDENCE.md` and `ROADMAP_TRACKER.md`; (3) Before Phase 5: the hosting decision gate (D-031) and the proxy-chain procedure (KI-09); (4) Later: P-013 (Phase 6), P-012 (Phase 8). Known issues: `docs/tracking/KNOWN_ISSUES.md` (KI-01 to KI-16).
- **Workflow:** you own all Git and GitHub operations; the builder delivers a ZIP without `.git` and secrets each phase; you give the builder the latest snapshot at each phase start (ADR-0002).
- **Environment:** Windows 11; Git 2.51.0, Python 3.13.7, Node v22.19.0, npm 11.8.0, Docker 29.2.1, Compose v5.0.2, WSL2 (Ubuntu); Docker and GitHub Actions verified by you for Phases 1 and 2. Builder sandbox: Python 3.12.3 (and 3.13.18 via uv), Node 22.23.5, no Docker, no browser, no access to provider dashboards.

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
- [ ] Supabase project, Auth, provider callback and redirect URLs (Phase 3).
- [ ] Google provider credentials if implemented (Phase 3).
- [ ] GitHub OAuth provider credentials for identity login (separate from App; Phase 3).
- [ ] GitHub App, minimal read permissions, callback/setup URL, private key, test installation (Phase 6).
- [ ] PostgreSQL connection, migrations and test DB (minimal baseline in Phase 3 per D-042; full schema in Phase 4).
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
3. Authentication and account boundary — **AUTHORIZED (current)**
4. PostgreSQL data foundations and migrations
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

1. Start a new builder session for **Phase 3 (Authentication and account boundary)** using the latest snapshot ZIP (`python scripts/snapshot.py make`) and this updated Document 09.
2. Have the builder log the 2026-12-10 live 13/13 smoke test and Phase 2 approval in `docs/tracking/TEST_EVIDENCE.md` and `docs/tracking/ROADMAP_TRACKER.md`.
3. Review the builder's Phase 3 plan (including the minimal SQLAlchemy/Alembic/`users` table baseline per D-042 and any Supabase Auth / PostgreSQL setup steps—free tier only per D-029, no secrets in chat) before implementation.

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
| 2026-12-10 | Phase 3 | **AUTHORIZED** | Authentication and account boundary + minimal DB baseline (SQLAlchemy, Alembic, `users` table) per D-042 (closes P-007) |

## 14. Continuity details (Document 08 section 12)

- **Current architecture/decisions:** unchanged baseline plus amendments AM-01 to AM-10. ADR-0001 to ADR-0012 are Accepted. Phase 1 implemented the Flask application-factory layout (`config`, `observability`, `api`) and the frontend `app`, `features/system`, `lib/api` layout; Phase 2 added `api/cors.py`, `gunicorn.conf.py`, deployment files and scripts. Boundaries are in `docs/MODULE_MAP.md` and enforced by a backend test.
- **Pending setup credentials/resources (names only, no secrets):** Phase 2 provider setup is configured and in use: Cloudflare account, `workers.dev` subdomain, `CLOUDFLARE_API_TOKEN` and `CLOUDFLARE_ACCOUNT_ID`; Render service `cae-api` and `RENDER_DEPLOY_HOOK_URL`; GitHub `production` environment with variables `API_ORIGIN=https://cae-api-ec8f.onrender.com`, `WEB_ORIGIN=https://codeatlas.ahamedali.workers.dev`, `HOSTING_TIER=demo` and the three secrets (values are never recorded). Next (Phase 3): Supabase project, Google and GitHub login credentials, PostgreSQL connection. Later: GitHub App, Redis, Neo4j, xAI key. See `docs/setup/PROVIDER_CHECKLIST.md`. No payment method may be added anywhere without your approval (D-029); none has been.
- **Tests and results:** `docs/tracking/TEST_EVIDENCE.md` TE-021 to TE-039 (plus the 2026-12-10 Phase 2 closing verification on `80f59b6`: Windows 173 backend passed / 1 skipped, 32 frontend passed, `verify_phase0.py` 20/20, live smoke test **13 passed, 0 failed**, GitHub Actions CI and Deploy both green, browser confirmed demo-tier notice, Build line, and `CAE API - Alive`—to be logged in `TEST_EVIDENCE.md` at Phase 3 start).
- **Known issues:** `docs/tracking/KNOWN_ISSUES.md` KI-01 to KI-16 (KI-04, KI-14, KI-15, and KI-16 closed; KI-07 Phase 2 gate items completed); specification items in `docs/tracking/SPEC_ISSUES_REGISTER.md` (SI-03 resolved; SI-04 addressed by D-042; SI-13 decided with a Phase 5 gate; SI-16 partly resolved; SI-17 partly answered).
- **Git state:** repository `https://github.com/iahamedalii/codebase-archaeology-engine`, branch `main`. Phase 2 baseline `3de27d0`, Worker rename `3ad215a`, nine-file header fix `615e080`, User-Agent fix and Phase 2 reconciliation `80f59b6` (CI and Deploy both green). Next commit will record Phase 2 approval and Phase 3 authorization (D-041, D-042).
- **Snapshot identity:** each builder ZIP contains `SNAPSHOT_MANIFEST.sha256`; `python scripts/snapshot.py verify` compares a folder with it. Always generate handoff snapshots with `python scripts/snapshot.py make` so directory paths are preserved.
- **Files changed in Phase 2:** listed in `docs/tracking/phase-reports/PHASE_2_REPORT.md` (including sections 10, 11, and 12).
- **Environment state:** the builder's sandbox does not persist between conversations; resume by uploading the latest snapshot (`python scripts/snapshot.py make`) and verifying it first.
- **Next exact step:** begin Phase 3 (Authentication and account boundary + minimal DB baseline per D-042). First log the 2026-12-10 live 13/13 verification in `TEST_EVIDENCE.md` and `ROADMAP_TRACKER.md`, then propose the Phase 3 implementation plan.