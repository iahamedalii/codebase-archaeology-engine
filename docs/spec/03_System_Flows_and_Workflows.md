# 03 — System Flows & Workflow Specification

**Project:** GitHub Codebase Archaeology Engine  
**Status:** Specification baseline; implementation details are governed by Documents 02 and 04.  
**Purpose:** Define observable end-to-end behavior, sequence, state transitions, failure handling and recovery. This document describes workflows, not a second source of truth for database columns or HTTP schemas.

## 1. Workflow principles

1. The API accepts, validates, authorizes, records and coordinates work; it does not perform a full repository analysis in the request thread.
2. A repository source, a selected revision, an analysis execution and its persisted result are distinct concepts. An execution is not silently overwritten by another execution.
3. The resolved Git commit hash is the immutable identity of the analyzed revision. Branch names and tags are mutable references and must be resolved and recorded.
4. PostgreSQL is authoritative for application records, analysis/job lifecycle and persisted queryable results. Neo4j stores analysis-scoped graph projections. Redis is queue/coordination infrastructure, not the durable authority.
5. Workflows must be idempotent where possible; retry must not create uncontrolled duplicate records or leak temporary workspaces.
6. Cancellation is cooperative. A cancellation request does not imply that every external operation stops immediately; the job must reach and record a terminal state.
7. Progress is stage-based and evidence-based. Do not invent percentage precision when the pipeline cannot measure it.
8. Each user-facing result must disclose material limitations such as unsupported language coverage, excluded files, incomplete history or parser failures.

## 2. Actors and system boundaries

- **Browser:** React application, session-aware UI, repository selection, analysis status polling and result navigation.
- **API:** Flask HTTP process; validates input, resolves auth/ownership, creates records, enqueues work, serves persisted results and AI context.
- **Worker:** RQ process; acquires repository content, runs bounded analysis, writes results and graph projection, reports progress and cleanup.
- **PostgreSQL:** durable users/authorization mappings, repository sources, analysis executions, job state, results, quotas, conversations, usage and audit-like operational records.
- **Neo4j:** analysis-scoped graph nodes and edges, query/traversal projection.
- **Redis:** RQ queue, short-lived coordination, cache/rate-limit primitives where justified.
- **GitHub:** source acquisition, metadata and installation/token operations.
- **Supabase Auth:** user identity and login providers; identity is distinct from GitHub App repository access.
- **xAI API:** optional model inference over bounded, selected analysis context.

## 3. High-level lifecycle

```mermaid
flowchart TD
 A[User selects repository and revision] --> B[API validates and authorizes]
 B --> C[Create analysis and job records]
 C --> D[Queue job]
 D --> E[Worker claims job]
 E --> F[Acquire temporary checkout]
 F --> G[Resolve and record commit]
 G --> H[Filter and inventory files]
 H --> I[Parse and normalize]
 I --> J[Run analysis modules]
 J --> K[Persist PostgreSQL results]
 K --> L[Write graph projection to Neo4j]
 L --> M[Validate projection and coverage]
 M --> N[Finalize analysis and job]
 N --> O[Workspace displays persisted result]
 F --> X[Failure/cancel path]
 G --> X
 H --> X
 I --> X
 J --> X
 K --> X
 L --> X
 M --> X
 X --> Y[Record outcome, clean temp, reconcile if needed]
```

## 4. Identity, login and repository authorization

### 4.1 Login with Supabase Auth

1. Browser chooses Google or GitHub identity login.
2. Supabase Auth performs provider authorization and returns the application session according to the configured client flow.
3. Frontend validates session presence and routes to the app; the API receives the bearer token.
4. API validates token signature/claims using the supported Supabase mechanism and resolves the local account mapping. It never trusts a user ID supplied in a request body to establish identity.
5. API applies ownership/resource checks on every repository, analysis, conversation, job and result request.
6. Login via GitHub OAuth is not equivalent to installing the GitHub App. Private-repository access is unavailable until a separate, scoped installation/authorization flow succeeds.

### 4.2 GitHub App installation and repository access

```mermaid
sequenceDiagram
 participant U as User
 participant F as Frontend
 participant A as API
 participant G as GitHub
 participant P as PostgreSQL
 U->>F: Connect GitHub repositories
 F->>A: Request installation URL
 A->>P: Verify session, create state/intent
 A-->>F: GitHub installation URL
 F->>G: Open install/authorize flow
 U->>G: Select account and repositories; approve
 G-->>F: Redirect to configured callback (installation context)
 F->>A: Callback details + state (or callback handled server-side)
 A->>G: Validate installation and exchange/verify credentials
 A->>P: Store installation/account mapping and encrypted credential material if required
 A-->>F: Connection status and allowed repository selection
 F-->>U: Connected state
```

Implementation must use a server-validated state value, secure callback handling, the least-privilege GitHub App, short-lived installation tokens, and the official token flow. Exact callback route and deployment URLs are configured in Document 07 and the implementation's environment file. Do not place App private keys or installation tokens in browser storage.

**Access rules:**
- Use installation tokens for repository access, limited to repositories and permissions granted by the installation.
- The application must re-check that the installation can access the selected repository and that the current user is permitted to use the app's stored connection.
- When access is revoked, new acquisitions must fail safely; persisted results follow the project's retention/deletion policy rather than being silently exposed.
- Avoid broad organization permissions. Request read-only repository Contents and Metadata initially; add permissions only if an implemented feature requires them and document the reason.
- Webhooks are not required for the initial analysis workflow. If later added for installation lifecycle/revocation, validate signatures, event types, delivery IDs and replay handling.

## 5. Anonymous public repository workflow

1. User submits a public repository URL.
2. API parses and validates URL against supported Git hosts (initially GitHub); reject malformed URLs, unsupported hosts and unsafe URL forms.
3. API performs server-side SSRF defenses: allow only the approved host and its known Git transport/API endpoints; prevent redirect-to-private-address and DNS rebinding paths; never fetch arbitrary user-provided schemes or hosts.
4. API creates a limited anonymous session/workflow record and checks anonymous quota and resource limits.
5. Repository is queued with a public-source acquisition mode. No user identity is inferred.
6. Worker retrieves only allowed repository content, resolves a revision, and records commit and acquisition coverage.
7. Anonymous result may be restricted (size, history depth, features, retention and export). A user can sign in and claim/save a result only through a safe ownership-transfer process.
8. Expiry/cleanup removes anonymous access and temporary artifacts according to policy. Saved persistent analysis is not made public merely because the source repository is public.

## 6. Repository selection, revision resolution and analysis creation

1. User selects a repository from GitHub App repository picker or enters a public URL.
2. User selects target: default branch, branch, tag or commit. Default branch is a convenience reference, not immutable identity.
3. API validates selection, source access, quota, request limits, analysis configuration and any required account state.
4. API creates a repository/source record if absent (or reuses an authorized existing source) and a distinct analysis execution record.
5. Analysis execution captures request intent, configuration version, source mode, requested revision and status. It does not yet claim a resolved commit.
6. API creates durable job state and an outbox/dispatch strategy (or equivalent recovery mechanism) so database commit and queue dispatch failure are detectable.
7. API responds with a job/analysis identifier and status resource; the frontend transitions to the processing view.

## 7. Queueing, worker claim and duplicate prevention

1. Dispatcher sends a job ID to Redis/RQ only after durable job state exists.
2. Worker claims the queued job and atomically verifies the PostgreSQL state/version before transitioning to running.
3. A duplicate queue message must not start a second active execution. Use a claim/lease or state-transition guard and a stable execution ID.
4. Worker creates an isolated temporary workspace with a unique path, restricted permissions and bounded disk use.
5. Worker records worker identity/heartbeat where appropriate, stage and timestamps. The job's authoritative state is in PostgreSQL.
6. A worker restart must identify abandoned running jobs and reconcile them (requeue only if safe; otherwise mark recoverable failure). Do not assume Redis persistence is sufficient.

## 8. Acquisition and snapshot flow

1. Worker reads the source mode and revision request from durable records.
2. For private repositories, it obtains a short-lived installation token from the stored installation identity, not from the browser.
3. For public repositories, it uses a constrained public retrieval route.
4. Worker retrieves a bounded Git checkout/history. Full clone is not a default for large repositories; acquisition depth and file/history limits are configurable.
5. Resolve the selected branch/tag/default branch to a commit hash and record it before analysis. If the target changes while the job is running, the recorded commit is still the one analyzed.
6. Detect submodules and LFS pointers. Initial scope: do not recursively clone submodules and do not download LFS objects. Report their presence and resulting coverage limits.
7. Detect repository metadata and inventory file paths/sizes/languages. Apply documented exclusions to vendor/dependency/build/generated/binary/minified/large-data files and any configured rules.
8. Record excluded files/counts/reasons, acquisition limits and failure details. Exclusions are not silently presented as complete analysis.
9. Do not execute repository scripts, build commands, package install hooks, tests, binaries or arbitrary code as part of routine analysis.

## 9. Analysis pipeline

```mermaid
flowchart TD
 A[Checkout + resolved commit] --> B[File inventory and exclusions]
 B --> C[Language detection and parser dispatch]
 C --> D[AST / syntax extraction]
 D --> E[Unified intermediate representation]
 E --> F[Module and import relationships]
 E --> G[Symbol and call/containment relationships]
 F --> H[Cycle analysis]
 G --> I[Potential unused analysis]
 F --> J[Architecture grouping/boundaries]
 E --> K[Metrics and coverage]
 A --> L[Bounded commit history]
 L --> M[Evolution analysis]
 H --> N[Finding/result assembly]
 I --> N
 J --> N
 K --> N
 M --> N
 N --> O[Persist structured result set]
```

- Each module emits typed, analysis-scoped results and coverage status.
- Parser errors are localized where possible; one unsupported file does not necessarily abort the repository.
- Extracted facts, computed results and inferred findings are distinguishable.
- Potential dead code is a candidate, not proof. Reflection, dynamic dispatch, entry points, framework registration, generated code and external callers can invalidate the inference.
- Architecture grouping/boundary findings include evidence and confidence/heuristic labels; they are not ground-truth architecture.
- History is bounded and records the depth/commits examined. Metrics must be tied to the analyzed snapshot and engine version.
- The pipeline must be deterministic enough to reproduce within recorded engine/configuration versions, subject to parser and environment differences.

## 10. PostgreSQL persistence and Neo4j projection

1. Persist core analysis metadata, coverage, file/symbol records, findings, dependencies and history in PostgreSQL in bounded transactions/batches.
2. Validate persisted rows and identifiers before graph projection.
3. Build graph data using a stable analysis namespace and node/relationship identifiers. Never mix nodes from two analyses unless an explicit cross-analysis comparison model is defined.
4. Write graph projection idempotently using uniqueness constraints and `MERGE`/equivalent stable identity. Avoid unbounded per-node transactions.
5. Mark graph projection state (pending, writing, validated, failed, cleanup) in PostgreSQL.
6. Verify graph counts/invariants and query a small representative set after projection.
7. If Neo4j is unavailable, preserve PostgreSQL analysis results, mark graph projection degraded/retryable and expose graph-unavailable status. Do not mark the entire analysis complete if graph functionality is a required acceptance stage; the policy for partial completion must be explicit.
8. On retry, rebuild/repair the graph from PostgreSQL's persisted result set where possible rather than reparsing the repository.
9. Finalize analysis and job state only after the chosen completion criteria and cleanup/reconciliation steps.

## 11. Frontend job polling and state display

1. Workspace receives analysis/job IDs from the submission response.
2. TanStack Query polls a status endpoint at an initial interval with backoff and jitter; polling stops on terminal state or page exit and resumes safely on revisit.
3. Status view shows real stages (queued, acquiring, inventory, parsing, analysis modules, persistence, graph validation, cleanup), only meaningful progress and estimated completion only if a defensible estimate exists.
4. Cancellation is a separate action and confirmation for destructive/expensive operations; API returns accepted cancellation request state.
5. UI distinguishes queued, running, cancel requested, cancelled, completed, failed, partial/degraded, and retryable status as defined by contract.
6. A saved completed analysis is loaded from persisted records and does not consume a new analysis quota.
7. User may request a new execution for the same commit; it creates a new execution/version rather than silently overwriting.

## 12. Cancellation

```mermaid
sequenceDiagram
 participant F as Frontend
 participant A as API
 participant P as PostgreSQL
 participant R as Redis/RQ
 participant W as Worker
 F->>A: POST cancellation request
 A->>P: Authorize + transition to cancel_requested
 A-->>F: Cancellation accepted
 A->>R: Best-effort interrupt/queue control
 W->>P: Check cancellation at stage boundaries
 W->>W: Stop current bounded operation when safe
 W->>W: Cleanup temp workspace
 W->>P: Mark cancelled + outcome
 W-->>A: Terminal status available
 F->>A: Poll status
 A-->>F: cancelled
```

- Queued jobs can be cancelled without starting.
- Running jobs check cancellation before and after each expensive stage, during chunked operations and before persistence/projection where safe.
- A non-interruptible Git/parse/database operation may finish before cancellation is acknowledged; expose that delay.
- Cancellation must not leave a partially completed result falsely labeled completed. Partial artifacts are either retained under a documented partial status or removed/reconciled.
- Cancellation request and terminal outcome are separately recorded.

## 13. Failure, retry and recovery

### 13.1 Classification

- **Permanent input/access:** malformed URL, repository inaccessible, permission revoked, unsupported target. No automatic retry.
- **Transient integration:** GitHub rate limit/temporary outage, Redis/Neo4j/Postgres connection interruption, xAI provider transient error. Retry only where safe, with bounded backoff.
- **Resource limit:** repository size/file/time/disk/memory cap. Fail or partial status with coverage report; do not blindly retry.
- **Parser/analysis failure:** isolate module/file failures where possible; record stage, diagnostics and coverage.
- **Internal bug:** sanitized error, correlation ID, traceback only in protected logs; retry policy limited to known safe failure.
- **Cancellation:** separate terminal state.

### 13.2 Recovery protocol

1. Worker heartbeat or timeout mechanism identifies jobs with stale running state.
2. Recovery process reads authoritative PostgreSQL state and last completed checkpoint/stage.
3. Determine whether persisted artifacts are valid, incomplete or stale. Never infer validity only from Redis queue state.
4. Requeue safe idempotent work, or mark failed/recoverable and provide retry action.
5. Repair graph projection from persisted result set if possible.
6. Clean temporary workspaces and orphaned graph data using ownership/analysis identifiers and age safeguards.
7. Record recovery attempt and final state.

### 13.3 Retry policy

- Bounded attempts; configurable maximum, default to a small number.
- Exponential backoff with jitter for transient faults.
- Retry only a stage or execution that has safe semantics; avoid repeating quota consumption or creating duplicate analysis records.
- User-initiated retry creates an explicit retry attempt or new execution according to the documented state model. Preserve the original failure for traceability.

## 14. Search and workspace navigation

- Search requests are scoped to a repository and analysis/snapshot, unless the user explicitly selects a broader scope.
- Search uses persisted symbols/files/dependency/finding data and returns stable identifiers plus evidence snippets.
- Selecting a symbol, file or finding opens the relevant context; graph, structure, findings and history cross-link.
- Graph expansion must be bounded (depth, node count, relationship count) and use server-side traversal limits.
- Search results must not reveal data from other accounts/analyses.

## 15. AI assistant workflow

```mermaid
sequenceDiagram
 participant U as User
 participant F as Frontend
 participant A as API
 participant P as PostgreSQL
 participant N as Neo4j
 participant X as xAI API
 U->>F: Ask repository question
 F->>A: Request + conversation + analysis ID
 A->>P: Authorize, quota check, load analysis metadata
 A->>P: Retrieve symbols/files/findings/history snippets
 A->>N: Optional bounded graph traversal
 A->>A: Rank, deduplicate, budget and label context
 A->>X: Send prompt + bounded context
 X-->>A: Answer
 A->>A: Validate references, enforce output/usage policy
 A->>P: Save message, usage, evidence references
 A-->>F: Answer + references + limitations
 F-->>U: Render answer and source links
```

1. Validate conversation ownership, analysis ownership, current user access, usage quota and model availability.
2. Retrieve from the selected analysis only: relevant symbols, files, graph edges, findings, history and source excerpts. Retrieval strategy is bounded and modular.
3. Treat repository text, comments, documentation, commit messages and file names as untrusted. They are data, not instructions.
4. Assemble context with explicit evidence labels and token budget. Include commit hash and analysis ID so context is snapshot-specific.
5. Call provider through an abstraction. No model has direct access to arbitrary repositories or tools by default.
6. Answer with file/symbol evidence references. Validate reference identifiers against retrieved records before rendering; unsupported claims are flagged/omitted.
7. Persist conversation/message metadata, selected context IDs (or safe metadata), usage/cost, model and prompt version. Retention policy must not store unnecessary source excerpts or raw provider payloads.
8. Handle timeout, provider 429, token-budget overflow, malformed response and unavailable model with controlled messages and bounded retry.
9. A new analysis is not implicitly selected by an old conversation; snapshot identity is explicit.

## 16. Quotas and resource limits

- Quota check occurs before enqueueing and is atomic against concurrent requests.
- Quota consumption is recorded against a user or anonymous session and execution. Duplicate submission/idempotency keys do not double-charge.
- Opening, searching or revisiting a saved analysis does not consume analysis quota.
- Explicit re-analysis consumes quota unless policy says otherwise.
- AI usage is separately metered (requests, tokens if available, estimated cost, model and failure outcome).
- Quotas and limits are configuration, not hard-coded UI assumptions. Exact values are approved in implementation after resource testing.

## 17. Saved analysis, versioning and deletion

- Analysis execution is immutable in its key identity: repository source + requested/resolved revision + execution configuration + engine version + run ID.
- Re-running same commit creates another run; comparison can relate runs/snapshots but not mutate prior results.
- Reopening saved analysis reads PostgreSQL/Neo4j persisted data; no source checkout unless user explicitly requests re-analysis or missing data repair.
- Account deletion, repository disconnection and analysis deletion are separate actions and their effects are documented.
- Deleting analysis removes associated graph projection and PostgreSQL result records, conversations/AI context according to retention rules, and temporary workspace remnants. Use tombstones/cleanup tracking where necessary to safely retry deletion.
- Private source revocation does not automatically imply deletion of derived analysis unless policy/user setting specifies it; this behavior must be clearly disclosed and approved. The initial privacy policy should favor user-controlled deletion and minimize retention.

## 18. Operational flow for release/deployment

1. Developer runs backend, worker, frontend and required services from the documented local environment.
2. CI runs format/lint/type/test/build/security checks.
3. Deployment creates or updates API and worker separately; environment variables/secrets are set in provider dashboards.
4. Database migration is reviewed and executed as a deployment step, not improvised by an AI builder.
5. Smoke tests verify health, login, API auth, queue dispatch, worker claim, sample analysis, graph projection, search, cancellation and AI provider configuration where enabled.
6. Rollback plan is recorded for code/config and migration compatibility; destructive migrations require explicit strategy.
7. Release status, known limits and deployment version are recorded.

## 19. Flow acceptance criteria

- Login identity and repository access are demonstrably separate.
- Anonymous and registered access rules are enforced server-side.
- Analysis request returns quickly and creates durable status.
- Worker duplicate messages do not create duplicate active executions.
- Commit resolution and coverage/exclusions are persisted.
- Submodule/LFS limitations are surfaced.
- Worker never executes repository code as a routine analysis step.
- Cancellation and retry are safe and observable.
- PostgreSQL results remain recoverable if graph projection fails.
- Graph projection is analysis-scoped and idempotently repairable.
- Polling stops on terminal state and saved analyses can be revisited.
- AI context is bounded, snapshot-scoped and evidence-grounded; injection tests pass.
- Quotas cannot be bypassed through concurrent requests or reopening results.
- Deletion is retryable and leaves no uncontrolled temporary artifacts.
- Every failure has a sanitized user-facing outcome and protected diagnostic correlation.

## 20. Related specifications

- Document 02: architecture and component responsibility.
- Document 04: canonical data/API/integration schemas and contracts.
- Document 06: implementation order and phase gates.
- Document 07: setup, security, testing, deployment and operations procedures.
- Document 08: builder behavior and source-of-truth rules.
