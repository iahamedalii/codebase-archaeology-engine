# 09 — Project Status & Continuity

**Project:** GitHub Codebase Archaeology Engine  
**Document status:** Living status file. Phase 0 APPROVED (2026-12-01). Phase 1 not started; handoff prepared.  
**Last checkpoint:** 2026-12-01 (Phase 0 approved).  
**Purpose:** Durable continuity file for future builder/assistant sessions. Update it after every phase, major decision, setup event or verified test.

**Baseline:** the original pre-implementation version of this file had SHA-256 `6fbe09f4cf3d3481a6017a89b8b00f79a26bcc52d0d9f5335b086d2658b651c6`.  
**Location note:** this file replaces the Project Knowledge copy of Document 09; re-upload it there after each phase (ADR-0002). Detail lives in `docs/tracking/`.

## 1. Current project state

- **Project:** GitHub Codebase Archaeology Engine (portfolio/learning project). Repository name `codebase-archaeology-engine`; no license by decision. Specification package unchanged; approved decisions overlay it (`docs/DECISION_LOG.md`, `docs/tracking/SPEC_AMENDMENTS.md`).
- **Current phase:** none active. **Phase 0 is APPROVED** (2026-12-01, D-025). **Phase 1 has not started**; it waits until the user has completed their own setup (Python 3.9+, Node LTS, Docker verification) and explicitly instructs the builder to begin.
- **Completed phases with approval evidence:** Phase 0, approved by the user on 2026-12-01 (D-025). No application code exists.
- **Decisions in force:** D-001 to D-025, including: ADR-0001, ADR-0002 (wording) and ADR-0005 approved; the ZIP-based workflow with the user owning Git and GitHub (D-019); limited snippet persistence; separate graph-projection status; registration required for any analysis with no anonymous analysis or preview (D-021); quota policy (two new analyses per rolling 24 hours; before parsing refunded, after parsing begins charged, platform faults always refunded; abuse handling approved; D-022); retention/deletion rules; no paid hosting for now.
- **Open items:** none needed to start Phase 1. Later: P-007 (Phase 3), P-013 (Phase 6), P-012 (Phase 8). Open and deferred specification issues are in `docs/tracking/SPEC_ISSUES_REGISTER.md`.
- **Workflow:** the user owns all Git and GitHub operations; the builder delivers a ZIP without `.git` and secrets each phase; the user gives the builder the latest snapshot at each phase start (ADR-0002).
- **Environment:** the user's OS is Windows 11 with Docker installed (unverified). The builder's sandbox has no Docker or Neo4j.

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

- [ ] Git repository and development workspace.
- [ ] Git, Node LTS, Python pinned version, Docker/Compose, editor.
- [ ] Supabase project, Auth, provider callback and redirect URLs.
- [ ] Google provider credentials if implemented.
- [ ] GitHub OAuth provider credentials for identity login (separate from App).
- [ ] GitHub App, minimal read permissions, callback/setup URL, private key, test installation.
- [ ] PostgreSQL connection, migrations and test DB.
- [ ] Redis-compatible service, RQ, queue and worker.
- [ ] Neo4j Aura/local, credentials, constraints and test projection.
- [ ] xAI API account/key, model evaluation and quota/cost guardrails.
- [ ] Frontend deployment, API deployment and separate worker deployment.
- [ ] GitHub Actions CI/CD secrets and smoke test.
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

1. You finish your own setup: install Python 3.9+ and Node LTS (versions I will pin in Phase 1), and verify Docker with the commands in `docs/setup/LOCAL_ENVIRONMENT_PLAN.md`.
2. Your permanent folder and fresh Git history are yours to manage (commands in the same file). If you have already created your history from the earlier Phase 0 ZIP, apply the small update described in `PHASE_0_APPROVAL_UPDATE.md` (documentation changes only; no files removed).
3. When ready, run `python scripts/snapshot.py make` and give me the ZIP it creates (re-uploading the latest Phase 0 delivery is enough if nothing changed), paste your Docker verification output, and tell me explicitly to begin Phase 1.
4. I will not start Phase 1 before that.

## 13. Status updates

| Date | Phase | Status | Evidence / next step |
|---|---|---|---|
| 2026-11-30 | Specification package | Checkpoint | Documents 03-09 generated; start Phase 0 after package review |
| 2026-11-30 | Phase 0 | Executed, awaiting approval | First archive (obsolete: it contained `.git`); TE-002 to TE-004 |
| 2026-12-01 | Phase 0 | Revised after user decisions | ADR-0003 to ADR-0006, D-005 to D-017, amendments AM-01 to AM-08 |
| 2026-12-01 | Phase 0 | Consolidated | ADR-0001 approved; ZIP workflow (D-019); P-014 obsolete (D-020); registration (D-021); snapshot tooling (TE-009); ZIP verified (TE-010) |
| 2026-12-01 | Phase 0 | **APPROVED** | D-022 (quota policy), D-023 (SI-01), D-024 (ADR-0002 wording), D-025 (approval); approved ZIP verified (TE-011, TE-012); Phase 1 waits for the user's setup and explicit go-ahead |

## 14. Continuity details (Document 08 section 12)

- **Current architecture/decisions:** unchanged baseline plus amendments AM-01 to AM-09. ADR-0001, ADR-0002, ADR-0003, ADR-0004, ADR-0005 and ADR-0006 are all Accepted.
- **Pending setup credentials/resources (names only, no secrets):** none created yet. The GitHub remote exists (empty or populated by you) and is yours to manage. Needed later, in order: Python and Node on your machine; Docker verification; Supabase project; OAuth credentials for Google and GitHub login; GitHub App; Redis; Neo4j; xAI API key; hosting accounts (free tiers only for now). See `docs/setup/PROVIDER_CHECKLIST.md`.
- **Tests and results:** Phase 0 has no application code. Verification results are in `docs/tracking/TEST_EVIDENCE.md` (TE-001 to TE-012).
- **Known issues:** none in code. Specification-level items: `docs/tracking/SPEC_ISSUES_REGISTER.md` (20 entries; 14 decided, resolved or narrowed; the rest open or deferred and documented).
- **Git state:** not applicable to the builder. No Git data is delivered; the user manages Git. Suggested message for the approval update: `docs(p0): record Phase 0 approval and finalize quota policy`.
- **Snapshot identity:** `SNAPSHOT_MANIFEST.sha256` in each delivered ZIP lists every file with its SHA-256; `python scripts/snapshot.py verify` compares a folder against it.
- **Environment state:** the builder's sandbox lacks Docker and Neo4j; persistence between sessions is unverified (`docs/setup/WORKSPACE_CAPABILITIES.md`). Resume by uploading the latest snapshot; I verify it first.
- **Next exact step:** the user completes their setup and instructs the builder to begin Phase 1 (Local skeleton and reproducibility).
