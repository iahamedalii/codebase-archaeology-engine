# Document 06 — Audit Addendum and Clarifications
## GitHub Codebase Archaeology Engine

**Purpose:** Clarify implementation coverage and resolve instruction conflicts identified during the audit of Document 06. This addendum supplements Document 06; it does not replace its phase sequence or reopen settled architectural decisions.

---

## 1. Phase-approval rule and builder autonomy

Document 06's phase approval gates remain authoritative.

**Autonomy within a phase; user approval between phases.**

The builder may autonomously complete all routine work within the current phase, including file creation and modification, implementation, debugging, integration, tests, documentation, and progress tracking. The builder must not ask for approval of individual routine tasks or files.

At the end of each phase, the builder must:
- Report the phase scope and implementation completed.
- Record tests written, tests actually run, results and limitations.
- Update documentation and project tracking.
- Provide concise, actionable user verification steps.
- Identify any unresolved issues and external dependencies.
- Request explicit user approval before beginning the next phase.

The builder must not advance to another phase until the user approves the current phase. This preserves the roadmap's explicit approval gates.

---

## 2. Analysis-engine coverage tracking

The implementation roadmap and traceability record must track the analysis-engine capabilities specified across Documents 01–09. These may be implemented in different phases; this checklist does not require them all to be implemented in Phase 7.

Track the applicable requirements for:
- Repository processing and file inventory.
- Exclusions, processing coverage and failure reporting.
- Language detection and language adapters.
- AST parsing and shared intermediate representation.
- Files, modules, symbols, classes, functions and methods.
- Imports and supported relationship extraction.
- Dependency resolution and limitations.
- Dependency graph, traversal and reverse dependencies.
- Cycle detection.
- Architecture inference and evidence.
- Potential unused/dead-code analysis and caveats.
- Findings, evidence and confidence/limitations.
- Repository history and evolution within the agreed scope.
- Search within the agreed scope.
- Metrics and summaries within the agreed scope.
- Graph projection, persistence, querying, repair and lifecycle.
- Controlled test repositories and analysis evaluation.

A capability is not complete merely because a placeholder, interface, endpoint or file exists. It must satisfy its documented acceptance criteria and be integrated and tested where possible.

---

## 3. AI subsystem coverage and integration

The AI assistant is a substantive repository-intelligence subsystem, not simply a chatbot endpoint or a single provider call.

Trace the applicable requirements for:
- Provider abstraction and configurable model selection.
- Provider integration and failure handling.
- Retrieval from authorized persisted repository analysis.
- Symbol and source-code retrieval.
- Graph retrieval where relevant.
- Retrieval of analysis results, dependencies, findings and architectural evidence.
- Historical retrieval where appropriate and specified.
- Evidence selection and context construction.
- Context/token budget management.
- Prompt construction and instruction/data separation.
- Grounding and reference validation.
- Response validation.
- Conversation persistence and management.
- Repository and user isolation.
- Prompt-injection protection.
- Usage, quota and cost controls.
- Observability and privacy.
- AI evaluation.

These responsibilities may be implemented as modules within the approved architecture. They do not imply new services or unapproved scope.

### AI frontend

The AI phase acceptance criteria must also cover the integrated frontend experience, as specified:
- Repository-scoped question submission and conversations.
- Response presentation.
- Conversation management and history where specified.
- File/symbol/evidence references.
- Navigation from references into the repository workspace where feasible.
- Loading, failure and limit states.
- Honest presentation of uncertainty and unsupported requests.

The AI frontend must use the actual integrated AI subsystem, not disconnected mock functionality except in explicitly permitted development/test contexts.

### AI evaluation

Use a curated evaluation set and repeatable procedure appropriate to the project's scope. Evaluate, where applicable:
- Retrieval relevance and evidence selection.
- Answer correctness and grounding.
- Reference/citation correctness.
- Hallucination and unsupported claims.
- Context-limit behavior.
- Prompt-injection resistance.
- Repository isolation.
- Failure handling.
- Latency and usage/cost characteristics.

Distinguish retrieval, context-selection, model-response, grounding and reference failures where possible. Do not fabricate evaluation results or imply that a test was run when it was not.

---

## 4. Search and evolution acceptance coverage

During the specification integrity audit and implementation planning, verify the agreed search scope and repository-evolution scope against Documents 01–09.

Do not invent additional search features or historical-analysis features. Trace the agreed requirements into phases, tests and acceptance criteria.

Search coverage should be explicitly identified for the repository entities and content specified by the project.

Evolution/history coverage should be explicit for the agreed version/snapshot comparisons, historical relationships, structural changes and other specified capabilities. Commit-history display alone must not be treated as completion of broader evolution-analysis requirements if those requirements are in scope.

---

## 5. Complete repository delivery

Final delivery must include the complete, portable repository, as applicable:
- Backend.
- Frontend.
- Analysis engine.
- AI subsystem.
- Worker.
- Tests.
- Database migrations.
- Infrastructure and deployment configuration.
- Scripts.
- Documentation and setup instructions.
- Configuration templates without secrets.
- Project tracking and decision records.

The builder must package the complete repository into one downloadable archive where the environment supports it, verify the archive's existence and contents, and report any unverified or missing components. The user must not be required to manually assemble files from phase-specific deliveries.

---

## 6. Workspace capability verification

Before implementation, verify and document the available workspace mechanism and its practical limitations:
- File creation and modification.
- Persistence across implementation steps/sessions.
- Command execution.
- Dependency installation, if permitted.
- Testing and build execution.
- Repository packaging and download delivery.

Project Knowledge is a specification repository, not automatically a writable development workspace. If persistent workspace capabilities are unavailable, establish and explain the most reliable supported alternative without pretending that persistence exists.

---

## 7. Scope and precedence

This addendum clarifies tracking, acceptance, workflow and delivery. It does not authorize:
- Scope expansion.
- New infrastructure or services without justification and approval.
- Replacing the approved modular-monolith architecture.
- Changing finalized decisions.
- Skipping phase gates.
- Claiming unverified implementation or tests.

Documents 01–09 remain the source of truth. The addendum supplements Document 06 and should be incorporated into project tracking and implementation instructions.
