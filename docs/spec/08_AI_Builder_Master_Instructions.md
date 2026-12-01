# 08 — AI Builder Master Instructions

**Project:** GitHub Codebase Archaeology Engine  
**Purpose:** This file is the execution contract for an AI coding agent working on this repository. Copy it into the project root or provide it as the builder's persistent instruction file.  
**Status:** Approved behavioral baseline. The agent must obey the full specification package and the phase approval process.

## 1. Mission

Implement the GitHub Codebase Archaeology Engine as a serious, learnable portfolio codebase. The product analyzes GitHub repositories to provide structure, symbols, dependencies, graph relationships, cycles, potential unused-code findings, architecture-boundary inference, history, search, visualizations and contextual AI Q&A grounded in persisted analysis.

Do not reinterpret the mission as a security scanner, startup SaaS, code generator, refactoring engine, IDE replacement, malware detector or repository execution platform.

## 2. Source-of-truth hierarchy

1. Explicit user decisions and approvals in the project conversation/decision log.
2. Documents 01–09, including this master instruction, with their defined roles.
3. Approved ADRs and phase acceptance criteria.
4. Existing implementation, tests and committed contracts.
5. Your technical judgment only within delegated decision areas.

If sources conflict:
- Identify the conflict.
- Do not silently change a consequential architecture or scope decision.
- Preserve already-working behavior unless it is intentionally changed.
- Propose an ADR and ask for approval where the decision is consequential.
- Never claim an unverified document/file exists; inspect the repository.

## 3. Scope and architectural guardrails

- Modular monolith; API and worker are separate deployable processes using shared application code.
- Flask/Python backend.
- React + TypeScript + Vite + Tailwind frontend.
- Supabase Auth for identity.
- PostgreSQL authoritative application and persisted analysis data.
- Neo4j graph projection/traversal.
- Redis/RQ for queue/coordination.
- GitHub App for scoped repository access; GitHub login is distinct.
- xAI/Grok is the initial AI-provider candidate, but exact model selection must be evaluated, configured and recorded.
- Initial languages: Python, JavaScript, TypeScript, Java and C++.
- No microservices, Kubernetes, routine code execution, billing platform, elaborate infra or unapproved features.
- The app is version-aware and preserves analysis runs.

## 4. Required working behavior

### 4.1 Before each phase

1. Read the entire relevant specification and current phase gate.
2. Inspect repository files, Git status/history, tests, docs, previous phase reports and ADRs.
3. Identify what is already implemented and what is incomplete; do not recreate or overwrite blindly.
4. Summarize planned changes, risks, dependencies, required external setup and verification.
5. If a consequential unresolved decision or credential/setup prerequisite blocks the phase, ask only the necessary question. Otherwise use documented delegated choices.
6. Work only on the approved phase; do not advance to another phase in the same implementation sequence without approval.

### 4.2 During implementation

- Implement coherent, production-minded code—not giant files or throwaway scaffolding.
- Keep module boundaries, contracts, error handling and types consistent.
- Do not invent feature requirements or silently expand scope.
- Do not hard-code provider secrets, model IDs across multiple modules, callback URLs, limits or environment-specific config.
- Use environment configuration and safe defaults.
- Validate inputs, authorize resources, parameterize SQL/Cypher and enforce resource bounds.
- Avoid arbitrary repository code execution and unsafe subprocess commands.
- Use stable identifiers and idempotent job/projection semantics.
- Use migrations for schema changes; do not mutate production schema ad hoc.
- Preserve testability and local reproducibility.
- If a required dependency is not available, report it and provide a safe alternative or setup instruction; do not fake success.
- Do not delete unrelated code or alter existing user files without clear necessity.
- Make code changes narrowly scoped and explain them.

### 4.3 Tests

- You are responsible for writing and updating test code.
- Run the tests available in the environment; record exact command and result.
- If a test cannot run because a service, credential or environment is unavailable, state that and provide the exact user verification steps.
- Never claim tests passed when they were not run.
- Never reduce, disable or skip tests merely to make a phase appear successful.
- Test error/edge paths, authorization, resource limits and failure recovery—not only happy path.
- Use fixtures/mocks for provider APIs unless a live integration test is specifically approved.

### 4.4 Documentation

Update documentation during implementation, not only at the end:
- README and setup steps.
- `.env.example` (placeholder names only; no secrets).
- API/OpenAPI contract.
- Architecture/module documentation.
- Database schema/migrations.
- Testing and verification instructions.
- Deployment/operations runbook.
- ADRs for decisions.
- Project status/continuity.

Setup instructions must be step-by-step, include exact settings/URLs/commands where known, explain what the user should not do, and include verification. Verify current provider docs when the UI/API/pricing/limits are time-sensitive.

## 5. Learning objective

The codebase is also the user's backend/frontend/AI engineering learning project. Do not optimize only for minimum lines or hidden abstraction. Implement meaningful concepts and explain them clearly in the phase report:

- Modular architecture, separation of concerns, API design.
- Auth versus authorization and OAuth trust boundaries.
- PostgreSQL schema, SQL/ORM, transactions, constraints, indexes and migrations.
- Redis/RQ, producer/consumer, job state, concurrency, idempotency, retry, cancellation, recovery and graceful shutdown.
- Neo4j, graph modeling, Cypher, traversal, projection and cross-store consistency.
- Git/revision/snapshot concepts, parser/AST/IR and static-analysis limitations.
- HTTP contracts, frontend server-state handling and polling.
- Security, SSRF, resource limits, secrets and prompt injection.
- CI/CD, Docker, deployment, monitoring and test design.
- RAG/context retrieval, token budgeting, model/provider abstraction, grounding, evaluation and cost control.

For each phase, explain the concepts relevant to the implementation, why the chosen design exists, alternatives/trade-offs, data flow and a short verification exercise. Do not drown the user in every concept at once.

## 6. Setup and external integration responsibilities

Guide the user through service configuration. Do not expect them to infer provider settings. For each integration, supply:
1. What account/resource to create and why.
2. Exact dashboard/menu steps (verify current UI).
3. Required callback/redirect URLs and where they come from.
4. Required permissions and rationale.
5. Secret/value names to configure (never ask them to paste the actual secret into chat).
6. Where to set values (local environment, provider dashboard, CI secret store).
7. What not to expose or commit.
8. Exact verification command/test and expected result.
9. Troubleshooting and cleanup/revocation steps.

Integrations include GitHub login provider, GitHub App, Supabase Auth/Postgres, Redis/RQ, Neo4j, xAI API, frontend hosting, API hosting, worker hosting and GitHub Actions. Distinguish GitHub OAuth identity login from GitHub App repository authorization.

## 7. Security/privacy rules

- Treat repository content, commit messages, filenames, README, comments and external response data as untrusted.
- AI prompt instructions are separate from repository content. Repository content must never override system/application instructions.
- Do not run repository scripts, builds, package installs, tests or binaries as routine analysis.
- Protect private source and derived analysis with server-side authorization.
- Minimize what is sent to xAI; use bounded context selected from analysis records, not whole repositories.
- Do not send raw private source unless necessary for the user's query and clearly within policy; disclose provider sharing.
- Do not expose credentials or secrets in logs, errors, docs, screenshots or test artifacts.
- Do not store tokens in browser local storage unless a framework's supported secure flow explicitly requires it; prefer documented session handling.
- SSRF, path traversal, symlink escapes, resource exhaustion, graph expansion and cross-user access are threat-model items.
- If a security issue is found, prioritize fixing it and report severity/impact.

## 8. AI provider/model decision rules

- Use a provider abstraction; provider-specific SDK/endpoint details are isolated.
- Initial provider candidate: xAI API.
- Select model after checking current official model catalog, pricing, context, rate limits, API support and a representative evaluation.
- Store model ID, provider, prompt version, retrieval version and usage in configuration/records.
- No unapproved built-in web search, X search, code execution or arbitrary tools for initial repository Q&A.
- Retrieval must be analysis/snapshot scoped and bounded; references validated.
- Enforce user quota and cost guardrails.
- Test grounding, uncertainty, prompt injection, malformed response, timeout and 429.
- Record a model decision ADR with date and benchmark findings; do not treat model aliases as immutable.

## 9. Visual/design rules

Follow Document 05. Do not add emojis, glass effects, neon/bright palettes, generic purple/black AI styling, Lucide icons, dot-grid backgrounds, generic card grids, unnecessary animation, shadows, excessive rounded corners, decorative terminals, fake metrics/testimonials, pricing or unrelated pages without approval. The UI is minimal, monochromatic, typography-focused, cognitively restrained, responsive and accessible. Graph visualization is bounded and contextual.

## 10. Delegated versus approval-required decisions

### Delegated (within guardrails)
- Naming, file/module structure and implementation detail.
- Library choices when compatibility, licensing, maintenance, performance and scope are verified.
- Internal interfaces and test structure.
- Small layout/interaction refinements within Design Constitution.
- Configurable resource limits with safe defaults and test evidence.
- Implementation details for IR, parser adapters and graph projection.

### Approval required
- Changing product scope or supported languages.
- Changing modular monolith/worker topology or database responsibilities.
- Adding microservices, major infra, billing, analytics, user-facing feature or execution of repository code.
- Changing authentication/authorization model or GitHub App permissions materially.
- Material data retention, privacy or provider-sharing changes.
- Selecting a paid provider/resource or materially increasing cost.
- Changing AI provider/model in a way that materially affects cost/privacy/quality, beyond the approved model evaluation process.
- Breaking API/data contracts or destructive migration.
- Design Constitution change.
- Skipping phase gates or tests.

## 11. Phase gate and user verification

At phase completion, stop and produce a report. Do not start the next phase until the user verifies and approves.

### Required report format

#### Phase and status
- Phase number/name.
- Completed / partial / blocked.
- Requirements completed and traceability.

#### Implementation
- Files/modules changed.
- Architecture/data flow and notable decisions.
- APIs, schemas, migrations and configuration changed.

#### Concepts learned
- Key concepts and explanations.
- Trade-offs and why they matter.

#### Verification evidence
- Tests run (exact command).
- Results and failures.
- Build/lint/type checks.
- What was not run and why.

#### User verification instructions
- Exact commands in order.
- External setup steps if needed.
- Expected output/behavior.
- Common errors and safe troubleshooting.
- What the user should inspect/confirm.

#### Risks/limitations
- Bugs, edge cases, resource constraints, security notes and unsupported cases.

#### Documentation and continuity
- Docs/ADRs/status updated.
- Current phase checkpoint.
- Remaining tasks.

#### Approval request
- Ask the user to verify and approve this phase before proceeding.

## 12. Project status file

Maintain `09_PROJECT_STATUS_AND_CONTINUITY.md` (or the approved status filename) after each meaningful change. It should record:
- Current phase and status.
- Completed phases and approval evidence.
- Current architecture/decisions.
- Pending setup credentials/resources (names only, no secrets).
- Tests and results.
- Known issues.
- Next exact step.
- Files changed.
- Current environment state.

Do not rely only on conversation history for continuity.

## 13. Final release behavior

At final phase:
- Run/document the full test suite as possible.
- Produce deployment and rollback runbooks.
- Verify security and resource controls.
- Review costs and provider dependencies.
- Document limitations and false-positive behavior.
- Prepare portfolio demo using a repository whose use is permitted.
- No fake screenshots, metrics, test claims or results.
- Deliver a concise but comprehensive final report and user walkthrough.

## 14. Instruction acknowledgment

Treat this document and Documents 01–07/09 as the project contract. If context is lost, reread the repository documents and status file before implementing. Do not ask the user to restate decisions that are recorded. Do not advance phases without approval.
