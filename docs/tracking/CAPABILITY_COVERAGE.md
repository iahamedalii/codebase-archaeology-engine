# Capability coverage

Implements the tracking the audit addendum asks for (`spec/06_Roadmap_Audit_Addendum.md` sections 2-4). A capability is not complete because a placeholder, interface, endpoint or file exists; it must meet its documented acceptance criteria, be integrated and be tested. Status vocabulary: `../CONVENTIONS.md`. IDs here are the builder's tracking labels. Last updated: 2026-12-01 (nothing implemented).

## A. Analysis engine (addendum section 2)

| ID | Capability | Phase(s) | Status | Acceptance evidence |
|---|---|---|---|---|
| AE-01 | Repository processing and file inventory | P6, P7 | NOT STARTED | - |
| AE-02 | Exclusions, processing coverage and failure reporting | P6, P7, P8 | NOT STARTED | - |
| AE-03 | Language detection and adapters (Python, JavaScript, TypeScript, Java, C++) | P7 | NOT STARTED | - |
| AE-04 | AST parsing and shared intermediate representation (IR) | P7 | NOT STARTED | - |
| AE-05 | Files, modules, symbols, classes, functions and methods | P7, P8 | NOT STARTED | - |
| AE-06 | Imports and supported relationship extraction | P7 | NOT STARTED | - |
| AE-07 | Dependency resolution and its limitations | P7, P8 | NOT STARTED | - |
| AE-08 | Dependency graph, traversal and reverse dependencies | P8, P10, P11 (SI-19) | NOT STARTED | - |
| AE-09 | Cycle detection | P11 | NOT STARTED | - |
| AE-10 | Architecture inference and evidence | P11 | NOT STARTED | - |
| AE-11 | Potential unused/dead-code analysis and caveats | P11 | NOT STARTED | - |
| AE-12 | Findings, evidence and confidence/limitations | P11 | NOT STARTED | - |
| AE-13 | Repository history and evolution within agreed scope | P6 (acquisition), P11 | NOT STARTED | - |
| AE-14 | Search within agreed scope | P10 (scope: SI-11) | NOT STARTED | - |
| AE-15 | Metrics and summaries within agreed scope | P7, P8, P9, P11 | NOT STARTED | - |
| AE-16 | Graph projection, persistence, querying, repair and lifecycle (status model: ADR-0004) | P8 | NOT STARTED | - |
| AE-17 | Controlled test repositories and analysis evaluation | P7 onward, P13 | NOT STARTED | - |

## B. AI subsystem (addendum section 3)

| ID | Capability | Phase(s) | Status | Acceptance evidence |
|---|---|---|---|---|
| AI-01 | Provider abstraction and configurable model selection | P12 | NOT STARTED | - |
| AI-02 | Provider integration and failure handling (429, timeout, malformed response) | P12 | NOT STARTED | - |
| AI-03 | Retrieval from authorized persisted repository analysis | P12 | NOT STARTED | - |
| AI-04 | Symbol and source-code retrieval | P12 (snippet-based, ADR-0003) | NOT STARTED | - |
| AI-05 | Graph retrieval where relevant | P12 | NOT STARTED | - |
| AI-06 | Retrieval of analysis results, dependencies, findings and architectural evidence | P12 | NOT STARTED | - |
| AI-07 | Historical retrieval where appropriate and specified | P12 | NOT STARTED | - |
| AI-08 | Evidence selection and context construction | P12 | NOT STARTED | - |
| AI-09 | Context/token budget management | P12 | NOT STARTED | - |
| AI-10 | Prompt construction and instruction/data separation | P12 | NOT STARTED | - |
| AI-11 | Grounding and reference validation | P12 | NOT STARTED | - |
| AI-12 | Response validation | P12 | NOT STARTED | - |
| AI-13 | Conversation persistence and management | P4 (schema), P12 | NOT STARTED | - |
| AI-14 | Repository and user isolation | P12, P13 | NOT STARTED | - |
| AI-15 | Prompt-injection protection | P12, P13 | NOT STARTED | - |
| AI-16 | Usage, quota and cost controls | P4, P12 | NOT STARTED | - |
| AI-17 | Observability and privacy | P12, P13 | NOT STARTED | - |
| AI-18 | AI evaluation: curated set and repeatable procedure (retrieval, grounding, citations, hallucination, context limits, injection, isolation, failures, latency, cost) | P12, P13 | NOT STARTED | - |
| AI-19 | AI frontend: question submission, conversations, response presentation, reference navigation, loading/failure/limit states, honest uncertainty - using the real subsystem, not mocks | P12 | NOT STARTED | - |

## C. Search (addendum section 4)

The agreed scope must be traced, not extended. Open question: SI-11.

| ID | Capability | Phase(s) | Status | Acceptance evidence |
|---|---|---|---|---|
| SR-01 | Search over files, symbols, qualified names, findings, dependencies (agreed scope; narrowed by AM-01 to metadata and persisted snippets) | P10 | NOT STARTED | - |
| SR-02 | Search permission and analysis scoping; no cross-account leakage | P10, P13 | NOT STARTED | - |
| SR-03 | Search coverage/limitation messaging; pagination and empty/error states | P10 | NOT STARTED | - |

## D. Repository evolution (addendum section 4)

Commit-history display alone does not complete evolution requirements if broader ones are in scope. Open question: SI-09.

| ID | Capability | Phase(s) | Status | Acceptance evidence |
|---|---|---|---|---|
| EV-01 | Bounded Git history retrieval and recorded history scope | P6 | NOT STARTED | - |
| EV-02 | Commit metadata, changed files, change frequency, hotspots with defined metrics | P11 | NOT STARTED | - |
| EV-03 | Snapshot/run comparison and historical relationships (scope to confirm: SI-09) | P11 or DEFERRED | NOT STARTED | - |
| EV-04 | History coverage/truncation shown explicitly; no claim of exhaustive symbol-level history | P11 | NOT STARTED | - |
