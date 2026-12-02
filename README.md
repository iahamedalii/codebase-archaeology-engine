# GitHub Codebase Archaeology Engine

> Repository name: `codebase-archaeology-engine`

A repository-intelligence application. Given a GitHub repository and a target revision, it will analyse structure, symbols, dependencies, cycles, potential unused code, inferred architecture boundaries and bounded Git history, persist the results per analysis run, and let a user explore them through search, a bounded dependency graph and a repository-scoped AI assistant that is grounded in the persisted analysis.

It is a portfolio and learning project. It is an exploration tool: it does not modify repositories, does not run repository code, and presents findings as evidence-backed candidates, not verdicts.

## Current status

**Phase 0 - repository and decision baseline (approved 2026-12-01). Phase 1 has not started.** This repository currently contains documentation, governance and tracking only. There is **no application code yet**; nothing here can be run except the Phase 0 verification script. See [`docs/09_Project_Status_and_Continuity.md`](docs/09_Project_Status_and_Continuity.md).

## Source of truth

The specification package lives in [`docs/spec/`](docs/spec/) and is an immutable baseline (checksummed in `docs/spec/SPEC_MANIFEST.sha256`):

| Document | Role |
|---|---|
| `01_PRD_...` | Product scope and requirements |
| `02_System_Architecture_...` | Architecture and technical design |
| `03_System_Flows_and_Workflows` | End-to-end behaviour, state, failure and recovery |
| `04_Data_API_and_Integration_Contracts` | Entities, API shape, integration contracts |
| `05_UI_UX_and_Design_Constitution` | Design rules and UX requirements |
| `06_Implementation_Roadmap_and_Acceptance_Gates` + `06_Roadmap_Audit_Addendum` | Phase sequence, gates, coverage tracking |
| `07_Quality_Security_Testing_Deployment_and_Setup_Guide` | Quality, security, setup, deployment |
| `08_AI_Builder_Master_Instructions` | Execution contract for the AI builder |

The living status file (Document 09) is [`docs/09_Project_Status_and_Continuity.md`](docs/09_Project_Status_and_Continuity.md).

## How progress is recorded

| What | Where |
|---|---|
| Phases, tasks, gates, status | [`docs/tracking/ROADMAP_TRACKER.md`](docs/tracking/ROADMAP_TRACKER.md) |
| Requirement-to-phase traceability (FR, NFR, product acceptance) | [`docs/tracking/REQUIREMENTS_TRACEABILITY.md`](docs/tracking/REQUIREMENTS_TRACEABILITY.md) |
| Analysis-engine and AI capability coverage | [`docs/tracking/CAPABILITY_COVERAGE.md`](docs/tracking/CAPABILITY_COVERAGE.md) |
| Spec conflicts, gaps, risks | [`docs/tracking/SPEC_ISSUES_REGISTER.md`](docs/tracking/SPEC_ISSUES_REGISTER.md) |
| Decisions (made and pending) | [`docs/DECISION_LOG.md`](docs/DECISION_LOG.md), [`docs/adr/`](docs/adr/) |
| How decisions change the spec | [`docs/tracking/SPEC_AMENDMENTS.md`](docs/tracking/SPEC_AMENDMENTS.md) |
| Tests actually run, with results | [`docs/tracking/TEST_EVIDENCE.md`](docs/tracking/TEST_EVIDENCE.md) |
| Known defects | [`docs/tracking/KNOWN_ISSUES.md`](docs/tracking/KNOWN_ISSUES.md) |
| Per-phase reports | [`docs/tracking/phase-reports/`](docs/tracking/phase-reports/) |
| Conventions | [`docs/CONVENTIONS.md`](docs/CONVENTIONS.md) |

## Scope in one paragraph

Modular monolith (Flask API + separate RQ worker), React/TypeScript/Vite frontend, PostgreSQL as the authoritative store, Neo4j as a rebuildable graph projection, Redis for queue/coordination, Supabase Auth for identity, a GitHub App for scoped repository access, and an xAI-backed assistant behind a provider abstraction. Initial languages: Python, JavaScript, TypeScript, Java, C++. Out of scope unless approved: security scanning as a product, running repository code, refactoring or code generation, microservices/Kubernetes, billing.

## Working with this repository

You (the owner) manage Git and GitHub. The AI builder delivers a complete project ZIP at the end of each phase (no `.git`, no secrets, with `SNAPSHOT_MANIFEST.sha256`); you update your folder, review, commit and push. At the start of each phase you provide the latest snapshot (`python scripts/snapshot.py make`). Details: [`docs/adr/0002-workspace-persistence-and-delivery.md`](docs/adr/0002-workspace-persistence-and-delivery.md) and [`docs/setup/LOCAL_ENVIRONMENT_PLAN.md`](docs/setup/LOCAL_ENVIRONMENT_PLAN.md).

## Verify Phase 0

Requires Python 3.9+ (standard library only):

```bash
python3 scripts/verify_phase0.py      # on Windows: python scripts\verify_phase0.py
```

## License

No license has been chosen, by decision (D-006). Until one is added, all rights are reserved.
