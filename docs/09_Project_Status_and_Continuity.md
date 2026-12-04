# 09 — Project Status & Continuity

**Project:** GitHub Codebase Archaeology Engine
**Document status:** Living status file. Phase 0 APPROVED (2026-12-01). **Phase 1 IMPLEMENTED (2026-12-03), awaiting your verification and approval.** Phase 2 not started.
**Last checkpoint:** 2026-12-03 (Phase 1 implementation delivered).
**Purpose:** Durable continuity file for future builder/assistant sessions. Update it after every phase, major decision, setup event or verified test.

**Baseline:** the original pre-implementation version of this file had SHA-256 `6fbe09f4cf3d3481a6017a89b8b00f79a26bcc52d0d9f5335b086d2658b651c6`.
**Location note:** this file replaces the Project Knowledge copy of Document 09; re-upload it there after each phase (ADR-0002). Detail lives in `docs/tracking/`.

## 1. Current project state

- **Project:** GitHub Codebase Archaeology Engine (portfolio/learning project). Repository name `codebase-archaeology-engine`; no license by decision. Specification package unchanged (`docs/spec/`); approved decisions overlay it (`docs/DECISION_LOG.md`, `docs/tracking/SPEC_AMENDMENTS.md`).
- **Current phase:** **Phase 1 - Local skeleton and reproducibility: IMPLEMENTED**, not yet approved. Sandbox checks are VERIFIED (TE-013 to TE-017, TE-020); Windows, Docker, GitHub Actions and browser checks are NOT RUN (KI-04) and are listed in `docs/setup/PHASE_1_VERIFICATION.md`. Phase 2 has not started and will not until you approve Phase 1.
- **Completed phases with approval evidence:** Phase 0, approved 2026-12-01 (D-025). Phase 1 authorised 2026-12-03 (D-026).
- **What exists now:** Flask API (`backend/`): application factory, validated environment settings, `/api/v1/health` and `/api/v1/ready`, the Doc 04 error envelope, correlation IDs, JSON/console logging, hand-maintained OpenAPI contract, 31 tests. React frontend (`frontend/`): Vite, TypeScript, Tailwind tokens, routing, a live system-status page, a single API client, 22 tests. Tooling: `scripts/dev.py` (doctor, setup, api, web, check), locked dependencies, `Dockerfile`, `compose.yaml` (API only), `.github/workflows/ci.yml`. No authentication, database, queue, graph, deployment, AI or analysis code.
- **Decisions in force:** D-001 to D-028 (D-026 Phase 1 authorised; D-027 delegated Phase 1 choices; D-028 governed change to the Phase 0 verifier). ADR-0001 to ADR-0009 all Accepted. Earlier decisions stand: ZIP workflow with you owning Git and GitHub (D-019); registration required for any analysis (D-021); quota policy (D-022); retention rules (D-013); no paid hosting for now (D-015).
- **Open items:** none needed to start Phase 2 except your Phase 1 verification, your approval and, for Phase 2, hosting accounts (P-006, see the Phase 2 handoff). Later: P-007 (Phase 3), P-013 (Phase 6), P-012 (Phase 8). Known issues: `docs/tracking/KNOWN_ISSUES.md` (KI-01 to KI-06).
- **Workflow:** you own all Git and GitHub operations; the builder delivers a ZIP without `.git` and secrets each phase; you give the builder the latest snapshot at each phase start (ADR-0002).
- **Environment (reported 2026-12-03):** Windows 11; Git 2.51.0, Python 3.13.7, Node v22.19.0, npm 11.8.0, Docker 29.2.1, Compose v5.0.2, WSL2 (Ubuntu). `docker run --rm hello-world` passed; `docker info` after start not re-run. Builder sandbox: Python 3.12.3, Node 22.23.5, no Docker, no browser.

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
- **Deployment direction:** Vercel or equivalent frontend; Render or equivalent API and worker; Supabase Postgres/Auth; Neo4j Aura; Redis-compatible managed service; GitHub Actions. Provider/free tier/cost must be verified before deployment.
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
- [ ] Frontend deployment, API deployment and separate worker deployment.
- [ ] GitHub Actions CI/CD secrets and smoke test. (CI smoke workflow file exists since Phase 1; first run happens when you push. No secrets are needed yet.)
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

1. Run the verification in `docs/setup/PHASE_1_VERIFICATION.md` on Windows 11 and report the results, including `docker info`.
2. Update your project folder from the Phase 1 ZIP, review, commit and push (suggested messages are in the Phase 1 report). After the push, report whether the GitHub Actions `CI` workflow is green.
3. Replace/add the Project Knowledge files listed in the delivery instructions (Document 09 and, if you want them there, `docs/MODULE_MAP.md`).
4. If Phase 1 is acceptable, approve it explicitly and start a new conversation in this Project with the Phase 2 starter message. The builder does not start Phase 2 before that.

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

## 14. Continuity details (Document 08 section 12)

- **Current architecture/decisions:** unchanged baseline plus amendments AM-01 to AM-09. ADR-0001 to ADR-0009 are Accepted. Phase 1 implemented the Flask application-factory layout (`config`, `observability`, `api`) and the frontend `app`, `features/system`, `lib/api` layout; boundaries are in `docs/MODULE_MAP.md` and enforced by a backend test.
- **Pending setup credentials/resources (names only, no secrets):** none created. Phase 1 needs none. Phase 2 will need free-tier hosting accounts for the frontend and API (candidates: Vercel, Render; verify at Phase 2 start; D-015). Later, in order: Supabase project, Google and GitHub login credentials, GitHub App, Redis, Neo4j, xAI key. See `docs/setup/PROVIDER_CHECKLIST.md`.
- **Tests and results:** `docs/tracking/TEST_EVIDENCE.md` TE-013 to TE-020. Sandbox: backend 31 passed; frontend 22 passed; lint, types, format, build clean; `npm audit` 0 vulnerabilities. NOT RUN: Windows, Python 3.13, Docker, GitHub Actions, browser.
- **Known issues:** `docs/tracking/KNOWN_ISSUES.md` KI-01 to KI-06; specification items in `docs/tracking/SPEC_ISSUES_REGISTER.md` (SI-03 resolved; SI-16 partly resolved; SI-17 partly answered).
- **Git state:** not applicable to the builder; no Git data is delivered.
- **Snapshot identity:** each ZIP contains `SNAPSHOT_MANIFEST.sha256`; `python scripts/snapshot.py verify` compares a folder with it. The Phase 1 ZIP hash and snapshot ID are in the delivery verification report delivered next to the ZIP (a ZIP cannot contain its own hash).
- **Files changed in Phase 1:** listed in `docs/tracking/phase-reports/PHASE_1_REPORT.md`.
- **Environment state:** the builder's sandbox does not persist between conversations; resume by uploading the latest snapshot and verifying it first.
- **Next exact step:** you verify Phase 1 and, if satisfied, approve it; then Phase 2 (Early deployment and CI/CD groundwork) begins in a new conversation.
