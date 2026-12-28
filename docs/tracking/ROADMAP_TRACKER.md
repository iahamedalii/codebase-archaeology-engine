# Roadmap tracker

Source: `spec/06_Implementation_Roadmap_and_Acceptance_Gates.md` and `spec/06_Roadmap_Audit_Addendum.md`. Status vocabulary: `../CONVENTIONS.md`. Last updated: 2026-12-28 (Phase 8 approved, Phase 9 authorized).

**Current phase: 9 (core workspace UI), implemented 2026-12-28, awaiting your verification.** Phases 0 to 8 are approved.

| Phase | Name | Status |
|---|---|---|
| 0 | Repository and decision baseline | APPROVED (2026-12-01) |
| 1 | Local skeleton and reproducibility | APPROVED (2026-12-04, D-035) |
| 2 | Early deployment and CI/CD groundwork | APPROVED (2026-12-10, D-041) |
| 3 | Authentication and account boundary | APPROVED (2026-12-12, D-045) |
| 4 | PostgreSQL data foundations | APPROVED (2026-12-15, D-049) |
| 5 | Background jobs and worker lifecycle | APPROVED (2026-12-22, D-057) |
| 6 | Repository acquisition | APPROVED (2026-12-24, D-059) |
| 7 | Analysis engine foundations (with 7.5) | APPROVED (2026-12-27, D-062) |
| 8 | Persisted analysis and graph projection | APPROVED |
| 9 | Core workspace UI | AWAITING VERIFICATION |
| 10 | Graph, search and navigation | NOT STARTED |
| 11 | Findings, architecture and history | NOT STARTED |
| 12 | AI assistant | NOT STARTED |
| 13 | QA and security hardening | NOT STARTED |
| 14 | Release, deployment and portfolio | NOT STARTED |

Phase-order interpretation notes (not changes): see SI-04 (Phase 3 needs a minimal DB baseline) and SI-19 (where dependency graph, reverse dependencies and history are split across phases).

---

## Phase 0 - Repository and decision baseline

**Scope (Doc 06 s3):** confirm repository name, license, README scaffold; commit the specification and status file; folder structure, ADR template, progress/decision log, issue/task conventions; confirm languages and scope; confirm providers after pricing/limit verification.
**Gate:** the user can identify the source of truth, project scope, how phase progress is recorded and what is not in scope.

| Task | Description | Status | Evidence / blocker |
|---|---|---|---|
| P0-T01 | Read and cross-reference all ten spec documents; record conflicts, gaps and risks | USER-VERIFIED | `SPEC_ISSUES_REGISTER.md` (20 entries; 12 decided/resolved/narrowed, the rest open or deferred and documented) |
| P0-T02 | Verify the builder's actual workspace capabilities | VERIFIED | TE-001; `../setup/WORKSPACE_CAPABILITIES.md` |
| P0-T03 | Repository skeleton, ignore/attributes/editorconfig files, README, docs index, AGENTS.md | VERIFIED | TE-002, TE-008 |
| P0-T04 | Spec baseline with SHA-256 manifest | VERIFIED | TE-002, TE-003, TE-008 |
| P0-T05 | ADR template, ADR-0001 to ADR-0006 | USER-VERIFIED | ADR-0001, ADR-0002 (wording), ADR-0005 approved (D-018, D-024, D-022); ADR-0003, 0004, 0006 record approved decisions |
| P0-T06 | Decision log and conventions | USER-VERIFIED | `../DECISION_LOG.md` (D-001..D-021), `../CONVENTIONS.md` |
| P0-T07 | Tracking set: tracker, traceability, capability coverage, known issues, test evidence | VERIFIED | Requirement-ID completeness checked by script (TE-008) |
| P0-T08 | Environment/provider checklist with pricing and limit verification | IMPLEMENTED (partial) | Render, Aura, Redis verified; Supabase, Vercel, Actions, xAI `DEFERRED` per SI-16 |
| P0-T09 | Issue and PR templates | IMPLEMENTED | `.github/` (usable once you push; no builder action needed) |
| P0-T10 | Phase 0 verification script and recorded runs | VERIFIED | TE-002, TE-003, TE-008 |
| P0-T11 | Confirm languages and scope boundaries | USER-VERIFIED | D-004 reaffirmed 2026-12-01 |
| P0-T12 | Confirm repository name, license, providers/cost posture | USER-VERIFIED | D-005, D-006, D-015, D-016 |
| P0-T13 | Final complete ZIP without `.git`, checksum, extraction and verification | VERIFIED | TE-009, TE-010, TE-012 (approved ZIP); delivery verification report |
| P0-T14 | Phase 0 report | USER-VERIFIED | `phase-reports/PHASE_0_REPORT.md` |
| P0-T15 | Incorporate approved decisions: ADR-0003..0006, amendments, decision log, SI states, traceability | USER-VERIFIED | TE-008 checks cross-references |
| P0-T16 | Audit Git attribution (read-only) | N/A - superseded | D-019, D-020; TE-005 kept as historical evidence |
| P0-T17 | Dry-run the attribution-correction procedure | N/A - superseded | D-019, D-020; TE-006 kept as historical evidence |
| P0-T18 | Present ADR-0001 and ADR-0002 in full for review | USER-VERIFIED | Done; ADR-0001 approved (D-018) |
| P0-T19 | Evaluate Phase 0 against its acceptance criteria | USER-VERIFIED | Phase 0 report, "Phase 0 gate evaluation" |
| P0-T20 | Adopt the ZIP-based workflow: rewrite ADR-0002, conventions, AGENTS.md, status file, environment plan; AM-09 | USER-VERIFIED | D-019, D-020 |
| P0-T21 | Snapshot tooling (`scripts/snapshot.py`: make, verify, changes) | VERIFIED | TE-009 |
| P0-T22 | Compare ADR-0005 with the user's proposed quota policy; show differences; finalize only after user approval | USER-VERIFIED | P-016 approved (D-022); ADR-0005 accepted |

**Phase 0 contains no application code.** Verification is by `scripts/verify_phase0.py` and by the user's review.

---

## Phase 1 - Local skeleton and reproducibility
**Scope:** React/TypeScript/Vite/Tailwind skeleton with routing and design tokens; Flask application factory, config, `/api/v1`, health vs readiness, structured logging, error envelope; lint/format/type-check/test runners; `.env.example`; Docker/Compose groundwork; CI smoke workflow; README setup.
**Gate:** a clean clone installs and runs from the documented steps; basic tests and lint pass; the user verifies locally.
**Approved decisions to honor:** D-007 Windows-compatible scripts only (no bash-only tooling); D-017/SI-03 icon approach recorded in an ADR; Docker verified with the user before Compose is relied on; delivered ZIPs exclude `.git` and secrets (D-019); Python 3.9+ is needed on your machine for `scripts/snapshot.py`; you provide the latest snapshot at phase start.
**Needs from the user:** P-005 (OS, Docker). **Watch:** SI-03 (shadcn/ui vs the no-Lucide rule), SI-17.

**Status (2026-12-03): IMPLEMENTED.** Task rows:

| Task | Status | Evidence / note |
|---|---|---|
| Flask application factory, `Settings`, `/api/v1`, health vs readiness, error envelope, correlation IDs, JSON/console logging | VERIFIED (sandbox) | TE-014, TE-017; Windows NOT RUN |
| React + TS + Vite + Tailwind, routing, tokens, live status page, API client | VERIFIED (sandbox) | TE-015, TE-017; browser rendering NOT RUN |
| Lint, format, type-check, test runners; `scripts/dev.py` (no bash) | VERIFIED (sandbox) | TE-014, TE-015, TE-016; Windows NOT RUN |
| `.env.example` (placeholders only), `frontend/.env.example` | IMPLEMENTED | secret scan clean (TE-020) |
| Dockerfile, `compose.yaml`, `.dockerignore` | IMPLEMENTED | Docker NOT RUN (TE-018) |
| CI smoke workflow | IMPLEMENTED | YAML and actionlint clean; execution NOT RUN (TE-019) |
| README setup steps, module map, ADR-0007 to ADR-0009 | IMPLEMENTED | `MODULE_MAP.md`, `setup/PHASE_1_VERIFICATION.md` |
| User verification on Windows 11 | NOT RUN | steps in `setup/PHASE_1_VERIFICATION.md` |


## Phase 2 - Early deployment and CI/CD
**Scope:** deploy minimal frontend + API; environments/secrets; CI for lint/type/test/build; manual deploy trigger.
**Gate:** deployed frontend/API reachable, config safe, deployment documented, CI runs on changes; alternatives recorded and approved if a provider cannot meet a requirement.
**Approved decisions to honor:** D-029 (no paid service or usage-based billing without explicit approval; supersedes the cost posture of D-015), D-030 to D-034, D-035 (project purpose and standards); deploy frontend and API only; no auth, database, queue, graph, AI or analysis.
**Needs from the user:** free Cloudflare and Render accounts (no card), the GitHub `production` environment and three secrets (guided in `setup/DEPLOYMENT.md`). **Watch:** SI-13, SI-16.

**Status: APPROVED 2026-12-10 (D-041).** The live smoke test passed 13/13 on `80f59b6` (TE-040); the rows below that read "pending" are the history as of 2026-12-07 and are closed by TE-040, except the rollback rehearsal. History: Plan and decisions approved 2026-12-05 (D-029 to D-034, ADR-0010 to ADR-0012). The approved Deploy workflow ran on 2026-12-07 and both deployments succeeded, but its integrated smoke test passed only 9 of 13 checks: the four frontend checks failed because Cloudflare rejected the script's default client identity (TE-036, KI-16). The correction exists in the working tree, verified in the sandbox only (TE-038); it must pass all 13 checks live before Phase 2 can be submitted. Task rows:

| Task | Status | Evidence / note |
|---|---|---|
| Hosting reassessment: Render, Vercel, Cloudflare Pages vs Workers, Fly.io, Cloud Run, VPS; costs and limits | VERIFIED (provider docs read) | ADR-0010; `setup/PROVIDER_CHECKLIST.md` |
| API: exact-origin CORS (`app/api/cors.py`), startup validation, preflight, `Vary: Origin`, no credentials | VERIFIED (sandbox) | TE-021, TE-023; 16 CORS tests |
| API: `CAE_TRUSTED_PROXY_COUNT` (default 0) with `ProxyFix`; temporary forwarded-header diagnostic; probe and analyzer scripts | VERIFIED (sandbox); **procedure NOT RUN on the real deployment** | TE-021, TE-026; ADR-0011 status NOT ESTABLISHED |
| API: `/api/v1/health` reports the build `commit`; OpenAPI and frontend types updated | VERIFIED (sandbox) | TE-021, TE-022 |
| Container: `gunicorn.conf.py` binds `$PORT`, maps `RENDER_GIT_COMMIT`; fail-fast on bad config; control socket disabled so the non-root user needs no home directory | VERIFIED with real gunicorn as an unprivileged user (sandbox); Docker run by you found the control-socket error, fixed 2026-12-06 (D-038, KI-14); **rebuild to be re-run by you** | TE-023, TE-029 |
| Frontend: demo-tier notice, wake-up explanation, 90 s status timeout, Build line | VERIFIED (sandbox, jsdom); live: the site loads in a browser and shows `CAE API - Alive` (your report); notice and Build line not yet confirmed by you | TE-022, TE-037 |
| Frontend: Workers Static Assets config, `_headers`, Wrangler pinned and locked | VERIFIED in Cloudflare's local runtime; **DEPLOYED 2026-12-07** (Worker `codeatlas`, 3 assets uploaded, version `f6921c85-...`); live headers confirmed by `curl` (your report) | TE-024, TE-035, TE-037 |
| `render.yaml` (free, Singapore, auto-deploy off, no secrets) | VERIFIED by guard tests; **DEPLOYED**: Render built and ran the service from it (your report); Render's own validation not separately inspected | TE-025, TE-034 |
| `deploy.yml` manual pipeline with approval gate; `ci.yml` extended (reusable, container, deployment-config) | `actionlint` clean, guard and mutation tests; **EXECUTED (your reports):** CI green on the push after the nine-file correction; Deploy workflow reached the `production` approval, was approved, deployed Render and Cloudflare; its final smoke step failed (KI-16) | TE-025, TE-027, TE-033, TE-034, TE-036 |
| `scripts/smoke_test.py` | Local end-to-end VERIFIED (TE-026, TE-030); **live: 9 of 13 checks pass, 4 frontend checks FAILED on Cloudflare error 1010 (TE-036)**; User-Agent correction implemented and sandbox-verified (TE-038), **live 13-check pass NOT YET OBTAINED** | TE-026, TE-030, TE-036, TE-038, KI-15, KI-16 |
| Runbook, rollback, verification guide, ADR-0010 to ADR-0012, provider checklist, README, module map | IMPLEMENTED | `setup/DEPLOYMENT.md`, `setup/PHASE_2_VERIFICATION.md` |
| Phase 1 approval and Windows/Docker/CI verification | USER-VERIFIED | D-035 |
| First real deployment and approval gate | **DONE (your reports)**: Render and Cloudflare deployed through the approved workflow | TE-034, TE-035 |
| Corrected integrated smoke test, all 13 checks | **PENDING (yours)**: run the corrected script against the live site | `setup/PHASE_2_VERIFICATION.md` E |
| Rollback rehearsal | **NOT RUN (yours)**, recommended | `setup/PHASE_2_VERIFICATION.md` F |

## Phase 3 - Authentication and account boundary
**Scope:** Supabase Auth (Google + GitHub login), API token validation, local account mapping, `/users/me`, authorization helpers, login/logout UI.
**Gate:** login/logout, expired/invalid token handling, cross-user tests, protected routes; GitHub login not presented as private-repo authorization.
**Approved decisions to honor:** D-012/ADR-0005 sign-in required before any analysis feature; D-021 no anonymous analysis or preview; consider sign-up abuse protection; settle whether account deletion also deletes the Supabase identity (ADR-0006).
**Needs from the user:** Supabase project and OAuth provider setup (`setup/PHASE_3_SETUP.md`). **Decision:** P-007 approved (D-042).

| Task | Status | Evidence / note |
|---|---|---|
| Token verification (JWKS, asymmetric only) and `/api/v1/users/me` | USER-VERIFIED | ADR-0013; TE-043 |
| SQLAlchemy, Alembic `0001`, `app.users`, runtime role script | USER-VERIFIED | migrated locally and on Supabase by the Deploy workflow (TE-043) |
| Ownership rule, suspension | USER-VERIFIED | suspension checked locally (TE-043) |
| Sign-in, callback, account page, protected route, sign-out | USER-VERIFIED | local and live browser (TE-043) |
| CSP and secret-key build guard | USER-VERIFIED | zero CSP errors on `/`, `/status`, `/account` (TE-043) |
| Deploy/CI changes (migration step, PostgreSQL job), smoke test 13 -> 16 checks | USER-VERIFIED | CI and Deploy green; smoke test 16/16 (TE-043) |
| Provider setup and live verification | DONE (yours) | TE-043 |
| Sign-up abuse protection | Considered | OAuth only, email provider off; further limits with Phase 5 |

**Status: APPROVED 2026-12-12 (D-045).** P-019 decided (D-046): account deletion will remove the Supabase identity too; not built yet.

## Phase 4 - PostgreSQL data foundations
**Scope:** SQLAlchemy models, Alembic, account/source/analysis/job skeleton, quota and dispatch intent, constraints/indexes, test DB.
**Gate:** migrations from clean DB and forward upgrade verified; constraints and ownership queries tested.
**Approved decisions to honor:** ADR-0003 `source_snippets`; ADR-0004 core and graph status fields; ADR-0005 `usage_events` ledger, idempotency keys, tier-keyed quota config (accounting rules approved, D-022); ADR-0006 cleanup/tombstone tables and cascading deletes.
**Decisions:** all made (D-011, D-012, D-021, D-022, D-046); none pending for this phase.
| Item | Status | Evidence |
|---|---|---|
| Models and migration `0002` (11 new tables, `users` widened) | IMPLEMENTED; upgrade, drift check, downgrade and upgrade-from-`0001` run by the builder on PostgreSQL 16 | TE-045 |
| Quota ledger, atomic reservation, refunds | IMPLEMENTED; tests NOT RUN | TE-045 |
| Submit, retry, read and deletion-request use cases; cross-user denial | IMPLEMENTED; tests NOT RUN | TE-045 |
| Runtime-role grants | IMPLEMENTED; tests NOT RUN | TE-045 |
| Your tests, local migration, CI, deploy | TO DO (yours) | `setup/PHASE_4_VERIFICATION.md` |

**Status: AWAITING VERIFICATION.** Authorized 2026-12-13 (D-047).

## Phase 5 - Background jobs and worker lifecycle
**Status: implemented (2026-12-17), awaiting your verification.** Plan and decisions: D-049 to D-056, ADR-0015, AM-12. Report: `phase-reports/PHASE_5_REPORT.md`. Guide: `setup/PHASE_5_VERIFICATION.md`.
**Scope:** Redis/RQ, separate worker, durable job state, outbox/dispatch recovery, idempotent claim, status endpoint, cancel/retry/timeout/graceful shutdown.
**Gate:** job queued/claimed/completed/failed/cancelled/duplicate-delivered/worker-crashed/recovered; user runs API and worker separately.

| Item | State |
|---|---|
| Migration `0003` (`jobs.not_before`, API and `cae_worker` grants) | Implemented; applied and rolled back on PostgreSQL 16 by the builder |
| Lifecycle (claim, stages, heartbeat, finish, retry with backoff, release, recover, orphan cancel) | Implemented; manual smoke passed; tests written, **NOT RUN** |
| Dispatch (outbox publish, stale redelivery), RQ transport (JSON), Redis rate limiter | Implemented; tests written, NOT RUN |
| Worker process (`python -m app.workers`), supervisor, graceful stop, Windows `SimpleWorker` | Implemented; Linux smoke passed; Windows NOT RUN |
| Cleanup executor (Postgres, Redis, workspace; Neo4j waits for Phase 8) | Implemented; tests written, NOT RUN |
| Endpoints (jobs, cancel, analyses, retry, delete, usage), OpenAPI 0.2.0 | Implemented; contract test updated, NOT RUN |
| Frontend client, parsers, polling logic and hook (no pages) | Implemented; typecheck, lint, build pass; tests NOT RUN |
| Compose `redis` and `worker`, `dev.py worker/redis/rehearse`, CI Redis service | Implemented; Docker and CI NOT RUN |
| Hosted worker and Redis | **Deferred to Phase 6 gate (D-050)** |
**Open:** KI-27 to KI-34; proxy chain before Phase 6 submission (D-053).

## Phase 6 - Repository acquisition
**Status: APPROVED 2026-12-24 (D-059, TE-052).** Report: `phase-reports/PHASE_6_REPORT.md`.
**Scope:** public URL acquisition, GitHub App install flow and repository picker, revision resolution, bounded clone/history, temp workspace, inventory/exclusions, submodule/LFS detection, SSRF defenses, cleanup.
**Gate:** controlled public/private/invalid repositories tested; commit recorded; exclusions and cleanup verified; no repository code executed.
**Approved decisions to honor:** D-014/AM-05 installation ownership validation is mandatory (ADR at phase start); ADR-0006 clone cleanup and disconnect behavior; privacy notice before private repositories go live.
**Decisions:** P-010, P-011, P-013 (SI-05, SI-08, SI-12). **Needs from the user:** GitHub App creation (guided).

## Phase 7 - Analysis engine foundations
**Status: APPROVED 2026-12-27 (D-062, TE-055, TE-058).** Report: `phase-reports/PHASE_7_REPORT.md`; verification: `../setup/PHASE_7_VERIFICATION.md`.
**Scope:** parser verification (Tree-sitter candidate), adapters for the five languages, shared IR, file/module/symbol/import extraction, parse-error and coverage handling, fixtures.
**Gate:** fixtures for symbols/imports/errors/unsupported syntax/coverage pass; support levels documented honestly.
**Approved decisions to honor:** ADR-0003 snippet selection rules and secret redaction are defined here; they cannot be added later without re-analysis.

## Phase 7.5 - C, Shell, document excerpts (D-061)
**Status: APPROVED 2026-12-27 (D-062, TE-058).** Report: `phase-reports/PHASE_7_5_REPORT.md`; verification: `../setup/PHASE_7_5_VERIFICATION.md`. Phases 7 and 7.5 are approved and deployed together.

## Phase 8 - Persisted analysis and graph projection
**Scope:** persist results in PostgreSQL; Neo4j constraints and analysis-scoped projection; projection state, idempotent writes, validation, repair, deletion; bounded graph API.
**Gate:** projection validates, retry does not duplicate, graph failure preserves PostgreSQL results, rebuild works, deletion removes projection.
**Approved decisions to honor:** ADR-0004 status model and repair; ADR-0006 Neo4j namespace cleanup; D-016 graph budgets and capacity handling.
**Needs from the user:** Neo4j instance (Aura or local) - this sandbox cannot run Neo4j (SI-17). **Watch:** SI-14, SI-05.
**Status: IMPLEMENTED 2026-12-27, awaiting your verification** (D-063, ADR-0019, TE-060). Report: `phase-reports/PHASE_8_REPORT.md`.

| Gate item | Evidence | State |
|---|---|---|
| Projection validates | `test_graph_jobs.py` | Passed, including real Neo4j (TE-061) |
| A retry does not duplicate | `test_graph_jobs.py`, `test_graph_store_contract.py` | Passed, including real Neo4j (TE-061) |
| A graph failure keeps PostgreSQL results | unreachable-server test (real adapter), worker smoke run | Passed |
| The graph can be rebuilt | sweeper tests | Passed, including real Neo4j (TE-061) |
| Deleting a run removes its projection | deletion tests | Passed, including real Neo4j (TE-061) |
| Bounded graph API | `test_api_graph.py` | Passed, including real Neo4j (TE-061) |

**Status: APPROVED 2026-12-28 (D-064, TE-061).**

## Phase 9 - Core workspace UI

Scope: Document 06 s12. Decisions: D-065, ADR-0020. Report: `phase-reports/PHASE_9_REPORT.md`.

| Gate item | Evidence | State |
|---|---|---|
| Desktop and responsive layouts work | Screenshots at 1440, 768, 390 px (TE-063) | Builder: passed. Yours: pending |
| Reopening a result is persisted | `workspace.test.tsx` "only reads" | Passed |
| Interface status matches the API | `workspace.test.tsx` state table and views | Passed |
| You verify | `setup/PHASE_9_VERIFICATION.md` | Pending |

## Phase 10 - Graph, search and navigation
**Scope:** graph library evaluation, bounded initial graph and expansion, filters, side panel, cross-navigation, search endpoint and safety.
**Gate:** bounded graph, accessible list alternative, working filters/navigation, recorded performance tests.
**Approved decisions to honor:** SI-11 narrowed: search covers metadata and persisted snippets; confirm at design.

## Phase 11 - Findings, architecture and history
**Scope:** cycle detection, potential-unused candidates, architecture grouping/boundaries, bounded history/evolution, metrics, finding reports.
**Gate:** controlled repositories validate expected findings; dynamic/framework limitations documented; findings never presented as definitive.
**Decisions:** P-012 (SI-09, SI-10).

## Phase 12 - AI assistant
**Scope:** provider abstraction, model decision gate and ADR, retrieval/context assembly, conversations, quotas/usage, citations, injection defenses, evaluation set, AI frontend (audit addendum s3).
**Gate:** analysis-scoped, bounded, reference-validated, cost-metered, injection-tested, no arbitrary tools; model decision benchmarked and documented.
**Approved decisions to honor:** ADR-0003 AI context from persisted analysis and snippets, with secret filtering before provider calls; privacy and provider-sharing disclosure.
**Needs from the user:** xAI account/key (guided). Pricing/model facts to be verified then.

## Phase 13 - QA and security hardening
**Scope:** full test matrix, resource/performance, security, dependency scanning, accessibility, recovery/deletion tests, monitoring/health, environment hardening.
**Gate:** no known critical blocker; issues have severity and disposition; user verifies the final test/deployment report.
**Approved decisions to honor:** Test lists in ADR-0003 to ADR-0006 (caps, redaction, cascade deletion, quota concurrency, degraded graph).

## Phase 14 - Release, deployment and portfolio
**Scope:** production-ish topology, CI/CD, migrations, rollback/recovery runbook, smoke tests, genuine screenshots/recordings only, cost and provider review, complete repository archive.
**Gate:** safe demonstration, complete docs, honest evidence and limitations, user approves release.
**Approved decisions to honor:** D-015 cost and provider review; no paid resource without approval.
