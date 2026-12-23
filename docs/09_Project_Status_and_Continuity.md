# 09 — Project Status & Continuity

**Project:** GitHub Codebase Archaeology Engine (Product name: CodeAtlas)  
**Document status:** Living status file. Phase 0 APPROVED (2026-12-01, D-025). Phase 1 APPROVED (2026-12-04, D-035). Phase 2 APPROVED (2026-12-10, D-041). Phase 3 APPROVED (2026-12-12, D-045). Phase 4 APPROVED (2026-12-15, D-049). Phase 5 APPROVED (2026-12-22, D-057). **Phase 6 (repository acquisition) IMPLEMENTED 2026-12-23, awaiting your verification** (authorized 2026-12-22, D-057; plan D-058). Phase 7: handoff prepared, **not authorized**.  
**Last checkpoint:** 2026-12-19 (verification round 1 fixes: see section 13; earlier, 2026-12-17: Phase 5 implemented: migration `0003`, job lifecycle, RQ worker, supervisor, cleanup executor, endpoints, frontend client. Builder: static checks, migration up/down and manual smoke runs against throwaway PostgreSQL 16 and Redis; **no automated test run**, TE-047. Phase 6 handoff prepared).
**Purpose:** Durable continuity file for future builder/assistant sessions. Update it after every phase, major decision, setup event or verified test.

**Baseline:** the original pre-implementation version of this file had SHA-256 `6fbe09f4cf3d3481a6017a89b8b00f79a26bcc52d0d9f5335b086d2658b651c6`.  
**Location note:** this file replaces the Project Knowledge copy of Document 09; re-upload it there after each phase (ADR-0002). Detail lives in `docs/tracking/`.

## 1. Current project state

- **Project:** GitHub Codebase Archaeology Engine / CodeAtlas (portfolio/learning project). Repository name `codebase-archaeology-engine`; no license by decision. Specification package unchanged (`docs/spec/`); approved decisions overlay it (`docs/DECISION_LOG.md`, `docs/tracking/SPEC_AMENDMENTS.md`).
- **Current phase:** 6, **implemented and awaiting your verification**: follow `docs/setup/PHASE_6_VERIFICATION.md`. Added: GitHub App connection (personal accounts), bare acquisition and inventory, migration `0004`, Repositories and privacy pages, OpenAPI 0.3.0 (ADR-0016, ADR-0017, AM-13). Production submission is refused until Phase 7; no worker or Redis is hosted. The bullets below that describe what exists predate Phase 6.
- **Completed phases with approval evidence:**
  - **Phase 0:** Approved 2026-12-01 (D-025).
  - **Phase 1:** Approved 2026-12-04 after your Windows, Docker, browser and CI verification (commit `34e517d`, D-035).
  - **Phase 2:** Approved 2026-12-10 (D-041): commit `80f59b6`, live smoke test 13/13, green CI and Deploy; Render Auto-Deploy Off, Cloudflare Git integration disconnected, no payment method added.
  - **Phase 3:** Approved 2026-12-12 (D-045): commit `b0f3146`, live smoke test 16/16, sign-in live, zero CSP errors (TE-043).
  - **Phase 4:** Approved 2026-12-15 (D-049): local checks on Windows 11 (ruff and format clean, mypy clean, backend 387 passed / 1 skipped, frontend 56/56, `verify_phase0.py` 20/20), migration `0002` (13 tables), CI including PostgreSQL 17, Deploy with migration, live smoke test 16/16, Supabase read-only checks.
- **Added in Phase 5 (not yet verified by you):** migration `0003`; the job lifecycle (claim with a lease, stage reporting, heartbeat, retry with backoff, cancel, graceful release, recovery of lost workers, refunds decided in the ending transaction); a dispatcher and a supervisor in the worker process; RQ transport with JSON messages; the cleanup executor; admission limits; `python -m app.workers`; endpoints `GET /jobs/{id}`, `POST /jobs/{id}/cancel`, `POST/GET /analyses`, `GET /analyses/{id}`, `POST /analyses/{id}/retry`, `DELETE /analyses/{id}`, `GET /usage` (submission **off** unless `CAE_ANALYSIS_SUBMISSION_ENABLED`); advisory `queue` and `worker` readiness checks; frontend API client, parsers and polling hook (no pages); Compose `redis` and `worker`; `dev.py worker/redis/rehearse`; a development-only rehearsal handler (KI-27). **Nothing is deployed for Phase 5 except the migration and the API code; no worker, no hosted Redis, no new credential.** Decisions: ADR-0015, D-049 to D-056, AM-12.
- **What exists now:** everything from Phases 1 to 4 (deployed Render API `https://cae-api-ec8f.onrender.com` and Cloudflare Worker `https://codeatlas.ahamedali.workers.dev`; Supabase Auth with Google and GitHub sign-in; server-side token verification; `GET /api/v1/users/me`; the 13-table PostgreSQL model) plus the Phase 5 additions above. Still no repository access, acquisition, analysis, graph or AI code.
- **Decisions in force:** D-001 to D-056 (D-043: you run all tests; D-046: account deletion will remove the `app.users` record and the Supabase identity; D-050: no worker or hosted Redis until the Phase 6 gate; D-051: `cae_worker` role with `DELETE` only on runs and sources; D-052: development-only rehearsal; D-053: proxy chain before Phase 6 submission opens). ADR-0001 to ADR-0015 Accepted; amendments AM-01 to AM-12. Earlier decisions stand: D-029 (no paid or usage-billed service without your approval), D-030 to D-034 (hosting), D-035 (project purpose and standards), D-038 to D-042, D-010 to D-013, D-021, D-022.
- **Project purpose and standards (D-035):** a learning, real-use and portfolio project that friends use and recruiters may inspect; no mocks, fakes or placeholders in the product; real integrations, health checks, logging and tests; limitations always documented; essential quality is not traded for a free tier; no enterprise over-engineering, but nothing that has to be undone later.
- **Open items:** (1) verify and approve Phase 5; (2) at the start of Phase 6: worker hosting and Redis (D-050, KI-29), the proxy-chain procedure (KI-09, D-053), the GitHub App (P-013); (3) with account deletion: KI-22, KI-23; (4) later: P-012 (Phase 8). Known issues: `docs/tracking/KNOWN_ISSUES.md` (KI-01 to KI-34; KI-08 and KI-17 closed, KI-24 mostly closed).
- **Workflow:** you own all Git and GitHub operations; the builder delivers a ZIP without `.git` and secrets each phase; you give the builder the latest snapshot at each phase start (ADR-0002).
- **Environment:** Windows 11; Git 2.51.0, Python 3.13.7, Node v22.19.0, npm 11.8.0, Docker 29.2.1, Compose v5.0.2, WSL2 (Ubuntu); Docker, GitHub Actions, Supabase, Render and Cloudflare verified in use by you through Phase 4. Local PostgreSQL via `python scripts/dev.py db` (port 54329), local Redis via `python scripts/dev.py redis` (port 63790). Native Windows runs the worker with RQ's `SimpleWorker`; the Docker worker forks (KI-30). Builder sandbox: Python 3.12.3, Node 22.23.5, no Docker, no browser, no access to provider dashboards; it does not persist between conversations, and its background processes end with each command.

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
- [ ] GitHub App: `docs/setup/GITHUB_APP_SETUP.md` (yours, Phase 6 verification).
- [x] PostgreSQL connection, migrations and test DB: baseline (`app.users`, `0001`, `cae_app`) verified in Phase 3.
- [x] Phase 4 schema (`0002`): verified and approved 2026-12-15 (D-049).
- [ ] Phase 5 (`0003`): your tests, local migration, CI and deploy (`setup/PHASE_5_VERIFICATION.md`).
- [x] Redis and RQ locally (Compose, Phase 5); [ ] hosted Redis and a deployed worker: decided at the Phase 6 gate (D-050).
- [ ] Neo4j Aura/local, credentials, constraints and test projection (Phase 8).
- [ ] xAI API account/key, model evaluation and quota/cost guardrails (Phase 12).
- [x] GitHub Actions CI runs on push (verified Phases 1 & 2).
- [x] Cloudflare account, workers.dev subdomain, account ID and scoped API token configured (no payment method); token and account ID stored as GitHub `production` environment secrets. Worker `codeatlas` deployed through the approved workflow.
- [x] Render account and `cae-api` service deployed (`https://cae-api-ec8f.onrender.com`); API health/readiness and CORS verified live. Auto-Deploy Off; deploy hook stored as GitHub `production` environment secret.
- [x] GitHub `production` environment configured with reviewer, `main` deployment branch rule, three secrets and variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`.
- [x] Approved GitHub Actions deployment workflow run (approval requested and granted); Render and Cloudflare deployed and verified green on commit `80f59b6` (2026-12-10).
- [x] Pass all 13 live smoke checks with the corrected script (KI-16 closed) and inspect in a browser (demo-tier notice, Build line, `CAE API - Alive` verified 2026-12-10).
- [ ] Proxy-chain procedure (section 8) before Phase 6 opens submission to real users (D-053).
- [ ] Worker deployment and `cae_worker` role (`backend/sql/worker_role.sql`): decided at the Phase 6 gate (D-031, D-050).
- [ ] Setup and operations instructions verified by user.

Do not place actual credentials in this file or chat. Use secret manager/environment configuration.

## 10. Implementation phase order

0. Repository and decision baseline — **APPROVED**
1. Local skeleton and reproducibility — **APPROVED**
2. Early deployment and CI/CD groundwork — **APPROVED**
3. Authentication and account boundary — **APPROVED**
4. PostgreSQL data foundations and migrations — **APPROVED**
5. Background job/worker lifecycle — **APPROVED**
6. Repository acquisition — **IMPLEMENTED, AWAITING VERIFICATION**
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

1. Replace this file in Project Knowledge.
2. Run `docs/setup/PHASE_6_VERIFICATION.md`; send results; approve Phase 6.
3. Start Phase 7 in a new conversation with the ZIP and `PHASE_7_HANDOFF.md`.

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
| 2026-12-13 | Phase 4 | **AUTHORIZED**; starting ZIP verified (186/186), plan approved | D-047, TE-044 |
| 2026-12-14 | Phase 4 | **IMPLEMENTED, awaiting your verification** | ADR-0014, D-048, AM-11; static and migration checks TE-045; tests NOT RUN; Phase 5 handoff prepared, not authorized |
| 2026-12-15 | Phase 4 | **APPROVED** | Your verification (local, CI, Deploy, live smoke 16/16, Supabase checks); D-049 |
| 2026-12-15 | Phase 5 | **AUTHORIZED**; starting ZIP verified (205/205), plan presented | D-049, TE-046; plan answers D-050 to D-055 (2026-12-17) |
| 2026-12-17 | Phase 5 | Implemented | ADR-0015, D-056, AM-12; static checks, migration and smoke runs TE-047; tests NOT RUN; Phase 6 handoff prepared, not authorized |
| 2026-12-18 | Phase 5 | **Verification round 1: 14 backend failures, 2 errors, 1 frontend failure** | Your run (TE-048); six causes, all in this phase's code or tests |
| 2026-12-19 | Phase 5 | **Fixes delivered, awaiting your re-verification** | `codebase-archaeology-engine_phase5_r2.zip`; static checks and the failed HTTP scenarios under `python -W error` pass; automated tests NOT RUN by the builder |
| 2026-12-22 | Phase 5 | **APPROVED** | Your verification (TE-049); D-057 |
| 2026-12-22 | Phase 6 | **AUTHORIZED**; starting ZIP verified (253/253), plan presented | TE-050; KI-35 to KI-37 |
| 2026-12-23 | Phase 6 | **IMPLEMENTED, awaiting your verification** | D-058; TE-051; KI-35 to KI-43; Phase 7 handoff prepared, not authorized |

## 14. Continuity details (Document 08 section 12)

- **Current architecture/decisions:** unchanged baseline plus amendments AM-01 to AM-12. ADR-0001 to ADR-0015 are Accepted. Module boundaries are in `docs/MODULE_MAP.md` and enforced by a backend test (new packages `integrations` and `workers`).
- **Pending setup credentials/resources (names only, no secrets):** all configured and in use as before: Cloudflare (`CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`), Render service `cae-api` (`RENDER_DEPLOY_HOOK_URL`, `CAE_SUPABASE_URL`, `CAE_DATABASE_URL`, `CAE_CORS_ALLOWED_ORIGINS`), Supabase project (Auth with Google and GitHub, Postgres roles `postgres` and `cae_app`), GitHub `production` environment (secrets `RENDER_DEPLOY_HOOK_URL`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `MIGRATION_DATABASE_URL`; variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`), Google OAuth client, GitHub OAuth App (login). Values are never recorded. **Not yet created, by decision:** the `cae_worker` database role and `CAE_REDIS_URL` (worker, Phase 6 gate), GitHub App (Phase 6), Neo4j (Phase 8), xAI key (Phase 12). See `docs/setup/PROVIDER_CHECKLIST.md`. No payment method may be added anywhere without your approval (D-029); none has been.
- **Tests and results:** `docs/tracking/TEST_EVIDENCE.md` through TE-047. TE-046: Phase 5 starting state and your Phase 4 evidence. TE-047: the builder's Phase 5 static checks, migration checks and manual smoke runs; **no automated test has been run for Phase 5**.
- **Known issues:** `docs/tracking/KNOWN_ISSUES.md` KI-01 to KI-34; specification items in `docs/tracking/SPEC_ISSUES_REGISTER.md`.
- **Git state:** repository `https://github.com/iahamedalii/codebase-archaeology-engine`, branch `main`. At the Phase 5 start `main` held Phase 4 and its approval. The Phase 5 commit is yours to make.
- **Snapshot identity:** each builder ZIP contains `SNAPSHOT_MANIFEST.sha256`; `python scripts/snapshot.py verify` compares a folder with it. Always generate handoff snapshots with `python scripts/snapshot.py make` so directory paths are preserved.
- **Files changed in Phase 5:** listed in `docs/tracking/phase-reports/PHASE_5_REPORT.md` section 2; no file was removed.
- **Environment state:** the builder's sandbox does not persist between conversations; resume by uploading the latest snapshot (`python scripts/snapshot.py make`) and verifying it first.
- **Next exact step:** you verify Phase 6 (`docs/setup/PHASE_6_VERIFICATION.md`) and approve it, or report failures.
