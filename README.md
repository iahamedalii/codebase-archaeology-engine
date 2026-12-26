# GitHub Codebase Archaeology Engine

> Repository name: `codebase-archaeology-engine`

A repository-intelligence application. Given a GitHub repository and a target revision, it will analyse structure, symbols, dependencies, cycles, potential unused code, inferred architecture boundaries and bounded Git history, persist the results per analysis run, and let a user explore them through search, a bounded dependency graph and a repository-scoped AI assistant that is grounded in the persisted analysis.

It is a portfolio and learning project. It is an exploration tool: it does not modify repositories, does not run repository code, and presents findings as evidence-backed candidates, not verdicts.

## Current status

**Phases 0 to 6 are approved; Phase 7 (analysis engine) with the 7.5 update is implemented and awaiting verification.** Locally, a repository can be submitted by address or picked from a connected GitHub account; its commit is copied temporarily, listed and parsed, and you can browse each file's declarations and where its imports point, and read configuration and documentation files ([language support](docs/LANGUAGE_SUPPORT.md): C and C++ are partial). No graph, search, findings or AI yet. Submission is switched off in production because no worker is hosted.

**Phases 0 to 4:** The application has a deployed skeleton, Google and GitHub sign-in through Supabase Auth, server-side token verification, `GET /api/v1/users/me` and an account page, and the PostgreSQL model for repositories, analyses, jobs and an analysis quota. Phase 5 adds the job lifecycle: a Redis queue, a separate background worker, retries, cancellation, crash recovery and the endpoints to follow a job. **Nothing analyses a repository yet, nothing runs in production beyond the API, and starting an analysis is switched off outside local development.** Signing in does not grant access to any repository. See the [Phase 5 report](docs/tracking/phase-reports/PHASE_5_REPORT.md), [how to verify it](docs/setup/PHASE_5_VERIFICATION.md) and the [roadmap tracker](docs/tracking/ROADMAP_TRACKER.md).

Provider setup: [`docs/setup/PHASE_3_SETUP.md`](docs/setup/PHASE_3_SETUP.md).

**Hosting honesty.** The deployed API runs on Render's free plan as *temporary* demo-tier hosting: it sleeps when idle and the first request after a quiet period takes about a minute. That is acceptable for early testing and is not production-grade hosting. The reassessment gate, costs and limits are in [ADR-0010](docs/adr/0010-hosting-and-deployment-topology.md). Nothing paid is enabled without the owner's explicit approval (D-029).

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

## Quick start (Windows 11 PowerShell, macOS or Linux)

Requirements: Python 3.12 or 3.13, Node.js 22.13+ (or 24+), npm, Git, and Docker for the local database (without it the account features are off and database tests are skipped).

```powershell
python scripts/dev.py doctor     # checks your tool versions
python scripts/dev.py setup      # creates .venv, installs backend and frontend dependencies from the locks
python scripts/dev.py db         # local PostgreSQL (needs Docker Desktop)
python scripts/dev.py migrate    # create or update the tables
python scripts/dev.py redis      # local Redis (needs Docker Desktop)
python scripts/dev.py worker     # background worker (needs db and redis)
python scripts/dev.py rehearse   # development only: submit a rehearsal job and watch it run
python scripts/dev.py api        # terminal 1: API on http://127.0.0.1:5000
python scripts/dev.py web        # terminal 2: frontend on http://127.0.0.1:5173
```

Open <http://127.0.0.1:5173> and choose "System status". The Vite dev server forwards `/api` to the Flask API, so the browser sees one origin and no CORS setup is needed locally. (Deployed, the browser calls the API directly and the API allows the frontend's exact origin; see [ADR-0011](docs/adr/0011-cross-origin-access-and-client-identity.md).) On macOS/Linux use `python3` instead of `python` if `python` is not found.

Run every check (lint, format, types, tests, production build) for both halves:

```powershell
python scripts/dev.py check
```

Optional configuration: copy `.env.example` to `.env` (backend) and `frontend/.env.example` to `frontend/.env`. Both files are git-ignored; every value has a safe default.

Optional container check of the API image (needs Docker Desktop running): `docker compose up --build`, then open <http://127.0.0.1:8000/api/v1/health>. Stop with `Ctrl+C` then `docker compose down`.

Step-by-step verification with expected output: [`docs/setup/PHASE_1_VERIFICATION.md`](docs/setup/PHASE_1_VERIFICATION.md). Where the code lives: [`docs/MODULE_MAP.md`](docs/MODULE_MAP.md).

## Deploying

Deployment is manual and approved: GitHub Actions, workflow **Deploy**, branch `main`, `production` environment. Setup, first deployment, verification, the proxy-chain procedure, rollback and troubleshooting are in [`docs/setup/DEPLOYMENT.md`](docs/setup/DEPLOYMENT.md); what to verify for Phase 2 is in [`docs/setup/PHASE_2_VERIFICATION.md`](docs/setup/PHASE_2_VERIFICATION.md). Check a deployment with:

```powershell
python scripts/smoke_test.py --api-origin https://<your-api>.onrender.com --web-origin https://codeatlas.<subdomain>.workers.dev
```

## Verify the documentation baseline

```powershell
python scripts/verify_phase0.py   # specification checksums, links, decision cross-references, scope guard
python scripts/snapshot.py verify # compare this folder with SNAPSHOT_MANIFEST.sha256 (only meaningful in an unmodified snapshot)
```

## License

No license has been chosen, by decision (D-006). Until one is added, all rights are reserved.
