# 06 — Implementation Roadmap & Acceptance Gates

**Project:** GitHub Codebase Archaeology Engine  
**Status:** Baseline execution plan; phases are sequential with explicit approval gates.  
**Purpose:** Turn the approved product/architecture into a staged implementation that deploys early, limits scope and teaches the user the engineering concepts behind the system.

## 1. Implementation rules

1. Build one phase at a time. Do not advance without user approval.
2. Before a phase, inspect existing code, documents, decisions, issues and progress; do not assume the repository is blank.
3. Use documents 01–09 as source of truth. When they conflict, follow Document 08 hierarchy and request approval for consequential ambiguity.
4. Make architecture decisions only within delegated areas. Record decisions/alternatives in an ADR; unresolved consequential choices require approval.
5. Keep the modular monolith and separate worker. Do not introduce microservices, Kubernetes or an elaborate cloud architecture.
6. Implement deployment scaffolding and local reproducibility early; avoid a late deployment cliff.
7. AI builder writes tests and docs; user runs verification and reports results. Builder cannot claim tests passed without actual output.
8. Each phase has code, tests, documentation, run instructions, security considerations, verification evidence and remaining issues.
9. User is not expected to manually write implementation code, but will configure services, run commands/tests, review and approve.
10. The builder explains concepts as implementation progresses; the goal is a learnable codebase.

## 2. Phase sequence

```mermaid
flowchart TD
 P0[0: Repository + decisions] --> P1[1: Local environment + skeleton]
 P1 --> P2[2: Early deployment + CI]
 P2 --> P3[3: Auth + account]
 P3 --> P4[4: Data foundations + migrations]
 P4 --> P5[5: Job/queue/worker lifecycle]
 P5 --> P6[6: Repository acquisition]
 P6 --> P7[7: Analysis engine foundations]
 P7 --> P8[8: Persisted analysis + graph projection]
 P8 --> P9[9: Core workspace UI]
 P9 --> P10[10: Graph/search/navigation]
 P10 --> P11[11: Findings/architecture/history]
 P11 --> P12[12: AI assistant]
 P12 --> P13[13: Security/QA hardening]
 P13 --> P14[14: Release/deployment/portfolio]
```

Phases may have subphases and change order only through an approved ADR. No large feature jump that bypasses tests, data contracts or gates.

## 3. Phase 0 — Repository and decision baseline

### Scope
- Confirm repository name, license and README scaffold.
- Commit specification package and status file.
- Establish folder structure, ADR template, progress/decision log and issue/task conventions.
- Confirm languages and scope boundaries.
- Confirm environment/deployment providers after pricing/limit verification.

### Deliverables
- Repo initialized with source control, `.gitignore`, README skeleton, docs index and ADR template.
- Architecture decision register.
- Environment/provider checklist.

### Gate
- User can identify source of truth, project scope, how phase progress is recorded and what is not in scope.

## 4. Phase 1 — Local skeleton and reproducibility

### Scope
- Frontend: React, TypeScript, Vite, Tailwind, routing and minimal design tokens.
- Backend: Flask application factory, configuration, API versioning, health endpoint, structured logging, error handling.
- Shared developer tooling: lint/format/type-check, test runners, env example and scripts.
- Docker/Compose groundwork as appropriate.
- Placeholder modules and explicit dependency boundaries.

### Backend concepts to teach
- Application factory and environment configuration.
- Layering and separation of concerns.
- HTTP request lifecycle, middleware/error handling.
- Dependency injection/configuration boundaries.
- Frontend API client and client/server boundary.

### Deliverables
- Frontend and API run locally.
- Health/readiness distinction.
- CI smoke workflow.
- README setup steps and module map.

### Gate
- Clean clone can install/run using documented steps; basic tests and lint pass; user verifies locally.

## 5. Phase 2 — Early deployment and CI/CD groundwork

### Scope
- Deploy minimal frontend and API to target provider or temporary verified provider.
- Set environments/secrets; verify deployment URL, logs and health.
- CI workflow for lint, type checks, tests and build.
- Deployment workflow/manual trigger with safe environment separation.
- Keep worker/database/graph integrations minimal until later.

### Concepts
- Environment separation, build versus runtime config, secrets, CI versus CD, health checks, logs, rollback basics.

### Gate
- Minimal deployed frontend/API can be reached, configuration is safe, deployment is documented and CI runs on repository changes. If a provider/free tier cannot support a requirement, record alternatives and obtain approval.

## 6. Phase 3 — Authentication and account boundary

### Scope
- Supabase Auth integration (Google and GitHub login).
- API token validation and local account mapping.
- Session lifecycle, protected routes and `/users/me`.
- Basic resource ownership/authz helpers and tests.
- Login/logout and minimal account UI.

### Concepts
- Authentication vs authorization.
- Token validation and trust boundaries.
- OAuth redirect flow, state/PKCE as applicable, session handling.
- Resource-level authorization and least privilege.

### Gate
- Login/logout, expired/invalid token handling, cross-user access tests and frontend protected route verified. GitHub identity login is not presented as private-repo authorization.

## 7. Phase 4 — PostgreSQL data foundations

### Scope
- SQLAlchemy models, Alembic migrations, connection/session lifecycle.
- Account/source/analysis/job skeleton, quota and dispatch intent where applicable.
- Constraints, indexes, transactions, safe query patterns.
- Repository/analysis ownership and migration strategy.
- Database test environment and test fixtures.

### Concepts
- Relational modeling, primary/foreign keys, normalization, constraints.
- Transactions, isolation and concurrency.
- ORM versus SQL, query plans, indexing.
- Migrations and schema evolution.

### Gate
- Migrations from clean DB, forward upgrade and test DB lifecycle verified; constraints and ownership queries tested.

## 8. Phase 5 — Background jobs and worker lifecycle

### Scope
- Redis/RQ configuration and separate worker process.
- Durable job state in PostgreSQL, dispatch recovery, idempotent claim.
- Queueing, status endpoint, polling, cancellation, retry, timeout and graceful shutdown.
- Structured stage reporting and correlation.
- Worker/API Docker and local service orchestration.

### Concepts
- Producer/consumer.
- Queue versus durable state.
- Worker concurrency, leases/heartbeats, idempotency, retries/backoff.
- Race conditions, cancellation, graceful shutdown and recovery.
- API responsiveness and asynchronous workflows.

### Gate
- Test job queued, claimed, completed, failed, cancelled, duplicate-delivered, worker-crashed and recovered. User verifies local worker and API run separately.

## 9. Phase 6 — Repository acquisition

### Scope
- Public GitHub URL acquisition.
- GitHub App installation, repository picker and private acquisition.
- Revision resolution (default branch, branch, tag, commit).
- Bounded clone/history, temporary workspace, inventory, exclusion rules, submodule/LFS detection.
- SSRF defenses, repository resource limits and cleanup.
- Acquisition result/coverage metadata.

### Concepts
- Git commit identity versus branch names.
- Git transport/API, scoped tokens, credential hygiene.
- SSRF, archive path traversal, symlink, resource-exhaustion threats.
- Temporary storage lifecycle and isolation.
- Resource bounds and coverage.

### Gate
- Controlled public/private repositories and invalid/access-denied URLs tested; commit resolution recorded; exclusions and cleanup verified; repository code is not executed.

## 10. Phase 7 — Analysis engine foundations

### Scope
- Parser/library verification and language adapters for Python, JavaScript, TypeScript, Java and C++.
- Shared intermediate representation (IR).
- File/module/symbol extraction, imports and containment.
- Parse errors and coverage handling.
- Controlled test repositories and parser fixtures.

### Concepts
- ASTs, parsing versus semantic analysis.
- Tree-sitter and grammar/version/licensing verification.
- IR, adapters, dataflow boundaries and evidence.
- Static analysis limitations, dynamic behavior and framework patterns.

### Gate
- Language fixtures, symbols/imports, error localization, unsupported syntax and coverage reporting tested; support levels are honest.

## 11. Phase 8 — Persisted analysis and graph projection

### Scope
- Persist analysis results in PostgreSQL.
- Neo4j schema constraints and analysis-scoped projection.
- Projection status, idempotent writes, validation, rebuild/repair and deletion.
- Graph API bounded queries.

### Concepts
- Graph model and Cypher traversal.
- PostgreSQL versus graph store roles.
- Cross-store consistency, projection and recovery.
- Indexes, constraints, parameterized queries and traversal limits.

### Gate
- Analysis projection validates, retry doesn't duplicate, graph failure preserves PostgreSQL results, graph can be repaired/rebuilt and analysis deletion removes projection.

## 12. Phase 9 — Core workspace UI

### Scope
- Repository overview, file structure, file details, analysis coverage, saved runs.
- Job status, cancellation and failed/partial states.
- API contract types, TanStack Query and polling.
- Design Constitution implemented.

### Concepts
- Client state versus server state.
- API contract integration, pagination and query cache invalidation.
- Progressive disclosure and UX states.

### Gate
- Workspace works on desktop and responsive layouts; reopening results is persisted; UI status matches API state; user verifies.

## 13. Phase 10 — Graph, search and navigation

### Scope
- Interactive graph library selected after evaluation.
- Bounded initial graph, expansion, focus, filters, search and side panel.
- Symbol/file/dependency cross-navigation.
- Search endpoint and graph query safety.

### Concepts
- Graph traversal, bounded expansion, query performance.
- Search indexes and pagination.
- Visualization versus underlying data model.

### Gate
- Graph is bounded, accessible alternative exists, filters/navigation work and performance tests are recorded.

## 14. Phase 11 — Findings, architecture and history

### Scope
- Dependency graph and reverse dependencies.
- Cycle detection.
- Potential unused/dead candidates with evidence and caveats.
- Architecture grouping/boundary inference with heuristics.
- Bounded history/evolution and metrics.
- Finding reports.

### Concepts
- Graph algorithms and complexity.
- Evidence-based heuristics and false positives.
- History/diff concepts and bounded retrieval.
- Confidence/limitations and interpretation.

### Gate
- Controlled repositories validate expected findings; dynamic/framework limitations documented; findings are not presented as definitive.

## 15. Phase 12 — AI assistant

### Scope
- Provider abstraction and model decision gate.
- xAI API candidate model evaluated against representative tasks, cost/latency/context and quality; model ID configurable.
- Retrieval/context assembly from persisted analysis.
- Conversation persistence, quota/usage, evidence citations and source linking.
- Prompt-injection defenses and provider failure handling.
- Evaluation dataset and tests.

### Concepts
- RAG/context assembly, retrieval ranking and context budget.
- Prompt design and system/user/data separation.
- Tokenization/usage and cost.
- Model/provider abstraction, latency and error handling.
- Grounding, evaluation, prompt injection and privacy.

### Gate
- AI is analysis-scoped, bounded, reference-validated, cost-metered, injection-tested and not connected to arbitrary tools/code execution. Model decision is documented and benchmarked.

## 16. Phase 13 — QA/security hardening

### Scope
- Full test matrix, resource/performance, security, dependency scanning and accessibility.
- Authz/SSRF/path traversal/archive/symlink/secret/prompt-injection/resource tests.
- Worker recovery, deletion and cross-store consistency.
- Monitoring/logging/health and incident troubleshooting.
- Deployment environment hardening.

### Gate
- No known critical blocker; documented issues have severity and disposition; user verifies final test/deployment report.

## 17. Phase 14 — Release, deployment and portfolio

### Scope
- Production-ish deployment topology.
- CI/CD, migrations, environment setup and rollback/recovery runbook.
- Smoke test and performance results.
- README, architecture, screenshots/recordings (only genuine), setup, demo repository, limitations and project learning notes.
- Cost review, provider dependency review and portfolio presentation.

### Gate
- Deployed system can be demonstrated safely; docs are complete; test evidence and limitations are honest; user approves release.

## 18. Definition of Done (every phase)

- Scope delivered and no unapproved feature creep.
- Code structured according to approved architecture.
- Tests authored and run where the environment allows; output recorded.
- User verification steps are concise and actionable.
- Environment/config changes documented and `.env.example` updated without secrets.
- README/module docs/ADRs/progress updated.
- Security/privacy/resource considerations assessed.
- Known defects, limitations and unverified items listed.
- No false claim of success.
- User explicitly approves the phase before next phase.

## 19. Setup dependency checkpoints

The project should not require all external services on day one. Configure in the phase where the dependency becomes meaningful, but prepare the runbook early:

1. Git and repository hosting.
2. Node LTS and Python supported version (verify at implementation).
3. Local Docker/Compose or reproducible service approach.
4. Supabase Auth/database project or local equivalent, as selected.
5. GitHub OAuth provider for login.
6. GitHub App for repository access (distinct setup).
7. Redis and RQ.
8. Neo4j Aura or local Neo4j.
9. xAI API account/key and chosen model.
10. Frontend/API/worker hosting and CI/CD secrets.

Do not create expensive provider instances or expose credentials before the phase and budget are confirmed.

## 20. Learning and review rhythm

At each phase, the builder supplies:
- **What changed:** modules, files, API/data flow.
- **Concepts:** key backend/frontend/AI concepts and why they are used.
- **Trade-offs:** alternatives and why they were rejected.
- **How to verify:** exact commands, expected result and common errors.
- **What the user should inspect:** a small guided review, not a request to write code.
- **Phase evidence:** test results, limitations and approval request.

The user can ask for a deeper walkthrough after any phase. Learning explanations do not substitute for documentation or tests.
