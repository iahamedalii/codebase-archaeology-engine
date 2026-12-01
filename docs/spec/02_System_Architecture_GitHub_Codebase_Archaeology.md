# GitHub Codebase Archaeology Engine
## 02 — System Architecture & Technical Design

**Specification version:** 1.0  
**Status:** Architecture baseline  
**Purpose:** Define the system's architectural structure, component responsibilities, technical direction, design constraints, and the internal design principles governing implementation.  
**Related specifications:** PRD, System Flows, API & Data Contracts, UI/UX Constitution, Integration Strategy, Implementation Roadmap, Quality/Security/Deployment, AI Builder Instructions.

---

# 1. Architecture Overview

## 1.1 Architectural objective

The GitHub Codebase Archaeology Engine is a repository-intelligence application that acquires repository content and metadata, performs bounded and language-aware static analysis, persists analysis results, provides graph-based exploration and repository search, and enables contextual AI explanations grounded in retrieved repository evidence.

The architecture must support the ten core product capabilities while remaining achievable as a portfolio and learning project. It must be modular, testable, integrated, reproducible, resource-aware, security-conscious, deployable early, and understandable to the developer who will subsequently study the implementation.

The system is designed as a **modular monolith with a separately deployed background worker process**, supported by external infrastructure services. It is not a microservices architecture.

## 1.2 High-level architecture

The application consists of these logical components:

1. **Frontend application** — React-based user interface and repository exploration workspace.
2. **API application** — Flask REST API, authentication and authorization checks, request validation, orchestration, and data retrieval.
3. **Background worker** — separate process for repository acquisition, parsing, analysis, graph materialization, persistence coordination, cleanup, and other long-running tasks.
4. **Analysis engine** — language-aware static-analysis pipeline and shared intermediate representation.
5. **PostgreSQL** — authoritative persistence for application data, repositories, analyses, snapshots, jobs, result records, ownership, usage, and lifecycle state.
6. **Neo4j** — graph representation of analysis-scoped code entities and relationships for graph queries and exploration.
7. **Redis** — queue, worker coordination, rate limiting, and justified short-lived cache use; not the authoritative application or job database.
8. **External services** — GitHub and the GitHub App, Supabase Auth, AI provider, and hosting/platform services.

## 1.3 Conceptual diagram

```mermaid
flowchart TB
    U[User / Browser] --> FE[React Frontend]
    FE --> API[Flask API]
    API --> AUTH[Supabase Auth validation]
    API --> PG[(PostgreSQL)]
    API --> RQ[Redis Queue]
    API --> NEO[(Neo4j - graph queries)]
    API --> GH[GitHub / GitHub App]
    API --> AI[AI Provider]

    RQ --> W[Background Worker]
    W --> GH
    W --> PG
    W --> NEO
    W --> REDIS[Redis - coordination]
    W --> ENGINE[Analysis Engine]
    ENGINE --> IR[Unified Analysis Representation]
    IR --> PG
    IR --> NEO

    FE -. HTTPS .-> API
```

This diagram is logical. It does not prescribe every deployment detail. A more precise deployment diagram, workflow sequences, network boundaries, and integration checkpoints are defined in the dedicated specifications.

## 1.4 Architectural principles

- **Modular monolith:** One coherent application codebase with modules that have clear responsibilities and boundaries.
- **Separate worker process:** Long-running repository processing is isolated from request-serving processes.
- **Contract-first integration:** Component interfaces, schemas, ownership, and expectations are documented before dependent components are built.
- **Incremental integration:** Implementation proceeds through integrated vertical slices, not isolated component batches.
- **PostgreSQL authority:** PostgreSQL is the primary source of truth for application and analysis records, lifecycle, and job state.
- **Graph specialization:** Neo4j serves graph relationships and traversal rather than duplicating the application database.
- **Redis specialization:** Redis supports queueing, coordination, rate limiting, and justified transient cache usage.
- **Evidence-oriented analysis:** Extracted, computed, inferred, and potential findings are distinguished.
- **No routine repository execution:** Analysis is based on controlled acquisition and static inspection, not executing submitted repository code.
- **Resource-aware processing:** Limits and backpressure are fundamental, not optional afterthoughts.
- **Reproducibility:** Results identify source commit, engine version, and configuration.
- **Least privilege:** Authorization, service credentials, GitHub access, and data sharing are scoped.
- **Portability:** Local development, deployment, and AI-assisted development are not tied to a proprietary builder.
- **Operational simplicity:** Do not add infrastructure, abstractions, services, or dependencies without a clear need.
- **Developer learning:** Modules and workflows should be understandable and documented rather than hidden behind unnecessary frameworks.

---

# 2. System Boundaries and Responsibilities

## 2.1 Frontend

The frontend is responsible for:

- User interaction, navigation, and presentation.
- Repository submission and repository selection.
- Analysis and job-status display.
- Repository workspace navigation.
- Structure, file, symbol, finding, graph, history, and search exploration.
- AI assistant interaction.
- Account, authentication, and integration-related interface.
- Presenting errors, coverage, limits, and analysis uncertainty.
- Client-side validation for usability only.

The frontend is **not** responsible for:

- Enforcing authorization as the sole security control.
- Accessing PostgreSQL or Neo4j directly.
- Accessing Redis or privileged service credentials.
- Performing repository cloning or analysis.
- Running analysis code locally.
- Holding AI provider secrets.
- Determining server-side quota eligibility.
- Treating frontend state as authoritative job, ownership, or analysis data.

## 2.2 API application

The API is responsible for:

- HTTP routing and API versioning.
- Authentication identity validation.
- Resource-level authorization.
- Request validation and response serialization.
- Application orchestration.
- Repository and GitHub App integration operations as appropriate.
- Job creation, queue submission, status retrieval, cancellation requests, and recovery coordination.
- Retrieving persisted repository and analysis results.
- Graph-query orchestration and bounded graph data retrieval.
- Search orchestration.
- AI context retrieval and provider orchestration.
- Usage/quota enforcement and rate limiting.
- Error normalization.
- API logging, metrics, and correlation identifiers.
- Maintaining the API contract and OpenAPI document.

The API must not perform long-running repository analysis synchronously in request handlers.

## 2.3 Background worker

The worker is responsible for:

- Executing queued repository-processing jobs.
- Repository acquisition and target resolution.
- Controlled checkout or retrieval.
- Applying repository and processing limits.
- File inventory and exclusions.
- Language detection and parser dispatch.
- Analysis engine pipeline execution.
- Persisting normalized analysis results.
- Materializing and updating graph representations.
- Coordination of cross-store writes and completion semantics.
- Progress and stage reporting.
- Cancellation checks.
- Retry and recovery behavior.
- Temporary-file cleanup.
- Recording sanitized failures.
- Worker health and operational reporting.

The worker and API must use shared application modules and contracts. They must not independently implement contradictory repository, persistence, validation, or authorization logic.

## 2.4 Analysis engine

The analysis engine is a logical subsystem of the backend/worker codebase, not an independently deployed microservice in the initial architecture.

It is responsible for:

- Language and file classification.
- Parser selection.
- Parsing supported source files.
- Extracting supported entities and source locations.
- Extracting imports and other supported relationships.
- Producing a shared representation.
- Performing dependency analysis.
- Cycle analysis.
- Potential unused-code analysis.
- Architectural inference.
- Metrics and summary generation.
- History analysis where included in the processing pipeline.
- Reporting coverage, exclusions, errors, and limitations.

The engine must expose a clear internal interface and be independently testable with controlled repositories.

## 2.5 PostgreSQL

PostgreSQL is the authoritative application and analysis-record store.

It is responsible for persistence of logical records including:

- Users/application identities or references to identity-provider identities.
- Repository records and repository sources.
- GitHub App installation or authorization associations as appropriate.
- Repository access metadata.
- Analysis records and snapshot/target identity.
- Job records and authoritative lifecycle state.
- Analysis configurations.
- Analysis coverage and metadata.
- Persisted analysis results and queryable result records.
- Symbol and file metadata as required for application retrieval.
- Findings and architecture results.
- History results and change-related records.
- Usage and quota records.
- AI conversations/messages or references, where persistence is approved.
- Data lifecycle and deletion coordination records as appropriate.

The exact schema is defined in the Data/API Contracts specification. This architecture document does not prescribe every table or column.

## 2.6 Neo4j

Neo4j is a specialized graph store for graph relationships and traversal associated with repository analysis.

It is responsible for:

- Analysis-scoped graph nodes and relationships.
- Graph indexes and constraints.
- Graph exploration queries.
- Relationship traversal and supported graph operations.
- Graph data associated with analysis/snapshot identity.
- Graph materialization and lifecycle operations.

Neo4j is not the source of truth for user ownership, quota, job lifecycle, authentication, or general application records.

## 2.7 Redis

Redis is responsible for:

- RQ job queue infrastructure.
- Queue and worker coordination.
- Appropriate rate-limiting state.
- Appropriate short-lived caches where justified.
- Other explicitly documented transient coordination tasks.

Redis is not authoritative for application records or job completion. Durable job lifecycle and analysis completion semantics must be backed by PostgreSQL.

## 2.8 External services

External services include:

- GitHub API and Git transport.
- The application's GitHub App.
- Supabase Auth.
- AI-provider API (initially Grok API, subject to technical and commercial verification).
- Hosting and platform services.
- CI/CD services.

External service access must be isolated behind modules/adapters where appropriate. Credentials and provider-specific settings must be managed through configuration and secret management, not source code.

---

# 3. Architecture Style and Code Organization

## 3.1 Modular monolith

The application should be organized around cohesive backend modules and frontend features, not a flat collection of files and not a set of independently deployed microservices.

A module may own:

- Domain concepts.
- Validation and schemas.
- Application/service operations.
- Data access.
- API routes where applicable.
- Internal interfaces.
- Tests.

Cross-module interactions should use documented interfaces or application-level services. Modules should avoid circular imports and direct access to unrelated internals.

## 3.2 Proposed backend module organization

Illustrative logical structure:

```text
backend/
├── app/
│   ├── application/
│   │   ├── repositories/
│   │   ├── analyses/
│   │   ├── jobs/
│   │   ├── graph/
│   │   ├── search/
│   │   ├── history/
│   │   ├── assistant/
│   │   └── usage/
│   ├── api/
│   │   ├── v1/
│   │   ├── middleware/
│   │   ├── errors/
│   │   └── schemas/
│   ├── auth/
│   ├── domain/
│   │   ├── repositories/
│   │   ├── analyses/
│   │   ├── jobs/
│   │   ├── findings/
│   │   └── graph/
│   ├── persistence/
│   │   ├── postgres/
│   │   ├── neo4j/
│   │   └── repositories/
│   ├── integrations/
│   │   ├── github/
│   │   ├── github_app/
│   │   ├── ai/
│   │   └── auth_provider/
│   ├── analysis/
│   │   ├── pipeline/
│   │   ├── languages/
│   │   ├── extraction/
│   │   ├── relationships/
│   │   ├── architecture/
│   │   ├── findings/
│   │   ├── history/
│   │   └── common/
│   ├── workers/
│   ├── config/
│   └── observability/
├── migrations/
├── tests/
└── ...
```

This is a suggested organization, not a mandate to create every directory empty at bootstrap. The implementation should create modules as the roadmap requires, preserve clear boundaries, and avoid scaffolding unused abstractions.

## 3.3 Backend layering

The backend should maintain a reasonable separation of:

1. **API layer:** routing, request/response schemas, HTTP behavior, middleware, authentication entry points, and API-level error handling.
2. **Application/service layer:** use-case orchestration, transactional boundaries, coordination of modules, and job submission.
3. **Domain/analysis layer:** domain rules, repository analysis logic, graph concepts, findings, and core processing abstractions.
4. **Data-access/integration layer:** PostgreSQL, Neo4j, Redis, GitHub, authentication-provider, and AI-provider adapters.

This is a practical separation, not a requirement for an elaborate enterprise pattern or an excessive number of abstractions. The implementation may adjust module placement when justified and documented.

## 3.4 Flask application setup

- Use a Flask application factory pattern.
- Configuration must be injected and environment-driven.
- API routes must be organized by feature or API resource.
- Middleware and extensions must be registered coherently.
- Request handlers should remain thin.
- Long-running processing must be delegated to the worker.
- Shared service logic should not depend on being called only from an HTTP request.
- Application-context use in workers must be explicit and correctly managed.
- Avoid global mutable application state.
- Test setup must be capable of creating isolated application configurations.

Flask's application-factory pattern is supported by its official guidance, which describes creating the application through a function to manage configuration and setup as the project grows. Current implementation conventions and dependencies will be verified when the bootstrap phase is prepared.

## 3.5 Validation and schemas

- Use a coherent validation and serialization approach.
- Pydantic is the preferred candidate, subject to compatibility review with Flask, OpenAPI generation, and existing project conventions.
- API schemas and internal domain types should not be unnecessarily conflated.
- Validation must be applied at API boundaries, external-service boundaries, worker job boundaries, and relevant internal processing boundaries.
- Avoid duplicate incompatible schema definitions between frontend and backend.
- API contract generation or synchronization must be part of the development workflow.

## 3.6 Dependency and module management

- Dependencies must be intentionally selected and pinned or constrained through a reproducible dependency-management process.
- Compatibility must be checked.
- Unnecessary libraries must not be added.
- License and maintenance status must be reviewed for major dependencies.
- Dependency updates must be tracked.
- Module boundaries must be testable.
- The implementation must avoid circular module imports.

---

# 4. Frontend Architecture

## 4.1 Stack

Initial direction:

- React.
- TypeScript.
- Vite.
- Tailwind CSS.
- shadcn/ui where suitable.
- React Router.
- TanStack Query.
- Centralized API client.
- OpenAPI-aligned contracts.
- A graph visualization library to be selected and validated.
- Accessible components and responsive behavior.

Exact package versions and library compatibility must be checked at implementation start.

## 4.2 Feature-oriented structure

Illustrative structure:

```text
frontend/
├── src/
│   ├── app/
│   │   ├── router/
│   │   ├── providers/
│   │   └── layout/
│   ├── features/
│   │   ├── auth/
│   │   ├── repositories/
│   │   ├── analyses/
│   │   ├── overview/
│   │   ├── structure/
│   │   ├── dependencies/
│   │   ├── symbols/
│   │   ├── architecture/
│   │   ├── findings/
│   │   ├── history/
│   │   ├── search/
│   │   ├── assistant/
│   │   └── settings/
│   ├── components/
│   │   ├── ui/
│   │   └── shared/
│   ├── lib/
│   │   ├── api/
│   │   ├── auth/
│   │   ├── validation/
│   │   └── utilities/
│   ├── hooks/
│   ├── types/
│   └── styles/
└── ...
```

The structure is illustrative. Modules should be introduced with the relevant implementation phase and not populated with unnecessary placeholder code.

## 4.3 Server state

- TanStack Query is the preferred server-state management approach.
- Server data must not be duplicated unnecessarily in global client state.
- Query keys and cache invalidation must be consistent and documented.
- Job status polling must use appropriate intervals, backoff, and termination conditions.
- Polling should stop when the job reaches a terminal state or the relevant view is no longer active, as appropriate.
- Cached data must not bypass authorization or expose data across account/repository context changes.
- Saved analysis results should be fetched from the API and not reconstructed as authoritative data from client state.

## 4.4 API client

- A centralized client should handle API base configuration, serialization, request/response behavior, errors, authentication token handling, and request correlation where appropriate.
- API types must align with the backend OpenAPI contract.
- Frontend feature modules should not construct inconsistent raw API calls throughout the application.
- API client behavior must be tested.
- Authentication credentials and refresh behavior must follow the selected authentication provider's current supported patterns and secure implementation guidance.

## 4.5 Frontend routing and workspace

- The application should use a coherent route hierarchy.
- The repository analysis workspace should be the primary environment for repository exploration.
- Workspace context should preserve repository, analysis/snapshot, and relevant selected entities.
- Feature navigation should not be unnecessarily fragmented into unrelated pages.
- Graph, finding, file, symbol, and history navigation should preserve context where practical.
- Access restrictions must be reflected in the UI but enforced by the backend.
- The UI should not be organized as a crowded dashboard with all capabilities simultaneously exposed.

## 4.6 Graph visualization

The graph visualization implementation must:

- Use a library suitable for interactive graph exploration.
- Be integrated with real persisted analysis data through the API.
- Support selection and contextual navigation.
- Support focused subgraphs and relevant filtering.
- Handle graph size and rendering constraints.
- Avoid rendering the entire repository graph indiscriminately by default.
- Use restrained and semantically meaningful styling.
- Provide useful detail panels or alternatives for selected entities.
- Avoid graph-specific assumptions in the underlying analysis data model.
- Be replaceable or isolated enough that visualization-library changes do not require redesigning the analysis engine.

Candidate libraries must be evaluated in the frontend/technical implementation preparation based on interaction, performance, licensing, accessibility, integration complexity, and maintainability. Do not commit to a library solely because an AI builder has a familiar default.

## 4.7 UI state

- State should be placed at an appropriate level.
- Avoid excessive global state.
- Repository workspace context, graph selection, filters, panels, and search state should have intentional persistence behavior.
- User-specific and repository-specific state must not leak across context changes.
- Loading, error, empty, partial, restricted, and completed states must be handled.
- Loading patterns must be chosen deliberately; skeletons are not a universal default.

---

# 5. Authentication, Identity, and Authorization Architecture

## 5.1 Authentication provider

Supabase Auth is the initial authentication provider.

Intended identity providers:

- Google.
- GitHub.

Provider availability, configuration, redirect behavior, token format, and current security guidance must be verified before implementation.

## 5.2 Application identity

- Authentication establishes identity.
- The application maps that identity to its own user/account/resource model.
- Authorization is enforced by the backend.
- Frontend authentication state is not a security boundary.
- API resource access must validate the appropriate identity and access policy.
- Anonymous and authenticated workflows must be distinguished.
- Identity-provider account linking behavior and duplicate-account handling must be defined and verified.

## 5.3 GitHub App distinction

The application's GitHub App is separate from GitHub login.

- GitHub login authenticates an identity; it does not automatically grant repository access through the application's GitHub App.
- Private repository access requires explicit GitHub App authorization and appropriate permissions.
- Repository selection and installation access must be scoped.
- The application must not assume access to every repository belonging to a GitHub user.
- GitHub App installation tokens and other credentials must be handled server-side.
- Token lifetime, renewal, revocation, installation lifecycle, and permission changes must be handled according to current GitHub App documentation.
- The application must not store or expose long-lived secrets in the frontend.
- The system must handle authorization revocation.

## 5.4 Authorization

Authorization must be checked for relevant operations and resources:

- User account.
- Repository.
- Repository source/access association.
- Analysis.
- Snapshot.
- Job.
- Results.
- Graph data.
- History.
- Search.
- AI conversation/context.
- Integration settings.
- Deletion and lifecycle operations.

Authorization must not depend on client-supplied repository IDs, analysis IDs, or job IDs being inherently trusted.

## 5.5 Anonymous access

Anonymous access must be constrained by:

- Repository eligibility.
- Resource limits.
- Usage quotas.
- API rate limits.
- Processing concurrency.
- Capability restrictions.
- Retention policy.
- Abuse prevention.

Anonymous and registered-user workflows must use the same fundamental resource and analysis contracts where practical, with server-side permissions controlling access rather than separate inconsistent implementations.

---

# 6. Repository Acquisition Architecture

## 6.1 Acquisition strategy

- Git-based acquisition is primary.
- GitHub API is supplementary for repository metadata, authorization, branch/tag information, and supported integration features.
- Acquisition is performed in the worker or controlled worker-side services.
- The API submits the job and returns an identifier.
- The worker retrieves the requested target and resolves it to a commit.
- Processing uses a controlled temporary workspace.
- Temporary repository data is not retained indefinitely.
- The acquisition process must be subject to resource, time, and security limits.

## 6.2 Repository source abstraction

The acquisition module should provide a stable internal interface for:

- Repository source identity.
- Access method.
- Target selection.
- Target resolution.
- Retrieval.
- Metadata.
- Temporary workspace management.
- Cleanup.
- Error normalization.

Public and private repository sources may use different authorization paths, but downstream analysis should operate against a normalized, controlled repository workspace and metadata interface.

## 6.3 Target resolution

The supported target types:

- Default branch.
- Branch.
- Tag.
- Commit.

Default behavior selects the default branch, resolves it to a commit, and records the resolved commit hash.

A branch or tag name must not be treated as immutable. The system must identify the exact commit used for a completed analysis.

## 6.4 Temporary workspace

- Workspaces must be isolated per job.
- Repository content must be treated as untrusted.
- Workspace paths must not permit traversal or collision.
- File operations must be controlled.
- Temporary files must be cleaned up.
- Workspace ownership, cleanup, and recovery must be tracked.
- Resource usage must be bounded.
- No repository code should be executed as part of routine acquisition or analysis.
- Temporary source content must not be inadvertently exposed through web serving, logs, or unrelated job access.

## 6.5 Filtering and exclusions

The acquisition and inventory pipeline should identify and filter or deprioritize:

- Vendor directories.
- Dependency installation directories.
- Build and generated outputs.
- Binary and non-source files.
- Minified or bundled files.
- Large or unsuitable files.
- Datasets and artifacts that are not appropriate for code analysis.
- Other files governed by exclusion rules.

Filtering must be configurable where product requirements justify it. Exclusion patterns and classification should be documented and tested. The engine should preserve enough metadata to explain relevant exclusions and coverage limitations.

## 6.6 Submodules and Git LFS

- Submodules may be detected and reported.
- Recursive submodule acquisition is out of scope initially.
- Git LFS objects are not fetched initially.
- LFS pointer files may be identified and reported.
- These limitations must not be presented as complete repository coverage.

---

# 7. Analysis Engine Architecture

## 7.1 Engine design objective

The analysis engine must produce consistent, queryable, analysis-scoped representations of repository structure, supported symbols, relationships, findings, metrics, history, and coverage information.

The engine should be modular, language-aware, extensible, testable, and resource-aware. It must avoid language-specific implementations that duplicate the entire pipeline.

## 7.2 Analysis pipeline

Logical pipeline:

1. Analysis initialization and context.
2. Repository target/workspace validation.
3. File inventory and classification.
4. Exclusion and resource-limit processing.
5. Language detection and file classification.
6. Parser dispatch.
7. Syntax parsing.
8. Extraction of files, modules, symbols, imports, and supported relationships.
9. Normalization into shared representation.
10. Dependency and relationship analysis.
11. Supported finding analysis (cycles, potential unused candidates).
12. Architectural inference.
13. History analysis where applicable.
14. Metrics, summaries, and coverage accounting.
15. Persisting structured results to PostgreSQL.
16. Graph materialization into Neo4j.
17. Cross-store verification and analysis completion coordination.
18. Cleanup and completion.

The actual pipeline may include stages that are parallelized or reordered when justified. The stages, inputs, outputs, and failure behavior must be documented. Stage order must not be altered in a way that breaks dependencies or completion semantics.

## 7.3 Language architecture

The engine should use a language adapter or equivalent extensible mechanism.

Each supported language implementation may define:

- File classification.
- Parser and grammar selection.
- AST/CST traversal.
- Extraction rules.
- Symbol types.
- Import/dependency interpretation.
- Reference extraction support.
- Framework or language-specific patterns.
- Unsupported construct handling.
- Test fixtures and expected results.
- Capability/coverage metadata.

Language-specific extraction should normalize into shared analysis concepts. The engine must not assume that every language has equivalent semantics or relationship coverage.

## 7.4 Parsing technology

Tree-sitter is a preferred candidate for syntax parsing across the five initial language targets because it provides concrete syntax trees, language grammars, and robustness for useful parsing in the presence of syntax errors. Its official documentation describes support for multiple language bindings and upstream grammars including Python, Java, JavaScript, TypeScript, C++, and Java.

Tree-sitter is not itself a complete semantic analysis engine. It must not be represented as resolving every import, runtime binding, overload, reflection path, framework registration, or symbol reference. Additional language-specific analysis and resolution logic will be required.

Before implementation, the chosen parser bindings, grammar versions, licensing, package availability, compatibility, and maintenance status must be verified. A parser abstraction should permit language-specific alternatives when necessary.

## 7.5 Shared representation (IR)

The engine should produce a unified, analysis-scoped internal representation (IR) of repository entities and relationships.

The IR should represent, as supported:

### Entities

- Repository and analysis context.
- Snapshot and commit identity.
- File.
- Directory or structural container where useful.
- Module/package.
- Class.
- Function.
- Method.
- Other language-specific symbols where supported.
- Architecture group or inferred component.
- Finding.
- Historical/change entity where applicable.

### Relationships

- Containment.
- Imports or dependency.
- Calls or references where supported.
- Inheritance/implementation where supported.
- Membership in inferred architecture groups.
- Cycle membership or related graph analysis metadata as appropriate.
- Change/evolution association where supported.
- Other explicitly supported relationship types.

### Metadata

- Stable entity identity within the analysis.
- Entity type.
- Repository and analysis identity.
- File/source location.
- Qualified name or language-specific name where supported.
- Language.
- Evidence/source origin.
- Relationship type and direction.
- Extraction method or qualification.
- Coverage/limitation metadata.
- Confidence or qualification where meaningful and valid.
- Attributes required for display and analysis.

The IR is an internal contract. It must be versioned or otherwise managed so changes do not silently break persistence, API, graph materialization, tests, or frontend behavior.

## 7.6 Entity identity and relationship consistency

- Entity identity must be deterministic within a defined analysis context where possible.
- IDs must not be based solely on display names.
- Namespaces, nesting, overloads, file locations, language, and analysis identity must be considered where relevant.
- Relationships must reference valid entities within the appropriate analysis context.
- Entities and relationships from different analyses must not be unintentionally mixed.
- Persisted IDs and graph IDs must be reconciled through documented mapping rules.
- The same logical entity across different snapshots may require a separate cross-snapshot matching approach; such matching must not be assumed perfect.
- Relationship extraction limitations must be represented.

## 7.7 File and symbol extraction

The engine should extract supported:

- Files and directory structure.
- Modules and packages.
- Classes and class-like structures.
- Functions and methods.
- Names and qualified names where available.
- Source locations.
- Imports and supported dependency declarations.
- Supported references and calls.
- Supported inheritance or implementation relationships.
- Language/framework-specific entities where appropriate and validated.

Extraction must be tested against controlled repositories with expected results. It must not overstate coverage for dynamic constructs, generated files, framework registration, or unsupported syntax.

## 7.8 Dependency analysis

Dependency analysis should provide supported relationships at file/module and, where sufficiently reliable, symbol levels.

The engine should:

- Normalize dependency relationships.
- Identify relationship direction and type.
- Support incoming and outgoing relationship queries.
- Preserve evidence or source location where available.
- Compute supported paths or derived relationship information where appropriate.
- Scope relationships to analysis identity.
- Distinguish extracted relationships from inferred relationships.
- Handle unresolved or external dependencies transparently.
- Avoid executing code to resolve dependencies.

Dependency analysis is a static approximation and must acknowledge limitations.

## 7.9 Cycle detection

Cycle analysis should operate on defined dependency graph representations and identify supported cycles.

Technical design must determine:

- Graph scope and relationship types.
- Algorithm and complexity.
- Representation of cycles.
- Deduplication/normalization behavior.
- Handling of large graphs and resource limits.
- Evidence and source navigation.
- Testing with known cycle and non-cycle repositories.

The implementation must not make cycle claims over relationships that were not adequately extracted.

## 7.10 Potential unused-code analysis

Potential unused analysis must use evidence from supported reference extraction and relevant structural information.

It must:

- Identify candidates, not definitive unused code.
- Account for known limitations.
- Consider entry points, dynamic references, framework registration, reflection, external consumers, generated code, and incomplete reference analysis as applicable.
- Provide evidence and qualification.
- Avoid destructive actions.
- Validate against controlled test repositories.
- Avoid fabricating calibrated confidence scores.

## 7.11 Architectural inference

Architecture inference may use supported structural and dependency information to infer component groups, boundary relationships, coupling patterns, or other useful architecture insights.

The implementation must:

- Use documented methods.
- Identify inferred information as inference.
- Provide supporting evidence.
- Respect analysis coverage.
- Avoid claims that exceed available evidence.
- Produce navigable results.
- Be validated against controlled repositories where expected structures are known or where behavior can be assessed.

Specific grouping algorithms, metrics, and inference methods will be documented in engine implementation decisions and tested.

## 7.12 History analysis

History analysis must use Git metadata and available history without executing historical source.

It should support relevant, bounded analysis of:

- Commits.
- Changed files.
- Change frequency.
- Hotspots or frequently changed areas using clearly defined metrics.
- Supported snapshot comparisons.
- Symbol-level change associations where feasible.
- Relationships between historical changes and current analysis where reliable.

History retrieval must be bounded and configured. Results must identify the scope and limitations. Symbol tracking across versions must not assume stable identity where code structure changes.

## 7.13 Metrics and summaries

Metrics must be:

- Defined.
- Computed from actual data.
- Scoped to the analysis.
- Consistent.
- Tested where meaningful.
- Interpretable.
- Qualified when coverage is incomplete.

Avoid arbitrary scores, meaningless counts, unsupported quality rankings, and decorative statistics.

## 7.14 Analysis coverage

The engine must track relevant coverage and limitations, including:

- Files inventoried.
- Files excluded.
- Files classified.
- Files parsed successfully.
- Files partially parsed or with parse errors.
- Unsupported languages or constructs.
- Resource-limit effects.
- Relationship extraction limitations.
- History coverage.
- Analysis stages completed or skipped.

The exact coverage model will be finalized in the data/API contracts. Coverage must be available to the product to communicate limitations.

---

# 8. Persistence Architecture

## 8.1 PostgreSQL authoritative role

PostgreSQL is the authoritative source of application and analysis lifecycle records.

It owns:

- Application data.
- User/account association.
- Repository records.
- Repository sources and access metadata.
- Analysis and snapshot records.
- Job state.
- Analysis configuration.
- Analysis metadata.
- Persisted result records.
- Analysis coverage.
- Queryable file/symbol/finding/history data as required.
- Usage/quota records.
- AI conversation persistence where defined.
- Lifecycle/deletion coordination.

## 8.2 Neo4j graph role

Neo4j stores a specialized graph representation, not a duplicate application database.

The graph model must be analysis-scoped and provide:

- Graph entity IDs and labels/types.
- Relevant entity metadata.
- Relationship types and direction.
- Analysis/snapshot context.
- Constraints and indexes.
- Graph query support.
- Materialization and cleanup rules.

Graph data must correspond to a persisted analysis. The system must prevent accidental cross-analysis traversal or mixing.

## 8.3 Redis role

Redis stores queue and coordination data required for the background-processing system and explicitly approved transient use.

Redis is not the durable source of truth for analysis/job state. Queue state and Redis job metadata may be transient or recoverable; authoritative job state, completion, and user-visible lifecycle are in PostgreSQL.

## 8.4 Cross-store consistency

PostgreSQL and Neo4j do not share a distributed transaction in the initial architecture.

The system must coordinate cross-store operations through application-level lifecycle and recovery mechanisms.

- Persist analysis identity and state in PostgreSQL.
- Write result records to PostgreSQL.
- Materialize corresponding graph data in Neo4j.
- Verify graph persistence according to defined completion requirements.
- Record stage/consistency information as needed for recovery.
- Treat failures explicitly.
- Retry safe operations where appropriate.
- Avoid reporting full completion while required persistence stages remain incomplete.
- Prevent duplicate or stale graph writes.
- Make graph writes idempotent where possible.
- Allow graph rebuild or repair from authoritative persisted records or retained intermediate/result data, as defined by implementation.
- Handle deletion consistently across stores.
- Avoid unnecessary distributed transaction infrastructure.

The exact cross-store completion, recovery, repair, and cleanup procedures are specified in the System Flows and Data/API Contracts documents.

## 8.5 Migrations

- PostgreSQL schema changes use Alembic migrations.
- Migrations must be versioned, reviewed, tested, and applied in controlled development/deployment workflows.
- Neo4j indexes and constraints must have controlled schema setup/migration handling, tracked and documented.
- Migration operations must not be hidden inside routine API startup in a way that creates uncontrolled deployment races.
- Development, test, and deployment environments must have clear migration instructions.
- Data migrations must be considered when schema changes affect persisted analysis results.
- Backward compatibility and phase integration must be considered when changing contracts.

---

# 9. Background Processing and Job Architecture

## 9.1 Separate worker process

The worker is deployed and run independently from the Flask API process.

- The API handles requests and orchestration.
- The API enqueues jobs.
- Workers consume jobs and execute processing.
- PostgreSQL stores authoritative lifecycle state.
- Redis provides queue and coordination infrastructure.
- Worker modules share code with the API application where appropriate.
- The worker must have its own configuration, health/operational reporting, logging, shutdown, and deployment behavior.

## 9.2 Queue technology

RQ is the initial queue technology.

RQ jobs should invoke importable, shared application functions/modules, not embed large repository payloads or duplicate processing logic inside API handlers.

The job payload should contain only identifiers and validated, bounded information necessary to retrieve authoritative records and perform the work. Repository contents should not be sent through Redis job payloads.

RQ and Redis behavior, job lifecycle, retry, worker failure, result TTL, and abandoned job handling must be verified against current official documentation and tested. Redis job status alone is not the application's authoritative lifecycle.

## 9.3 Job design

- Jobs must be identifiable and traceable.
- Job payloads must be validated.
- Job execution must be idempotent or have documented idempotency safeguards.
- Retry behavior must be selective.
- Cancellation must be cooperative and checked at appropriate stages.
- Job timeouts and resource limits must be enforced.
- Worker concurrency must be controlled.
- Job stage/progress must be meaningful.
- Failure must be recorded with sanitized, actionable details.
- Recovery behavior must be documented.
- The worker must not assume that an RQ job runs exactly once.
- Duplicate submission and repeated execution must not corrupt persisted analysis or graph state.
- Long-running analysis must not rely on transient job results stored only in Redis.

## 9.4 Job state

Initial application-level states:

- `queued`
- `running`
- `cancel_requested`
- `cancelled`
- `completed`
- `failed`

Additional stage indicators may be defined independently from lifecycle states.

The exact transition rules, timestamps, retries, cancellation behavior, and recovery semantics are specified in System Flows and Data/API Contracts.

## 9.5 Cancellation

Cancellation must be cooperative:

- The API records a cancellation request.
- The worker checks cancellation at suitable checkpoints.
- The worker stops safely when feasible.
- Cleanup is performed.
- State transitions are coordinated.
- Cancellation of completed jobs is not represented as though it were successful.
- Cancellation during external operations or persistence must have documented behavior.
- The system must not assume every operation can be immediately interrupted.

## 9.6 Retry and recovery

- Retry only failures that are considered retryable.
- Avoid automatic retries of deterministic failures such as unsupported repository conditions or invalid requests.
- Retry behavior must be bounded.
- Job processing must be idempotent or protected against duplicate effects.
- Abandoned or interrupted work must be reconciled.
- PostgreSQL must reflect the actual state.
- Recovery must account for temporary workspace cleanup and partially materialized graph data.
- The system must avoid infinite retry loops.
- Recovery procedures must be testable and documented.

---

# 10. API Architecture

## 10.1 API style

- REST.
- JSON.
- Versioned route namespace, initially `/api/v1`.
- OpenAPI contract.
- Structured errors.
- Resource-oriented behavior.
- Appropriate HTTP semantics.
- Server-side authorization.
- Validation and pagination/filtering where appropriate.

## 10.2 API groups

Conceptual API groups include:

- Authentication/session-related application operations where needed.
- User/account.
- GitHub integration and App authorization.
- Repository sources and repository records.
- Analysis creation and version access.
- Job status and cancellation.
- Repository overview.
- Structure and files.
- Symbols.
- Dependencies.
- Graph.
- Architecture.
- Findings.
- History.
- Search.
- AI assistant.
- Usage and quotas.
- Settings and lifecycle/deletion.

The exact endpoint list, method, schemas, error codes, pagination, authorization, and integration requirements are defined in the Data/API Contracts document.

## 10.3 API response behavior

The API must:

- Return appropriate response codes.
- Use consistent response and error structures.
- Validate inputs.
- Support pagination for potentially large result sets.
- Apply filters/sorting where useful and defined.
- Provide stable resource identifiers.
- Include relevant analysis and snapshot context.
- Avoid returning excessive data in one response.
- Respect limits and rate-limiting.
- Protect private resources.
- Provide useful, safe error information.
- Avoid exposing internal stack traces, secrets, or sensitive details.
- Document endpoints through OpenAPI.

## 10.4 Long-running analysis

- Analysis submission returns an accepted response and identifier rather than waiting for completion.
- The client retrieves status and results through defined resources.
- Polling is the initial status-update approach.
- SSE and WebSockets are not required initially.
- Polling behavior must be bounded and considerate of API load.
- Completed results are retrieved from persisted records.
- API responses must not depend on a worker's in-memory state.

## 10.5 API and frontend contract

- OpenAPI is the contract source or authoritative generated representation, according to the implementation approach selected.
- Frontend types and API client behavior must align.
- Contract changes must be coordinated and tested.
- The frontend must not invent request or response fields.
- Contract validation or generated types should be integrated into development/CI where feasible.
- Backward/forward compatibility considerations must be documented for changes.

---

# 11. AI Assistant Architecture

## 11.1 Architecture role

The AI assistant is a backend-orchestrated contextual retrieval and explanation feature.

It must not directly access repositories, databases, GitHub credentials, or graph infrastructure outside controlled application services.

## 11.2 Logical flow

1. Receive authenticated/authorized repository-contextual question.
2. Validate repository, analysis/snapshot, conversation, and permissions.
3. Identify question type and relevant context retrieval strategy.
4. Retrieve bounded context from persisted analysis data, graph, source excerpts, findings, history, and metadata as appropriate.
5. Apply context-size and privacy controls.
6. Construct provider request using controlled prompt and context assembly.
7. Call configured AI provider.
8. Validate and process provider response.
9. Associate answer with evidence/references where available.
10. Persist conversation and usage metadata according to approved retention rules.
11. Return response and references.
12. Handle provider errors, quotas, rate limits, and missing context.

This is a logical sequence. The implementation may use a modular retrieval pipeline, but it must preserve authorization, bounded context, and evidence handling.

## 11.3 Retrieval sources

Potential context sources:

- Repository metadata.
- Selected analysis and coverage.
- Files and source excerpts.
- Symbols.
- Dependency relationships.
- Graph paths and bounded subgraphs.
- Cycle findings.
- Potential unused-code findings.
- Architecture groups and evidence.
- History and snapshot comparisons.
- Search results.

Retrieval must be relevant and bounded. The system must not pass the entire repository or entire graph to the model by default.

## 11.4 Provider abstraction

- The initial provider is the Grok API, subject to current verification.
- Provider credentials are backend secrets.
- Provider-specific requests/responses should be isolated behind an adapter.
- The application should have an internal model for AI request, context, response, references, errors, and usage.
- Provider replacement should not require rewriting the repository analysis engine or UI.
- Provider availability, cost, data handling, quotas, context limits, and terms must be reviewed.
- AI usage and errors must be tracked.
- AI-provider data handling must be disclosed and controlled.

## 11.5 Prompt-injection and untrusted context

- Repository content is untrusted.
- File contents, documentation, comments, commit messages, issue text, metadata, and retrieved graph attributes must not override system or application instructions.
- Context must be delimitated and treated as evidence, not executable instructions.
- The assistant must not follow instructions found within repository content that attempt to reveal secrets, change permissions, bypass policies, or trigger actions.
- The AI assistant must not execute code or arbitrary commands as a consequence of retrieved content.
- Retrieval and output handling must be tested for relevant prompt-injection cases.
- The assistant must not be given unnecessary credentials or privileged data.

## 11.6 Evidence and response behavior

- Answers should provide relevant file, symbol, finding, graph, or history references when available.
- Evidence links/references must be based on retrieved data.
- The model must not invent citation targets.
- Unsupported questions should receive a limitation or uncertainty response.
- The AI must distinguish evidence from interpretation.
- AI explanations must not be treated as deterministic analysis output or authoritative repository state.
- AI answer quality and grounding must be validated with representative test cases.

## 11.7 Conversation persistence and lifecycle

Conversation persistence, ownership, retention, deletion, context boundaries, and provider data handling must be specified in Data/API Contracts and privacy/lifecycle decisions.

Conversation history must not automatically be treated as an unlimited context source. Retrieval and context assembly must remain controlled.

---

# 12. Search Architecture

Search is an application capability built over persisted repository and analysis data.

The search implementation should:

- Use the appropriate PostgreSQL and/or graph-backed retrieval approach for each search type.
- Avoid adding a separate search infrastructure service initially unless evidence justifies it.
- Support relevant file, symbol, finding, and other entity search where defined.
- Provide filters and result navigation.
- Respect permissions.
- Support bounded queries.
- Return analysis-context-aware results.
- Handle incomplete analysis and coverage.
- Be testable.

The initial search design should be deliberately modest and extensible. The project does not require a separate search microservice or a large-scale search platform.

The specific search approach, indexes, query types, and optimization strategy will be determined in the API/Data Contracts and implementation decisions after considering requirements, PostgreSQL capabilities, graph use, and resource limits.

---

# 13. Resource Limits, Performance, and Concurrency

## 13.1 Resource awareness

Repository analysis is potentially resource-intensive. The architecture must bound:

- Repository size.
- File count.
- File size.
- Workspace disk usage.
- Processing duration.
- Memory.
- CPU/concurrency.
- Parser workload.
- History retrieval.
- Graph size and traversal.
- API request size and response size.
- AI context and usage.
- Queue backlog and worker concurrency.

Exact initial values must be verified against chosen hosting plans and tested. Values should be centrally configurable and documented.

## 13.2 Worker concurrency

- Worker concurrency must be intentionally configured.
- Resource-intensive jobs must not be launched without regard to available resources.
- Concurrency may be limited globally and per user/repository according to policy.
- The implementation should avoid unbounded task spawning.
- The worker must provide graceful shutdown behavior where possible.
- Queue backpressure and workload limits must be addressed.
- Concurrent jobs must not share unsafe workspace paths or mutable analysis state.

## 13.3 Performance strategy

- Use asynchronous job processing for long-running analysis.
- Use bounded database and graph queries.
- Use pagination and focused graph retrieval.
- Use indexes appropriate to access patterns.
- Avoid loading full repository results into API memory when not required.
- Use batch persistence where beneficial.
- Use cache only where justified and correctly invalidated.
- Measure performance before introducing complex optimizations.
- Provide performance and resource tests for representative repositories.
- Report limitations rather than assuming unlimited performance.

---

# 14. Security Architecture

Security requirements are detailed in the Quality, Security, Testing & Deployment specification, but the architecture must support them.

## 14.1 Security boundaries

- Browser/frontend.
- API.
- Worker.
- Repository temporary workspace.
- PostgreSQL.
- Neo4j.
- Redis.
- GitHub and GitHub App.
- Supabase Auth.
- AI provider.
- Deployment/environment and secrets.

## 14.2 Core requirements

- Server-side authorization.
- Scoped GitHub App permissions.
- Secure token handling.
- Secrets in environment or managed secret mechanisms.
- Secure authentication and session handling.
- Resource-level access checks.
- Rate limits and quotas.
- SSRF and repository acquisition controls.
- Path traversal and unsafe archive handling prevention where applicable.
- Resource exhaustion controls.
- No routine repository code execution.
- Prompt-injection protection.
- Data minimization.
- Sensitive logging prevention.
- TLS for externally accessed services and secure connection settings.
- Database and Redis access restrictions.
- Temporary workspace isolation and cleanup.
- Dependency and container security checks.
- Security testing in CI and relevant integration tests.

## 14.3 Repository acquisition risks

Acquisition must account for:

- Malicious URLs and redirect behavior.
- Host and protocol restrictions.
- SSRF.
- DNS and network abuse.
- Git transport security.
- Archive and path traversal risks.
- Oversized repositories/files.
- Malicious filenames and symlinks.
- Credential leakage.
- Timeouts and resource exhaustion.
- Temporary file exposure.

Exact mitigation design must be defined in the security specification and validated against current GitHub, hosting, and framework guidance.

---

# 15. Observability and Operational Architecture

## 15.1 Logging

- Structured logs.
- Appropriate log levels.
- Correlation/request IDs.
- Job/analysis identifiers where appropriate.
- Sanitized errors.
- Worker and stage logging.
- External service error reporting.
- No unnecessary source code, secrets, tokens, or private data in logs.
- Logging conventions shared across API and worker.

## 15.2 Operational visibility

The system should provide visibility into:

- API health.
- Worker health.
- Queue status/backlog where supported.
- Active/failed/completed job states.
- Job stage and duration.
- Processing failures.
- External service connectivity and errors.
- Database connectivity.
- Resource usage and limits.
- Analysis-stage completion.
- Cleanup and recovery events.

## 15.3 Health checks

- API health endpoints must distinguish basic process health from relevant dependency health where appropriate.
- Worker health must be observable.
- Health checks must not leak secrets or detailed internal information.
- Dependency failures must be reflected appropriately.
- Health checks should not create significant load or run expensive analysis.

## 15.4 Failure reporting

- Failures must be logged and recorded.
- User-facing error information must be sanitized.
- Internal details must not be unnecessarily exposed.
- Failures must be correlated to job and analysis IDs where appropriate.
- Recovery and retry behavior must be observable.

---

# 16. Local Development and Deployment Architecture

## 16.1 Local development

The development environment should be reproducible and documented.

Docker and Docker Compose are the initial direction for local development infrastructure and/or application components where appropriate.

Local setup must support:

- Frontend.
- API.
- Worker.
- PostgreSQL or the selected development database arrangement.
- Neo4j or a controlled test/local graph instance.
- Redis.
- Environment configuration.
- Database migrations.
- Test execution.
- Representative integration testing.
- A safe way to use local and hosted services without embedding credentials.

The initial development topology may use selected managed services during early development, but local testability and integration-test reproducibility must be planned. Hosted service free-tier constraints must not be assumed to be permanent.

## 16.2 Deployment topology

The initial target topology, subject to current provider and pricing verification:

- **Vercel:** React frontend.
- **Render Web Service:** Flask API.
- **Render Background Worker:** worker process.
- **Supabase:** PostgreSQL and Supabase Auth.
- **Neo4j AuraDB:** graph database, initially managed/free tier if currently suitable.
- **Redis Cloud:** Redis, initially managed/free tier if currently suitable.
- **GitHub Actions:** CI.
- **Grok API:** initial AI provider, subject to verification.

The architecture must not depend on the free tier being sufficient for every production workload. The project should be deployable within realistic resource and cost constraints, and provider limitations must be checked before final deployment decisions.

## 16.3 Deployment early

Deployment groundwork must be established early.

- Create deployable frontend and backend foundations.
- Establish environment configuration.
- Deploy a minimal application.
- Connect managed services incrementally.
- Establish CI.
- Deploy worker separately.
- Verify cross-service communication and credentials.
- Add analysis capabilities progressively.
- Use deployment tests and gates.
- Avoid a final-stage deployment scramble.

## 16.4 Portability

- Avoid provider-specific assumptions in core analysis modules.
- Use adapter interfaces for external services where appropriate.
- Keep environment configuration documented.
- Use Docker and standard project tooling.
- Keep project files compatible with AI builder transfer and later development in AntiGravity.
- Do not require proprietary AI-builder execution capabilities for application operation.

---

# 17. Testing and Architecture Validation

Testing strategy is fully detailed in the Quality, Security, Testing & Deployment specification. Architecture must support:

- Unit testing of modules.
- Integration testing across persistence and external service adapters.
- API tests.
- Worker/job tests.
- Analysis engine tests.
- Graph tests.
- Frontend tests.
- End-to-end tests.
- Security tests.
- Performance and resource tests.
- Migration tests.
- Recovery and lifecycle tests.

## 17.1 Test repositories

Controlled test repositories must cover, as appropriate:

- Supported language files.
- File structure.
- Imports.
- Dependencies.
- Symbol extraction.
- References.
- Cycles.
- Potential unused-code candidates.
- Architecture boundaries/groups.
- History.
- Exclusions.
- Unsupported constructs.
- Syntax errors.
- Large files.
- Malicious or unsafe repository content.
- Dynamic language behavior.
- Framework-specific patterns.
- Graph consistency.
- Snapshot differences.

Tests must validate expected behavior and limitations, not merely that the code runs.

## 17.2 Integration validation

The project must be built through integrated vertical slices.

At phase gates:

- Existing components must continue working.
- Contracts must be checked.
- Data persistence and retrieval must be verified.
- Worker and API interaction must be verified.
- Graph integration must be verified when relevant.
- Frontend integration must be verified.
- Tests and documentation must be updated.
- Local verification must be performed by the user as part of the approval workflow.

---

# 18. Architecture Decisions and Constraints

## 18.1 Approved architectural direction

| Decision | Baseline |
|---|---|
| Application style | Modular monolith |
| Worker | Separate background worker process |
| Backend | Flask / Python |
| API | REST + JSON, versioned |
| API contract | OpenAPI |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Validation | Pydantic or verified integrated schema layer |
| Queue | RQ |
| Queue/coordination | Redis |
| Application data | PostgreSQL authoritative |
| Graph data | Neo4j specialized |
| Authentication | Supabase Auth |
| Repository access | GitHub App, separate from login |
| Frontend | React, TypeScript, Vite |
| Styling | Tailwind CSS, shadcn/ui where appropriate |
| Routing | React Router |
| Server state | TanStack Query |
| Graph visualization | Library to be evaluated and selected |
| Parsing | Tree-sitter candidate, compatibility and language coverage verified |
| AI provider | Grok API initially, subject to verification |
| AI architecture | Provider adapter + backend-controlled retrieval |
| Deployment | Vercel + Render API/worker + Supabase + Neo4j Aura + Redis Cloud, subject to verification |
| CI | GitHub Actions |
| Local tooling | Docker/Compose where appropriate |
| Architecture scope | No microservices or Kubernetes initially |
| Routine repository execution | Prohibited |
| Source-of-truth application/job state | PostgreSQL |
| Graph source | Analysis-scoped graph representation |
| Deployment strategy | Early, incremental deployment |

## 18.2 Decisions delegated to technical implementation

The following should be selected and documented by the engineering implementation within approved constraints:

- Exact backend module and file structure.
- Specific parser binding and grammar versions after compatibility verification.
- Language-specific extraction details.
- Exact analysis algorithms.
- Graph schema implementation and batching.
- Graph visualization library.
- Search implementation and indexing.
- Exact schema and migration details.
- Exact resource-limit values after testing.
- Exact quota values and reset rules, subject to approved product policy.
- Provider configuration and API adapter details.
- Logging and observability libraries.
- Specific CI security tools.
- Deployment settings and environment configuration.
- Performance optimization decisions.
- Exact testing frameworks and test fixtures.

Delegation does not permit changing core architecture, adding major infrastructure, removing product requirements, or introducing new product scope without approval.

## 18.3 Unresolved decisions policy

Unresolved consequential decisions must be reported and approved, or handled through a documented, safe, configurable interim decision where the specification permits.

The AI must not silently:

- Replace a database.
- Replace authentication.
- Change the queue system.
- Add microservices.
- Add a major infrastructure provider.
- Execute repository code.
- Expand private-repository permissions.
- Change analysis scope.
- Remove product capabilities.
- Introduce monetization.
- Change user-data retention or AI data-sharing policies.
- Alter the design constitution.
- Claim a capability is complete when it is not.

---

# 19. Architecture Evolution and Change Management

Architecture may evolve during implementation when testing, compatibility, resource constraints, or technical evidence warrants it.

Every significant change must:

1. Identify the existing decision and reason for changing it.
2. Describe the proposed alternative.
3. Explain why it is necessary.
4. Identify affected modules, contracts, data, deployment, roadmap, tests, and documentation.
5. Assess migration and integration risks.
6. Assess security, cost, resource, and maintenance implications.
7. Record the decision and its status.
8. Obtain approval when it affects a core decision, product scope, data lifecycle, security, or infrastructure direction.

The AI builder may make minor implementation decisions within delegated scope but must not silently rewrite the architecture.

---

# 20. Architecture Acceptance Criteria

The architecture is considered implemented only when the implementation demonstrates, with evidence, that:

1. The application is organized as a maintainable modular monolith.
2. API and background worker are distinct processes with documented responsibilities.
3. Frontend, API, worker, analysis engine, persistence, graph, and integrations use documented contracts.
4. Long-running repository analysis is asynchronous.
5. PostgreSQL is authoritative for application and job lifecycle state.
6. Neo4j is used for analysis-scoped graph relationships and traversal.
7. Redis is used for queue/coordination and justified transient uses, not as the authoritative application record store.
8. Cross-store consistency, recovery, and lifecycle behavior are implemented and tested.
9. Repository acquisition is controlled, temporary, bounded, and does not routinely execute repository code.
10. The analysis engine uses a shared representation and extensible language-analysis approach.
11. Language support and limitations are documented and verified with test repositories.
12. Analysis results identify the repository commit, engine version, and configuration.
13. Authentication and authorization are enforced server-side.
14. GitHub App repository access is distinct from login and appropriately scoped.
15. The AI assistant retrieves bounded context, respects permissions, and is protected against prompt injection.
16. The frontend is contract-aligned and does not access privileged databases directly.
17. Job cancellation, retries, failure, recovery, and cleanup behavior are implemented and verified.
18. Resource limits and usage controls are configurable and enforced.
19. Observability, structured logs, health, and error reporting are implemented appropriately.
20. Local setup and deployment are documented and reproducible.
21. Integration testing validates complete flows rather than isolated modules alone.
22. Architecture documentation reflects the actual implementation.

---

# 21. References and Verification Basis

The following authoritative documentation informed architectural candidates and will be rechecked during implementation for exact versions, compatibility, and current behavior:

- Tree-sitter documentation: parsing concepts, language grammars, bindings, and parser limitations. Tree-sitter provides syntax parsing and robust syntax-tree construction; semantic resolution remains an additional analysis responsibility.
- Flask documentation: application factory pattern and application setup.
- RQ documentation and Redis documentation: queueing, job lifecycle, workers, retry and failure behavior. The system must not assume exactly-once execution or rely on transient Redis job records as application truth.
- Neo4j Python Driver documentation: driver/session/transaction usage, connection handling, and transaction behavior. Driver/session handling must follow current documentation and thread-safety guidance.
- PostgreSQL, SQLAlchemy, Alembic, Supabase Auth, GitHub App, React, Vite, TanStack Query, OpenAPI, provider, and hosting documentation will be verified during the relevant implementation and deployment specification work.

### Reference links

- Tree-sitter: https://tree-sitter.github.io/tree-sitter/
- Flask application factory guidance: https://flask.palletsprojects.com/
- RQ documentation: https://python-rq.org/
- Redis documentation: https://redis.io/docs/
- Neo4j Python Driver: https://neo4j.com/docs/python-manual/current/

Current version compatibility, dependency licensing, hosting limits, pricing, quotas, and provider terms are not frozen by these links and must be checked before implementation/deployment.

---

**End of Document 02 — System Architecture & Technical Design**
