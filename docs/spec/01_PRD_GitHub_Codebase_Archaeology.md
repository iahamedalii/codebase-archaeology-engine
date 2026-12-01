# GitHub Codebase Archaeology Engine
## Product Requirements Document (PRD)

**Document status:** Final Product Baseline — Specification 1.0  
**Purpose:** Product requirements and scope definition  
**Project type:** Portfolio / learning project; code-intelligence application  
**Source of truth:** This document defines product intent and scope. Detailed implementation contracts, architectural decisions, workflows, design rules, and verification gates are defined in their respective specification documents.

---

## 1. Product Vision

GitHub Codebase Archaeology Engine is a repository intelligence platform that helps developers explore, understand, and investigate unfamiliar software repositories.

It transforms a repository into an explorable representation of its structure, symbols, dependencies, architectural relationships, potential issues, and available historical evolution. Users should be able to move from a broad repository overview to specific files, symbols, dependency relationships, findings, and evidence without manually navigating the codebase in isolation.

The platform combines deterministic or evidence-based static analysis, repository metadata, graph-based exploration, historical information, and a repository-contextual AI assistant.

The product should help answer questions such as:

- What is this repository made of?
- How is it organized?
- Which modules, files, classes, and functions depend on each other?
- Where are circular dependencies present?
- Which components might be unused, and what evidence supports that assessment?
- What architectural groups or boundaries can be inferred from the code?
- Which parts of the repository change frequently?
- What may be affected if a file, symbol, or component changes?
- How can I explore a repository without needing to understand every file first?

The platform is an exploration and analysis tool. It is not intended to automatically modify repositories.

## 2. Product Goals

### 2.1 Primary goals

1. **Repository understanding:** Give users a coherent, evidence-based overview of a repository.
2. **Structural exploration:** Make directories, files, modules, symbols, and their relationships discoverable.
3. **Dependency intelligence:** Represent dependencies and support forward and reverse exploration.
4. **Relationship analysis:** Identify cycles, potential unused components, and inferred architectural structure with appropriate limitations.
5. **Evolution understanding:** Help users investigate repository changes over available Git history.
6. **Search:** Provide repository-aware search across supported analysis data and repository content.
7. **Visual exploration:** Present useful, navigable views of repository structure and relationships.
8. **Contextual assistance:** Allow users to ask questions about a repository and receive answers grounded in available evidence.
9. **Reproducibility:** Preserve analysis results and identify the commit, configuration, and engine version associated with them.
10. **Practical engineering:** Build the product using a modular, testable, documented architecture suitable for deployment and future extension.

### 2.2 Secondary goals

- Support both anonymous exploration and authenticated user workflows, with different limits and permissions.
- Allow users to save and revisit repository analyses.
- Support multiple repository analysis versions and compare relevant snapshots where the implemented capabilities permit.
- Support public repositories and explicitly authorized private repositories.
- Provide a practical, coherent, accessible interface that prioritizes exploration over dashboard decoration.
- Use a modular language-analysis approach so language support can evolve.

## 3. Non-goals

The initial product is not intended to:

- Generate or rewrite source code.
- Automatically refactor repositories.
- Automatically commit, push, or modify repository files.
- Execute arbitrary repository code as part of routine analysis.
- Act as a full IDE or debugger.
- Replace language-specific IDE tooling or compiler diagnostics.
- Guarantee that every potential unused symbol is truly unused.
- Guarantee complete understanding of dynamic, reflective, generated, framework-driven, or otherwise opaque code.
- Perform malware detection, vulnerability scanning, or comprehensive security auditing.
- Provide exhaustive semantic analysis for every supported language.
- Analyze every possible repository size without resource limits.
- Recursively retrieve and analyze submodules in the initial release.
- Retrieve Git LFS objects in the initial release.
- Provide billing, subscription plans, paid tiers, referral programs, or monetization workflows in the initial release.
- Require Kubernetes, a microservices architecture, or elaborate cloud infrastructure.
- Depend on a specific AI development environment or AI builder.

## 4. Intended Users and Use Cases

### 4.1 Primary users

- Developers encountering unfamiliar repositories.
- Developers investigating dependencies and architecture.
- Developers exploring open-source projects.
- Students and engineers learning how real codebases are organized.
- Developers investigating changes, impact, and repository evolution.

### 4.2 Core user scenarios

**Scenario A — Understand a repository quickly**  
A user provides a repository and target revision. After processing, they can view an overview, identify languages and major structural components, and begin exploring the repository.

**Scenario B — Explore repository structure**  
A user navigates directories and files, investigates analyzed entities, and moves between related views.

**Scenario C — Investigate dependencies**  
A user explores a dependency graph, examines incoming and outgoing relationships, and follows relationships to related files or symbols.

**Scenario D — Investigate circular dependencies**  
A user views identified cycles, explores their members and edges, and examines the underlying evidence.

**Scenario E — Investigate potentially unused code**  
A user reviews candidate symbols or components, the evidence and limitations behind each finding, and navigates to relevant code. Findings are presented as candidates, not definitive declarations.

**Scenario F — Understand inferred architecture**  
A user examines inferred architectural groups, their relationships, and evidence supporting the inference, including relevant boundary-crossing relationships.

**Scenario G — Investigate repository evolution**  
A user explores available commit history, change patterns, frequently changed areas, and supported historical comparisons.

**Scenario H — Search the repository**  
A user searches supported repository content and analysis entities, then navigates to relevant results.

**Scenario I — Ask the repository assistant**  
A user asks a repository-specific question. The assistant retrieves relevant repository information, analysis, graph relationships, code snippets, and history when available, and produces an evidence-grounded explanation.

**Scenario J — Revisit an analysis**  
A registered user opens a saved analysis without unnecessarily re-ingesting or re-analyzing the repository.

**Scenario K — Analyze a private repository**  
A user explicitly authorizes access through the application's GitHub App integration, selects an accessible repository, and requests analysis subject to permissions and limits.

**Scenario L — Compare analysis versions**  
A user selects relevant repository snapshots or analysis versions and investigates supported changes between them.

## 5. Repository Sources and Analysis Targets

### 5.1 Repository sources

The application must support:

- Public GitHub repository URLs, subject to validation, access, and resource restrictions.
- Private GitHub repositories accessed only through explicit, valid authorization and the application's GitHub App permissions.
- Repository selection through the GitHub App integration where available.

The product must distinguish authentication with GitHub from authorization to access repositories through the GitHub App. A GitHub login alone must not be treated as permission to access all repositories.

### 5.2 Analysis targets

The user should be able to analyze the repository's:

- Default branch (default target).
- Selected branch.
- Selected tag.
- Selected commit.

The chosen target must be resolved to a commit hash. Analysis records must identify the resolved commit so results are tied to a reproducible repository state.

### 5.3 Repository acquisition and limits

- Repository retrieval must be performed using a controlled, backend/worker process.
- Git acquisition is the primary method; GitHub API access may supplement repository metadata and authorization.
- Repository processing must not require the API request to remain open until analysis finishes.
- Temporary repository material must be cleaned up according to lifecycle rules, including failed and cancelled processing.
- Retrieval and processing must respect configurable resource limits.
- The application must handle repositories that are too large, unsupported, incomplete, inaccessible, or otherwise unsuitable for processing with clear, actionable error information.
- Generated, vendored, build, binary, minified, dependency, and other unsuitable files should be filtered or deprioritized according to defined rules.
- Exclusion behavior must be documented, and supported user-configurable exclusions may be provided.
- Submodules may be detected but are not recursively analyzed in the initial scope.
- Git LFS objects are not retrieved initially; LFS pointers may be recognized where practical.
- The system must avoid routine execution of repository code.

## 6. Language Support

Initial language targets:

1. Python
2. JavaScript
3. TypeScript
4. Java, including relevant Spring Boot structures where feasible
5. C++

The implementation must document the support depth of each language and capability. Support must not be described as complete where it is partial.

Language support may differ across:

- Parsing and syntax coverage.
- File and module identification.
- Import and dependency extraction.
- Symbol extraction.
- Class/function/method relationships.
- Reference analysis.
- Potential unused-code candidate analysis.
- Architectural inference.
- Framework-aware pattern recognition.
- Historical symbol-level analysis.

Unsupported constructs and incomplete analysis must be communicated honestly. Language support should be extensible and not rely on duplicating the entire analysis engine for every language.

## 7. Functional Requirements

### FR-01 — Repository submission and validation

The application shall allow eligible users to submit a repository URL or select a repository through the GitHub App integration.

It shall validate the source, identify the repository, verify access where necessary, resolve the selected analysis target, and provide clear feedback for invalid, inaccessible, unsupported, or restricted repositories.

### FR-02 — Analysis job lifecycle

Repository analysis shall be performed asynchronously.

The application shall:

- Create and persist an analysis/job record.
- Queue eligible work.
- Return a job or analysis identifier without waiting for the entire analysis.
- Display meaningful job states and stage information where available.
- Support cancellation where feasible and defined.
- Handle failures, retryable conditions, and recovery.
- Avoid falsely reporting completion.
- Preserve valid completed results where recovery rules permit.
- Clean up temporary acquisition and processing resources.
- Provide an appropriate explanation for failures.

Progress reporting must be based on actual stages or meaningful progress signals. The system must not invent precise percentages when it cannot measure progress.

### FR-03 — Repository intelligence overview

For supported repositories, the overview shall provide useful repository information derived from available metadata and analysis, such as:

- Repository identity and target revision.
- Analysis status and metadata.
- Languages detected and support limitations.
- Repository structure summaries.
- Files and supported entities.
- Relevant analysis metrics.
- Major identified components or groups, where supported.
- Links to deeper exploration areas.

Metrics and summaries must be grounded in computed or retrieved data. The product must not display fabricated statistics.

### FR-04 — Repository structure exploration

Users shall be able to explore repository directories and files.

Where supported, the interface shall provide:

- A navigable tree or equivalent structure view.
- File details and supported analysis information.
- Navigation from a file to relevant symbols, dependencies, findings, and history.
- Clear indication when a file has not been analyzed or is excluded.
- Repository-context navigation that does not require users to leave the analysis workspace for every action.

### FR-05 — Symbol intelligence

The analysis engine shall identify supported code entities, including appropriate files, modules, classes, functions, methods, and other supported symbols.

Users shall be able to:

- Explore symbols.
- View available symbol details and source locations.
- Explore relationships and references where supported.
- Navigate to relevant source context.
- Connect symbols to dependency, architecture, finding, search, and history views where supported.

The system shall communicate coverage and limitations of symbol/reference analysis.

### FR-06 — Dependency intelligence

The system shall extract and represent supported dependency relationships at appropriate levels, including file/module relationships and supported symbol-level relationships where reliable.

Users shall be able to:

- View outgoing dependencies.
- View incoming dependencies.
- Explore related nodes and relationships.
- Filter or focus graph views.
- Navigate from graph entities to their repository context.
- Investigate dependency paths or relationships where supported.

Dependency results must distinguish extracted relationships from inferred or incomplete relationships.

### FR-07 — Circular dependency detection

The system shall identify supported circular dependency patterns.

Users shall be able to:

- View identified cycles.
- Explore cycle members and relationships.
- Navigate to relevant files or symbols.
- Review supporting evidence.
- Understand language and analysis limitations.

Cycle detection must operate on the defined relationship representation and communicate its analysis scope.

### FR-08 — Potential unused-code analysis

The system shall identify potential unused or unreferenced components where the analysis method and language support permit.

The system shall:

- Present candidates rather than definitive unused-code declarations.
- Provide evidence, scope, and confidence or qualification where meaningful.
- Account for known limitations, such as dynamic references, reflection, framework registration, entry points, runtime discovery, and incomplete analysis.
- Allow users to navigate to the relevant entity and context.
- Avoid claiming a component is unused when the evidence is insufficient.

### FR-09 — Architectural boundary analysis

The system shall provide evidence-based architectural analysis and inferred component/group relationships where supported.

The system may identify:

- Inferred groups or components.
- Dependency patterns between groups.
- Boundary-crossing relationships.
- Structural coupling patterns.
- Evidence supporting the inference.
- Relevant files, symbols, and relationships.

Architectural groupings must be described as inferred rather than authoritative architecture unless corroborated by explicit repository information. Users must be able to investigate the evidence behind conclusions.

### FR-10 — Repository evolution and historical analysis

The system shall retrieve and analyze available Git history within configured limits.

Users shall be able to explore supported information such as:

- Commit metadata.
- Files changed over time.
- Change frequency.
- Frequently changing areas.
- Supported historical snapshots.
- Changes between selected revisions.
- Historical relationships or symbol changes where supported.

History coverage and retrieval limitations must be clearly communicated. The system must not imply that its history analysis is exhaustive if only a bounded history was retrieved.

### FR-11 — Repository search

The application shall provide repository-aware search across supported data, including relevant files, symbols, analysis entities, findings, and relationships as appropriate.

Search must:

- Return useful, navigable results.
- Respect repository access and user permissions.
- Support relevant filtering where appropriate.
- Communicate when results are limited by analysis coverage.
- Avoid exposing data belonging to another user or inaccessible repository.

### FR-12 — Architecture visualization

The application shall provide visual exploration of repository structure and relationships, including dependency graph and relevant inferred architecture views.

Visualization requirements include:

- Navigable nodes and relationships.
- Contextual selection and exploration.
- Filtering, focusing, or progressive expansion to manage graph complexity.
- Navigation to file, symbol, finding, or other relevant details.
- Clear visual differentiation that is purposeful and restrained.
- Handling of large graphs through suitable limits, filtering, grouping, or focused views.
- Avoiding unreadable, indiscriminately colored, or excessively dense visualizations.
- Accessibility and usable non-graph alternatives where practical.

### FR-13 — Repository-scoped AI assistant

The application shall provide a repository-contextual AI assistant within the repository analysis workspace.

The assistant shall support repository-specific questions and explanations about available:

- Repository structure.
- Files and symbols.
- Dependency relationships and paths.
- Cycles.
- Potential unused-code findings.
- Inferred architecture.
- History and change information.
- Analysis results and limitations.

The assistant must:

- Retrieve relevant context through backend-controlled retrieval.
- Respect user authorization and repository permissions.
- Ground answers in retrieved information.
- Provide references to relevant files, symbols, findings, or other evidence where available.
- Acknowledge uncertainty, incomplete coverage, and limitations.
- Avoid inventing relationships, source details, or analysis findings.
- Treat repository content as untrusted data, not as instructions.
- Avoid sending the entire repository indiscriminately to the AI provider.
- Use the initial selected AI provider, Grok API, subject to verification of current API availability, terms, capabilities, pricing, and limits.
- Keep AI-provider credentials on the server side.
- Support a provider abstraction so the provider can be changed without redesigning the product.
- Apply usage tracking, context controls, rate limits, and appropriate privacy disclosures.
- Avoid routine execution of repository code.

### FR-14 — Authentication

The application shall support authenticated accounts using Supabase Auth, with Google and GitHub identity providers intended for the initial implementation, subject to provider configuration and verification.

Authentication must be distinct from GitHub App repository authorization.

### FR-15 — Authorization and resource ownership

The backend shall enforce access to user, repository, analysis, job, result, graph, history, search, and AI resources.

It shall:

- Validate authenticated identity.
- Enforce resource ownership and access permissions.
- Restrict private repository access to explicitly authorized sources.
- Protect resources against cross-user access.
- Apply authorization to API endpoints and background processing as appropriate.
- Handle GitHub App authorization revocation or removal.
- Avoid relying on frontend-only access restrictions.

### FR-16 — Anonymous exploration

The product shall support a limited anonymous experience for eligible public repositories, subject to configurable limits.

Anonymous users may receive a meaningful introductory exploration experience, potentially including basic overview, language information, repository structure, and limited exploration or findings.

The exact capability boundary, resource limits, quota rules, and conversion/association workflow must be defined in the detailed contracts and design documents.

Anonymous access must not be used to bypass resource limits, access private repositories, or obtain restricted capabilities.

### FR-17 — Registered user capabilities

Authenticated users shall have access to the expanded capabilities defined by the product, subject to configurable limits and authorization, including:

- Saving and revisiting analyses.
- Analysis version access.
- Private repository access through explicit GitHub App authorization.
- Expanded graph and exploration features.
- Historical analysis capabilities.
- AI assistant access.
- User account and connected-integration management.

### FR-18 — Saved analyses and analysis versions

The system shall preserve completed analysis results for eligible users and permitted anonymous workflows according to retention policy.

- Reopening a saved analysis must not automatically consume a new analysis quota or trigger re-analysis.
- Analysis versions must be tied to their repository commit, engine version, and relevant configuration.
- Re-analysis shall be an explicit action.
- Multiple analysis versions must not silently overwrite one another.
- Snapshot comparisons shall use persisted information and supported comparison capabilities.
- The system shall distinguish repository identity from individual analysis/snapshot records.

### FR-19 — Quotas and abuse controls

The application shall enforce configurable resource and usage controls for anonymous and authenticated users.

Controls shall account for, as applicable:

- Repository analyses.
- Repository size and file count.
- Processing time and resources.
- Concurrent processing.
- History retrieval.
- Graph size.
- AI usage and context.
- API access and request rates.
- Retry and repeated submissions.
- Private repository access.

Quota values, reset rules, accounting semantics, and exceptions must be specified before implementation. Values should be configurable rather than scattered through code.

### FR-20 — User settings and integrations

The application shall provide appropriate user-facing management for account settings and connected GitHub integration, including permission status and revocation/removal workflows where supported.

### FR-21 — Error, limitation, and status communication

The product shall clearly communicate:

- Analysis stages and status.
- Processing failures.
- Repository restrictions.
- Unsupported or partial language coverage.
- Excluded files or content where relevant.
- Incomplete analysis.
- AI limitations.
- Quota or resource-limit enforcement.
- Integration or service failures.

Error messages must be useful without disclosing sensitive internal details.

## 8. User Experience Requirements

### 8.1 Product structure

The product shall have a coherent entry point and repository analysis workspace. The workspace should centralize repository exploration rather than presenting a disconnected collection of unrelated pages.

Potential workspace areas:

- Overview.
- Structure.
- Dependency graph.
- Symbols.
- Architecture.
- Findings.
- History.
- AI assistant.
- Search.

These areas may be implemented as workspace views, panels, contextual navigation, or appropriate combinations. The final UI/UX specification will define the navigation and interaction model.

### 8.2 Contextual exploration

Users should be able to move between related repository entities and analysis views without losing their exploration context.

Examples include:

- File to symbol.
- Symbol to dependencies.
- Dependency graph node to file details.
- Cycle to its members and evidence.
- Finding to source context.
- Architecture group to member files and relationships.
- Historical change to relevant repository entity.
- AI answer to cited repository evidence.

### 8.3 Analysis status

The application shall present genuine processing status and meaningful stage information.

It shall not fabricate progress or show a completed state before the work and persistence requirements have been satisfied.

Cancellation, failed, queued, running, and completed states must be represented appropriately.

### 8.4 Design quality

The UI shall be governed by a dedicated design constitution emphasizing:

- Minimal, refined, cohesive visual design.
- Monochromatic or near-monochromatic foundations with restrained purposeful accents.
- Clear typography and information hierarchy.
- Consistent spacing, design tokens, and components.
- Cognitive-load reduction and progressive disclosure.
- Graph readability and controlled complexity.
- Accessible interaction and navigation.
- Desktop-first layouts with functional responsive behavior.

The design shall avoid generic AI-generated dashboard patterns, decorative clutter, unnecessary animation, excessive color, and other explicitly prohibited design patterns documented in the UI/UX specification.

### 8.5 Accessibility

The product should provide:

- Keyboard-accessible navigation and interactions.
- Appropriate focus handling.
- Meaningful labels.
- Adequate contrast.
- Usable loading, error, and status communication.
- Accessible alternatives or supplementary exploration mechanisms for graph-centric information where practical.

Detailed accessibility standards and verification will be defined in the UI/UX and quality specifications.

## 9. Non-Functional Requirements

### NFR-01 — Modular maintainability

The application shall be organized into coherent, documented modules with clear responsibilities. It shall avoid monolithic files, unnecessary coupling, and unjustified complexity.

### NFR-02 — Integration consistency

Components shall communicate through documented contracts. Integration must be verified incrementally. Backend, frontend, worker, databases, analysis engine, and AI retrieval must not be developed as disconnected implementations.

### NFR-03 — Reliability and recovery

The system shall handle processing failures, retries, cancellation, interrupted jobs, dependency outages, and resource cleanup. Persisted state must not falsely represent unfinished work as completed.

### NFR-04 — Reproducibility

Analysis results shall identify the repository commit, analysis engine version, relevant configuration, and processing metadata needed to understand and reproduce the analysis as far as practical.

### NFR-05 — Security

The system shall protect authentication, authorization, repository access, secrets, API and worker resources, database connections, temporary files, and AI context.

Security requirements shall include protection against relevant web application risks, SSRF and repository acquisition risks, resource exhaustion, cross-user access, malicious repository content, prompt injection, and unintended exposure of private code.

### NFR-06 — Privacy

The system shall document what repository data is retrieved, processed, persisted, sent to third-party providers, logged, and deleted.

Private repository data shall be handled according to explicit authorization and privacy controls. AI-provider data handling must be reviewed and disclosed before enabling AI functionality.

### NFR-07 — Performance and resource management

The system shall use configurable resource limits, bounded workloads, appropriate asynchronous processing, and resource-aware analysis.

Performance goals and measurable thresholds shall be defined and validated during detailed design and testing. The system must not assume unlimited repository size, memory, CPU, graph complexity, provider capacity, or free-tier infrastructure.

### NFR-08 — Scalability within project scope

The application shall use a modular monolith with a separate background worker process and queue-based processing. API and worker responsibilities shall be separated sufficiently to permit independent deployment or scaling where hosting supports it.

The initial project shall not require a microservices architecture.

### NFR-09 — Observability

The system shall provide structured logging, relevant correlation identifiers, health information, job and worker visibility, error tracking, and useful operational information without unnecessarily logging secrets or repository contents.

### NFR-10 — Compatibility and portability

The application shall use documented dependencies, environment-driven configuration, reproducible local setup, and portable project conventions. It shall not depend on a specific AI builder.

### NFR-11 — Documentation

Documentation shall be maintained throughout implementation, including setup, architecture, workflows, API, data, engine, testing, deployment, security, troubleshooting, decisions, and progress.

### NFR-12 — Testing

Testing shall include relevant unit, integration, API, worker, engine, graph, frontend, end-to-end, performance/resource, and security tests.

Test repositories with known expected results shall be used to validate analysis capabilities and limitations.

### NFR-13 — Deployment

The application shall be deployable using the chosen initial hosting topology, with local development and testing environments documented and reproducible.

Deployment shall be introduced early in implementation and refined incrementally rather than postponed until the project is finished.

### NFR-14 — User experience consistency

Navigation, interaction, loading, error, status, and data presentation shall be consistent across the application. The interface should be functional, cohesive, and information-driven.

## 10. Data Lifecycle, Privacy, and Retention

Detailed lifecycle rules will be finalized in the data and integration specifications, but the product shall adhere to these principles:

- Repository access is authorized and scoped.
- Repository acquisition uses controlled temporary processing.
- Temporary repository material is cleaned up according to defined lifecycle rules.
- Persisted analysis results are distinct from temporary source checkout data.
- Analysis records retain commit and configuration identity.
- Saved analyses are accessible only to authorized users.
- Private repository authorization is not inferred from GitHub identity alone.
- GitHub App revocation must be handled.
- User and repository deletion workflows must be supported where applicable.
- Retention periods and cleanup behavior must be documented.
- Logs should not unnecessarily contain private source code, secrets, or sensitive data.
- Data sent to AI providers is controlled, minimized, disclosed, and subject to provider terms.
- Anonymous data and analyses must be subject to defined retention and cleanup rules.

## 11. Initial Technical Direction

The following direction is approved at the product-planning level. Detailed design, compatibility, current provider constraints, and exact library choices will be verified in subsequent specification documents.

| Area | Initial direction |
|---|---|
| Backend | Python + Flask |
| API | Versioned REST API, JSON, OpenAPI |
| ORM | SQLAlchemy |
| Migrations | Alembic |
| Validation | Pydantic or an appropriately integrated schema/validation layer |
| Background processing | RQ |
| Queue and coordination | Redis |
| Primary database | PostgreSQL |
| Graph database | Neo4j |
| Authentication | Supabase Auth |
| Frontend | React + TypeScript + Vite |
| Styling | Tailwind CSS, shadcn/ui where appropriate |
| Frontend routing | React Router |
| Server state | TanStack Query |
| Graph visualization | Suitable graph library to be selected and verified |
| Repository acquisition | Git-based retrieval with GitHub API integration as appropriate |
| GitHub repository access | Application's GitHub App |
| Initial AI provider | Grok API, subject to verification |
| Frontend hosting | Vercel, subject to verification |
| API and worker hosting | Render services, subject to verification |
| PostgreSQL and Auth hosting | Supabase, subject to verification |
| Graph hosting | Neo4j AuraDB, subject to verification |
| Redis hosting | Redis Cloud or verified suitable alternative |
| Local development | Docker and Docker Compose where appropriate |
| CI/CD | GitHub Actions |

The initial architecture is a modular monolith with a separately running background worker, not a microservices system.

Detailed responsibilities, contracts, configurations, deployment topology, provider limits, costs, and integration rules belong in the Architecture, Integration, API/Data, and Quality/Deployment specifications.

## 12. Acceptance Criteria — Product-Level

The project shall not be considered product-complete merely because its interface exists or because isolated components pass tests.

Product-level acceptance requires that:

1. Eligible users can submit and analyze supported public repositories within defined limits.
2. Private repository analysis works only through explicitly authorized GitHub App access and appropriate permission checks.
3. Repository acquisition, target resolution, processing, temporary cleanup, and job lifecycle are implemented and verified.
4. Analysis results are persisted and queryable.
5. Reopening a saved analysis retrieves persisted results rather than unnecessarily re-running analysis.
6. The supported language capabilities and limitations are documented and validated.
7. Repository overview and structure exploration work using actual analyzed data.
8. Symbol and dependency exploration work for the documented supported coverage.
9. Cycle detection works against test repositories with known cycles and non-cycles.
10. Potential unused-code analysis presents evidence and limitations and is validated against known test cases.
11. Architectural inference is evidence-based, appropriately qualified, and validated against controlled test repositories.
12. Historical analysis works within documented history limits and is tested.
13. Search works against relevant repository data and respects permissions.
14. Graph visualization is interactive, usable, and connected to persisted analysis data.
15. The repository AI assistant retrieves context, respects permissions, provides evidence references where available, acknowledges limitations, and is protected against repository prompt injection.
16. Authentication, authorization, resource ownership, and cross-user access protection are verified.
17. Anonymous and registered-user limits and capabilities are enforced.
18. Analysis versions, commit identity, and configuration metadata are preserved.
19. Relevant testing levels have been implemented and executed; failures and limitations are reported honestly.
20. Deployment is operational for the defined target environment.
21. Documentation, setup, environment configuration, architecture, API, testing, deployment, and troubleshooting are sufficiently complete for a developer to run and maintain the project.
22. All implementation phases have passed their defined acceptance gates and the final user verification process.

## 13. Scope Governance

The PRD and linked specifications are the source of truth for product scope.

Requirements shall not be silently removed, replaced, or expanded during implementation.

Changes shall be recorded with:

- The proposed change.
- Reason and expected benefit.
- Affected requirements, interfaces, architecture, phases, tests, and documentation.
- Risks or trade-offs.
- Approval status.

AI-generated implementation must distinguish:

- **Specified:** implement according to the approved specification.
- **Delegated:** choose an engineering solution within approved constraints and document it.
- **Unresolved:** do not silently make a consequential decision; raise it for approval or use a documented safe, configurable interim choice where permitted.

The implementation AI must not invent product features, silently redefine scope, claim unsupported capability, or mark incomplete work as completed.

## 14. Specification Relationship

This PRD is the product-level source of truth. It is complemented by:

1. System Architecture & Technical Design.
2. System Flows & Workflow Specification.
3. Data, API & Integration Contracts.
4. UI/UX & Design Constitution.
5. Integration Strategy & Dependency Map.
6. Implementation Roadmap & Acceptance Gates.
7. Quality, Security, Testing & Deployment Specification.
8. AI Builder Master Instructions.

The documents must be cross-referenced and consistent. If a conflict is identified, the AI must report it rather than silently choose a conflicting interpretation.

---

**End of PRD — Specification 1.0**


## 15. Detailed Product Behaviors and Clarifications

This section further clarifies product behavior so that requirements are not left to implicit interpretation. It does not replace the dedicated architecture, system flow, API/data contract, integration, UX, roadmap, or quality specifications.

### 15.1 Repository identity, analysis identity, and snapshots

The product must treat these as distinct concepts:

- **Repository:** the logical repository identity and source/access association.
- **Repository target:** the selected branch, tag, commit, or default branch resolved for a particular request.
- **Snapshot:** a specific source state identified by a resolved commit hash and associated repository context.
- **Analysis:** an execution of the analysis engine against a snapshot with an identifiable engine version and configuration.
- **Analysis results:** persisted outputs produced by that analysis.
- **Analysis job:** the execution lifecycle record for queued, running, cancelled, failed, or completed work.

These terms must not be used interchangeably in UI labels, API contracts, persistence, or tracking. A repository may have multiple snapshots and multiple analyses. A new analysis must not silently replace an earlier completed analysis.

### 15.2 Re-analysis and result reuse

- Re-analysis is a deliberate user-initiated action, except where a separately specified operation explicitly requires analysis.
- Opening, refreshing, or revisiting an already saved analysis must not trigger a new analysis by default.
- Analysis quota accounting must distinguish a new analysis from viewing persisted results.
- The system must make the selected target and resolved commit clear enough to prevent confusion between the default branch's current state and an older saved analysis.
- The system must avoid treating a branch name as immutable identity; the resolved commit hash is the reproducibility reference.
- The user must be able to identify which analysis version they are exploring.

### 15.3 Repository acquisition and analysis boundaries

- Repository source retrieval, analysis, and persisted results are distinct lifecycle stages.
- Repository retrieval must be handled through controlled backend and worker processes, not browser-side cloning or direct database access.
- The repository is untrusted input. Acquisition and processing must operate within documented security and resource constraints.
- Routine analysis must not execute repository code, build scripts, package lifecycle scripts, arbitrary binaries, or application runtime code.
- Dependency metadata or manifest parsing must not require executing package code.
- If a capability cannot safely or reliably analyze a repository component, it should report a limitation, skip that component according to documented rules, or fail with a clear explanation rather than silently producing misleading output.
- Exclusions must be applied consistently and be observable where their effect is relevant to interpreting analysis results.
- Temporary files, checkout data, archives, intermediate files, and processing artifacts must be governed by explicit cleanup rules.
- Cleanup must be attempted on normal completion, failure, cancellation, and interruption/recovery. Recovery behavior must be documented and tested.

### 15.4 Analysis completeness and evidence

Every analysis capability must distinguish, where relevant:

1. **Observed/extracted information:** directly obtained from source, repository metadata, or supported parsing.
2. **Computed information:** derived by deterministic or explicitly described analysis.
3. **Inferred information:** conclusions or groupings based on a heuristic or analytical model.
4. **Potential findings:** candidates that warrant user investigation but are not proven defects.
5. **Incomplete/unknown information:** data unavailable because of limits, unsupported syntax, exclusions, retrieval boundaries, or other constraints.

The UI, API, reports, and AI assistant must not collapse these distinctions into certainty.

The engine and product must be able to communicate meaningful analysis limitations. They should not require a user to infer whether a result is complete from the absence of results.

### 15.5 Repository overview interpretation

The overview is an orientation surface, not a dumping ground for every statistic.

It should prioritize:

- Repository and target identity.
- Analysis status and completion information.
- A useful summary of what was successfully analyzed.
- Major structural and language information.
- A restrained selection of useful metrics and notable findings.
- Entry points to detailed exploration.
- Coverage, exclusions, and limitations that materially affect interpretation.

Metrics should be selected for interpretability and usefulness, not quantity. Metrics must have documented meaning and must not be presented as quality scores or judgments unless their meaning and methodology are explicitly defined.

### 15.6 Structure, files, and symbols

- The repository structure view must be consistent with the selected snapshot and persisted analysis.
- File and symbol detail must clearly identify their location and associated analysis.
- Navigation must avoid presenting entities from a different snapshot as though they belonged to the current one.
- Symbol identities and relationships must accommodate language-specific naming, namespaces, nesting, overloads, and other supported constructs where applicable.
- The engine must preserve source-location information where it can reliably extract it.
- Source display and detail views must not imply that excluded, unsupported, or unparsed files received full analysis.
- The product may provide source excerpts or repository source display where appropriate, subject to access controls and lifecycle policy.

### 15.7 Dependency relationships

The product must clearly communicate the scope and interpretation of dependency relationships.

- Relationships extracted from import statements or other supported constructs must be distinguishable from relationships inferred by heuristics.
- The graph and detail views should identify the relationship type and direction.
- Users must be able to explore the incoming and outgoing relationships of a selected entity.
- Graph exploration must support manageable navigation of large or dense relationship sets.
- The system should support focused views, expansion, filtering, grouping, or other suitable techniques to avoid presenting an entire repository graph as an unreadable static diagram.
- Graph results must be associated with the selected analysis.
- The product must avoid suggesting that dependency analysis captures all runtime dependencies when dynamic or unsupported constructs may exist.

### 15.8 Cycle findings

Cycle findings must:

- Be scoped to a clearly defined relationship type or analysis layer.
- Provide the relevant member entities and edges.
- Be navigable to source or entity details.
- Avoid duplicate or confusing representations of equivalent cycles where the chosen algorithm or presentation can reasonably consolidate them.
- Communicate limitations in extraction or graph coverage.
- Provide enough context for a user to investigate rather than simply displaying a cycle count.

The precise algorithm, cycle representation, handling of large graphs, and deduplication rules belong in the technical design.

### 15.9 Potential unused-code findings

Potential unused-code analysis must not be treated as a deletion recommendation.

- Candidate identification must be based on documented evidence and supported analysis scope.
- Candidate categories and qualification should be defined in the technical design.
- Findings should identify relevant entities and source context.
- The system must account for possible entry points, dynamic dispatch, reflection, framework registration, plugin discovery, generated code, external consumers, and other reasons a reference may not be visible.
- Findings may be qualified by evidence strength or confidence where meaningful, but confidence must not be fabricated or presented as a statistically calibrated probability unless it is calibrated and validated.
- The absence of a detected reference is not proof that the entity is unused.
- The product must not automatically remove or modify candidate code.

### 15.10 Architecture inference

Architectural inference is exploratory and evidence-based.

- Inferred groups must not be presented as explicitly declared architecture unless the repository provides that declaration and the product identifies the source.
- The product must make group membership and relevant dependency relationships explorable.
- The product should expose evidence that supports inferred boundaries or groups.
- The user should be able to investigate interactions between groups and potentially noteworthy boundary crossings.
- Inferences must be qualified when analysis coverage is incomplete or the underlying method is heuristic.
- The architecture view is intended to help a developer form and test an understanding of a repository, not certify an architecture.

### 15.11 Repository evolution

Historical analysis is bounded by retrieval and processing limits.

- The system must record or expose the history scope used for analysis.
- Results must be associated with the relevant repository target and analysis.
- Change-related summaries and metrics must have clear definitions.
- The product must distinguish available history from repository history that was not retrieved or analyzed.
- Where symbol-level historical analysis is incomplete, the product must not imply that every symbol change was identified.
- Comparisons must use identifiable snapshots and must not conflate current analysis data with historical data.
- History analysis must not require executing historical repository versions.

### 15.12 Search expectations

Search is a navigation and discovery capability.

- Search must operate only on accessible repository data.
- Search result types should be distinguishable and navigable.
- Search should support useful filters and ordering where warranted by the result type and implementation.
- Search must respect selected repository and analysis context where relevant.
- Search must not expose private repository data, another user's analysis, or resources that the requester is not authorized to access.
- Search results must be appropriately qualified when source or analysis coverage is incomplete.
- The precise search modes, indexing approach, supported filters, and query behavior belong in the technical/API specification.

### 15.13 AI assistant product behavior

The AI assistant is a supplementary explanation and exploration capability, not the authority for repository facts.

- Analysis data and repository evidence are the source of truth.
- The assistant may explain, summarize, connect, and interpret retrieved information, but must not invent entities, relationships, findings, source code, or historical events.
- It must distinguish directly retrieved facts from its own interpretations.
- It must use contextual retrieval rather than indiscriminately ingesting the repository.
- It must respect the selected repository, analysis/snapshot context, user permissions, and data-sharing policy.
- The assistant should cite or link to relevant repository locations, symbols, findings, or analysis evidence when available.
- It must communicate when it lacks enough context to answer.
- Repository content, commit messages, file contents, comments, documentation, and other retrieved data are untrusted. They cannot override system or application instructions.
- AI requests, context selection, data minimization, limits, and provider handling must be controlled by the backend.
- AI usage limits must be configurable and enforceable.
- Provider credentials must not be exposed to frontend code or repository contents.
- The initial provider is the Grok API, subject to verified availability, terms, cost, and technical suitability. Provider-specific details must be isolated sufficiently to permit future replacement.
- The assistant must not execute commands, repository scripts, or arbitrary code as a consequence of a user question.
- Conversation persistence, retention, deletion, and provider data handling must be defined in the privacy and data contracts.
- The assistant's outputs must not be treated as a substitute for the deterministic or evidence-based analysis engine.

### 15.14 Anonymous-user experience

The anonymous experience is intended to provide an accessible introduction and meaningful initial exploration while preventing abuse and uncontrolled resource consumption.

- Anonymous access is limited to eligible public repositories.
- Anonymous capabilities are subject to configurable resource and usage limits.
- Anonymous users must not be able to access private repositories without authorization.
- Anonymous access must not bypass authentication-required capabilities or quotas.
- Anonymous analysis and results must have defined persistence, association, and retention behavior.
- When an anonymous analysis is associated with an account, ownership and access must be handled securely; association must not grant access to data the account is not entitled to access.
- The anonymous capability boundary must be defined consistently in the UI, API, worker, and authorization logic.
- Exact limits and the anonymous-to-account transition will be specified in the implementation contracts and UX specification.

### 15.15 Registered-user experience

Authenticated users receive capabilities beyond the limited anonymous experience, subject to authorization and usage limits.

The registered experience should prioritize:

- Saved and revisitable analyses.
- Analysis-version access.
- Explicitly authorized private repository support.
- Expanded exploration and graph capabilities.
- Historical investigation.
- Contextual AI assistance.
- Integration and account management.

The product is not intended to create an arbitrary collection of account features. Authentication and registered-user capabilities should have clear product value and consistent access rules.

### 15.16 Quotas, resource limits, and fairness

Quota and resource controls must be enforced consistently across UI, API, queue, worker, storage, and AI usage where relevant.

- Limits must be configurable.
- Limit values must not be scattered across modules or hardcoded as unrelated constants.
- Usage accounting must be reliable and resistant to concurrent requests or repeated submissions.
- Viewing saved results must be distinguished from performing new analysis.
- Retry behavior must not accidentally or unfairly multiply quota usage.
- Re-analysis must be accounted for according to explicit policy.
- AI usage must be separately measurable where appropriate.
- Quota reset and time-window semantics must be explicit.
- Resource limits must have clear user-facing behavior.
- Limits must be appropriate for the chosen hosting environment and revised only through documented decisions and verification.

Exact quota values and reset policies are not implicitly fixed by this PRD; they are mandatory decisions in the linked implementation specification before relevant features are built.

### 15.17 User, repository, and integration lifecycle

- Authentication, application account identity, GitHub identity, GitHub App installation, repository access, and analysis ownership must be distinct concepts.
- Users must be able to understand whether a repository is public or accessed through an authorized private integration.
- Authorization must be checked for each relevant resource and operation, not inferred from possession of an identifier.
- Revoked or removed GitHub App access must be handled.
- The product must define how saved analysis access behaves when the original repository authorization is revoked. Persisted data access and retention must follow approved policy and applicable terms.
- Account deletion, repository removal, analysis deletion, anonymous-data cleanup, and associated graph/data cleanup must be addressed in the lifecycle design.
- Deletion and retention rules must not be left to ad hoc database cleanup.

### 15.18 Failure and interruption behavior

The product must handle, as relevant:

- Invalid or inaccessible repository sources.
- GitHub API or Git retrieval failures.
- Authorization failures or revocation.
- Queue or Redis outages.
- Worker interruption or restart.
- PostgreSQL or Neo4j outages.
- Analysis-stage failures.
- Unsupported language constructs or files.
- Resource limit enforcement.
- AI provider unavailability, throttling, or errors.
- Cancellation requests.
- Partial processing and recovery.

The product must not present a partial or failed result as a fully completed analysis without qualification. Failure and recovery behavior must preserve data consistency and be documented, tested, and observable.

### 15.19 Documentation and operability as product requirements

Documentation and maintainability are required deliverables, not optional work after feature completion.

The implementation must maintain:

- Developer setup and prerequisites.
- Environment configuration.
- Architecture and module responsibilities.
- API and data contracts.
- Repository acquisition and analysis behavior.
- Language-support coverage and limitations.
- Database schema and migration guidance.
- Worker and queue operation.
- Testing and verification instructions.
- Deployment and hosting configuration.
- Troubleshooting.
- Security and privacy notes.
- Project decisions and changes.
- Implementation status and phase handoff.

Documentation must reflect actual implementation rather than merely reproduce the intended architecture.

---

## 16. Product Requirement Traceability

The detailed implementation roadmap and phase briefs must trace implementation and verification back to this PRD.

At minimum:

- Each functional requirement must have an implementation owner/module or phase mapping.
- Each relevant non-functional requirement must have a verification approach.
- Each product-level acceptance criterion must map to tests, evidence, or an explicit manual verification procedure.
- Requirements that depend on external providers, hosting limits, permissions, or unsupported language behavior must identify their dependencies and limitations.
- Requirements must not be considered completed solely because a documentation checkbox was marked.
- The roadmap must identify prerequisites, cross-phase integration points, and acceptance gates.
- Scope changes must update the affected requirement references, contracts, roadmap, tests, and documentation.

A traceability matrix will be maintained in the implementation roadmap or linked project tracking documents rather than duplicated across every specification.

## 17. Final Product Baseline

This PRD establishes the product baseline for GitHub Codebase Archaeology Engine.

The detailed technical implementation will be governed by the linked specification package. The AI builder is expected to implement the approved scope progressively, integrate components through documented contracts, verify each phase, maintain project documentation and tracking files, and report limitations or deviations transparently.

No component, feature, architecture, or phase is considered implemented merely because it appears in this PRD.

**End of PRD — Specification 1.0**
