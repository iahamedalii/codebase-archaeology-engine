# 09 — Project Status & Continuity

**Project:** GitHub Codebase Archaeology Engine (Product name: CodeAtlas)  
**Document status:** Living status file. Phases 0 to 8 APPROVED (D-025, D-035, D-041, D-045, D-049, D-057, D-059, D-062, D-064). **Phase 9 IMPLEMENTED (D-065), awaiting your verification.** Phase 10: handoff prepared, **not authorized**.  
**Last checkpoint:** 2026-12-28 (Phase 9 delivered; TE-063).
**Purpose:** Durable continuity file for future builder/assistant sessions. Update it after every phase, major decision, setup event or verified test.

**Baseline:** the original pre-implementation version of this file had SHA-256 `6fbe09f4cf3d3481a6017a89b8b00f79a26bcc52d0d9f5335b086d2658b651c6`.  
**Location note:** this file replaces the Project Knowledge copy of Document 09; re-upload it there after each phase (ADR-0002). Detail lives in `docs/tracking/`.

## 1. Current project state

- **Project:** GitHub Codebase Archaeology Engine / CodeAtlas (portfolio and learning project; repository `codebase-archaeology-engine`, no license by decision). Specification package unchanged in `docs/spec/`; approved decisions overlay it (`DECISION_LOG.md`, `tracking/SPEC_AMENDMENTS.md`).
- **Current phase:** 9, awaiting your verification (`setup/PHASE_9_VERIFICATION.md`). Nothing of Phase 9 is committed or deployed.
- **Approved:** Phase 0 (2026-12-01), 1 (12-04), 2 (12-10), 3 (12-12), 4 (12-15), 5 (12-22), 6 (12-24), 7 and 7.5 (12-27, TE-058), 8 (12-28, TE-061). Evidence in section 13 and `tracking/TEST_EVIDENCE.md`.
- **What exists:** Google and GitHub sign-in; GitHub App connection; bounded acquisition of public and private repositories; a queued job with a separate worker; parsing of Python, JavaScript, TypeScript, Java, C++, C and Shell into symbols, imports and redacted excerpts (ADR-0018); **a per-run dependency graph in a local Neo4j, built by its own job, with repair, deletion and a bounded read API** (ADR-0019). **a workspace per run: overview, folder tree and file detail, coverage** (ADR-0020). Schema `0007`, OpenAPI 0.7.0, engine 0.7.5. No graph drawing, search, findings or AI.
- **Deployed:** API `https://cae-api-ec8f.onrender.com` (Render free), frontend `https://codeatlas.ahamedali.workers.dev` (Cloudflare Workers Static Assets), Supabase at schema `0007`, including Phase 8 (no Neo4j there). **No hosted worker or Redis; production submission is refused.**
- **Decisions in force:** D-001 to D-066. Most important: **strict $0 budget, permanently** (D-060); worker local until a free option is chosen at Phase 9; Neo4j local and in CI only, none in production (D-063); you own Git and GitHub; you run the full test suites; the builder may run test files it adds or changes and unchanged ones covering what it changed; no mocks or placeholders in the product (D-035).
- **Environment:** Windows 11; Git 2.51.0, Python 3.13.7, Node v22.19.0, npm 11.8.0, Docker 29.2.1, Compose v5.0.2, WSL2. Local PostgreSQL port 54329, Redis 16379, Neo4j 17687 (browser 17474); ports follow the URLs in `.env`. The builder's sandbox does not persist and has no Windows, Docker, browser or Neo4j.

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

Added by D-061 (AM-16):
- C
- Shell (`.sh`)

Support level and coverage limitations must be documented per language. Parser extraction does not imply complete semantic/call-graph analysis.

## 5. Architecture baseline

- **Architecture:** modular monolith; API and background worker deployed as separate processes/services.
- **Backend:** Flask/Python.
- **Frontend:** React + TypeScript + Vite + Tailwind CSS; minimal, restrained interface.
- **Auth:** Supabase Auth (Google/GitHub identity); server-side token validation.
- **Private repository access:** GitHub App; distinct from GitHub login.
- **PostgreSQL:** authoritative app and analysis records/results.
- **Neo4j:** analysis-scoped graph projection/traversal (Community Edition, local and CI; ADR-0019).
- **Redis/RQ:** queue, coordination, rate limiting and justified cache.
- **AI provider:** xAI API initial candidate; exact model chosen after current documentation and representative evaluation.
- **Deployment direction (updated by AM-10):** Cloudflare Workers Static Assets for the frontend (D-030); Render free web service for the API, temporary for Phases 2 to 4 (D-031); no worker is hosted yet; the planned direction for Phase 14 is D-066; Supabase Postgres/Auth; Neo4j Aura; Redis-compatible managed service; GitHub Actions as the single deployment path (D-033). Provider/free tier/cost must be re-verified before each use.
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
- [x] GitHub App set up and verified in Phase 6 (TE-052).
- [x] PostgreSQL connection, migrations and test DB: baseline (`app.users`, `0001`, `cae_app`) verified in Phase 3.
- [x] Phase 4 schema (`0002`): verified and approved 2026-12-15 (D-049).
- [x] Phase 5 (`0003`) and Phase 6 (`0004`) verified and deployed.
- [x] Phases 7 and 7.5 (`0005`, `0006`): verified and deployed (TE-058).
- [x] Redis and RQ locally (Compose, Phase 5); [ ] hosted Redis and a deployed worker: free options only, at Phase 9 (D-060).
- [x] Local Neo4j (`dev.py graph`), password in `.env`, graph tests in your run and CI (TE-061). Aura not used (ADR-0019).
- [ ] xAI API account/key, model evaluation and quota/cost guardrails (Phase 12).
- [x] GitHub Actions CI runs on push (verified Phases 1 & 2).
- [x] Cloudflare account, workers.dev subdomain, account ID and scoped API token configured (no payment method); token and account ID stored as GitHub `production` environment secrets. Worker `codeatlas` deployed through the approved workflow.
- [x] Render account and `cae-api` service deployed (`https://cae-api-ec8f.onrender.com`); API health/readiness and CORS verified live. Auto-Deploy Off; deploy hook stored as GitHub `production` environment secret.
- [x] GitHub `production` environment configured with reviewer, `main` deployment branch rule, three secrets and variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`.
- [x] Approved GitHub Actions deployment workflow run (approval requested and granted); Render and Cloudflare deployed and verified green on commit `80f59b6` (2026-12-10).
- [x] Pass all 13 live smoke checks with the corrected script (KI-16 closed) and inspect in a browser (demo-tier notice, Build line, `CAE API - Alive` verified 2026-12-10).
- [ ] Proxy-chain procedure (section 8) before Phase 6 opens submission to real users (D-053).
- [ ] Worker deployment (free options only, Phase 9) and `cae_worker` role (`backend/sql/worker_role.sql`): decided at the Phase 6 gate (D-031, D-050).
- [ ] Setup and operations instructions verified by user.

Do not place actual credentials in this file or chat. Use secret manager/environment configuration.

## 10. Implementation phase order

0. Repository and decision baseline — **APPROVED**
1. Local skeleton and reproducibility — **APPROVED**
2. Early deployment and CI/CD groundwork — **APPROVED**
3. Authentication and account boundary — **APPROVED**
4. PostgreSQL data foundations and migrations — **APPROVED**
5. Background job/worker lifecycle — **APPROVED**
6. Repository acquisition — **APPROVED**
7. Analysis engine foundations and five-language adapters (plus C and Shell in 7.5) — **APPROVED**
8. Persisted analysis and Neo4j projection — **APPROVED**
9. Core workspace UI — **IMPLEMENTED, AWAITING VERIFICATION**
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

1. Run `setup/PHASE_9_VERIFICATION.md`; send results and screenshots; approve Phase 9.
2. Commit (removing the three deleted files), push, deploy. No migration, no new variables.
3. Start Phase 10 in a new conversation with the ZIP and `PHASE_10_HANDOFF.md`.
4. Replace this file in Project Knowledge.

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
| 2026-12-24 | Phase 6 | **APPROVED** | Your verification (TE-052); D-059 |
| 2026-12-24 | Phase 7 | **AUTHORIZED**; starting ZIP verified (296/296); plan approved | TE-053; D-060 |
| 2026-12-25 | Phase 7 | **IMPLEMENTED, awaiting your verification** | ADR-0018, AM-14; TE-054; Phase 8 handoff prepared, not authorized |
| 2026-12-25 | Phase 7 | Verified locally by you; approval held | TE-055 |
| 2026-12-25 | Phase 7.5 | **Requested, approved and IMPLEMENTED,** awaiting your verification | D-061, AM-15, AM-16; TE-056, TE-057 |
| 2026-12-27 | Phases 7 and 7.5 | **APPROVED** | Your verification (TE-058); CI, Deploy, live smoke; D-062 |
| 2026-12-27 | Phase 8 | **AUTHORIZED**; starting ZIP verified (327/327), plan presented | D-062, TE-059 |
| 2026-12-27 | Phase 8 | **Plan approved and IMPLEMENTED,** awaiting your verification | D-063, ADR-0019, AM-17; TE-060; real Neo4j NOT RUN by the builder |
| 2026-12-28 | Phase 8 | **APPROVED** | Your verification, CI, Deploy to `0007`, live smoke (TE-061); D-064 |
| 2026-12-28 | Phase 9 | **AUTHORIZED**; starting ZIP verified (348/348), plan presented | D-064, TE-062 |
| 2026-12-28 | Phase 9 | **Plan approved and IMPLEMENTED,** awaiting your verification | D-065, D-066, ADR-0020; TE-063 |


## 14. Continuity details (Document 08 section 12)

- **Architecture and decisions:** unchanged baseline plus AM-01 to AM-17; ADR-0001 to ADR-0020. Module boundaries: `MODULE_MAP.md`, enforced by a test.
- **Configured credentials (names only):** as before (Cloudflare, Render, Supabase, GitHub `production` environment, Google and GitHub OAuth, GitHub App locally). **Not created, by decision:** `cae_worker` role and hosted `CAE_REDIS_URL` (no hosted worker), hosted Neo4j (none, ADR-0019; your local password is in your `.env` only), xAI key (Phase 12). Note that a strict $0 budget constrains the Phase 12 model choice. No payment method anywhere.
- **Tests:** through TE-063. Last full run: yours, Phase 8 (874 backend passed, 4 skipped; 79 frontend).
- **Known issues:** `tracking/KNOWN_ISSUES.md` KI-01 to KI-75. KI-63 (privacy page) is fixed but not yet deployed.
- **Git:** `https://github.com/iahamedalii/codebase-archaeology-engine`, branch `main`; commits are yours.
- **Snapshot:** each builder ZIP has `SNAPSHOT_MANIFEST.sha256`; `python scripts/snapshot.py verify` compares a folder with it.
- **Files changed:** `tracking/phase-reports/PHASE_9_REPORT.md`, section 2.
- **Next exact step:** you verify Phase 9.
