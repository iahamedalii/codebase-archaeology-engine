# Requirements traceability

Source: PRD (`spec/01_PRD_...`) sections 7, 9, 12 and 16. Phase mapping is the builder's reading of Document 06 and is open to correction. Status vocabulary: `../CONVENTIONS.md`. A row is not done because a file or endpoint exists; it needs `VERIFIED` evidence (a `TE-nnn` entry) and, at the gate, the user's confirmation. Last updated: 2026-12-07 (Phase 0 and Phase 1 approved; Phase 2 implemented and deployed to Render and Cloudflare through the approved workflow; the post-deployment smoke test passed 9 of 13 checks, the 4 frontend failures are KI-16; the corrected smoke test is awaiting live verification; Phase 2 remains open and Phase 3 unauthorized).

## Approved decisions that change how requirements are read

Original requirement text is unchanged (`spec/`). Where a decision applies, read the requirement together with the amendment in `SPEC_AMENDMENTS.md`.

| Requirement | Amendment | Effect |
|---|---|---|
| FR-02, NFR-03 | AM-02 (ADR-0004) | Job lifecycle, core analysis status and graph-projection status are separate; degraded state defined |
| FR-04, FR-11, FR-13 | AM-01 (ADR-0003) | Capped snippets persisted, no whole files; search covers metadata and snippets; AI context from persisted analysis and snippets |
| FR-16, AC-17 | AM-03 (ADR-0005) | Anonymous full analysis deferred; registration required to analyze |
| FR-19 | IN PROGRESS | P4: quota ledger, atomic reservation, refunds and cap. P5: refunds applied at each job ending, per-account request rate, active-run and backlog limits, `GET /usage`; tests written, NOT RUN by the builder (TE-045, TE-047). Per-IP limits wait for KI-09 |
| FR-18, FR-20, NFR-06 | AM-04 (ADR-0006) | Retention, deletion cascade, disconnect keeps analyses |
| FR-01, FR-20 | AM-05 | Installation ownership validation mandatory |
| NFR-13 | AM-06, AM-10 | Topology is a target; Phase 2 hosting is Cloudflare (frontend) and Render Free (API, temporary); paid services need explicit approval (D-029) |
| NFR-10 | AM-08 | Windows 11 primary development platform |
| NFR-10, NFR-11 | AM-09 | ZIP delivery without `.git`; user owns Git; snapshot manifest verification |
| FR-12, NFR-14 | AM-07 | Design Constitution unchanged; compatible icon approach |

## Functional requirements

| ID | Requirement | Phase(s) | Verification approach / note | Status | Evidence |
|---|---|---|---|---|---|
| FR-01 | Repository submission and validation | P4, P6, P9 | API validation + SSRF tests (P6); form UX (P9) | NOT STARTED | - |
| FR-02 | Analysis job lifecycle | P4, P5, P9 | Job-state tests (P5); UI status (P9) [AM-02] | IN PROGRESS | P4: job, attempt and dispatch records. P5: lifecycle (claim, stages, retry, cancel, recovery, shutdown), status and cancel endpoints; manual smoke by the builder (TE-047), tests written, NOT RUN. No production handler until P6/P7; UI status is P9 P8: graph status kept apart from the job and core status; page shows it (TE-060). P9: job states, cancel and retry in the interface (TE-063) |
| FR-03 | Repository intelligence overview | P7, P8, P9 | Overview backed by computed data only | IN PROGRESS | P9: overview of stored data; awaiting verification (TE-063) |
| FR-04 | Repository structure exploration | P6, P9 | Inventory (P6); tree/detail UI (P9) [AM-01: excerpts only] | IN PROGRESS | P9: folder tree and file detail; awaiting verification (TE-063) |
| FR-05 | Symbol intelligence | P7, P8, P10 | Fixtures with expected symbols | IN PROGRESS | P7 part: extraction, storage, read endpoints and file view (TE-054); graph and search later |
| FR-06 | Dependency intelligence | P7, P8, P10, P11 | Edge fixtures; reverse deps; graph UI | IN PROGRESS | P7 part: extraction, storage, read endpoints and file view (TE-054); graph and search later P8: graph storage, neighbourhood and reverse-dependency API (TE-060); drawing in P10. |
| FR-07 | Circular dependency detection | P11 | Known-cycle and non-cycle repos | NOT STARTED | - |
| FR-08 | Potential unused-code analysis | P11 | False-positive fixtures | NOT STARTED | - |
| FR-09 | Architectural boundary analysis | P11 | Controlled repos with evidence | NOT STARTED | - |
| FR-10 | Repository evolution and history | P6, P11 | Bounded history retrieval (P6); analysis (P11); comparison scope SI-09 | NOT STARTED | - |
| FR-11 | Repository search | P10 | Scope of 'repository content' open: SI-11 [AM-01: metadata + snippets] | NOT STARTED | - |
| FR-12 | Architecture visualization | P10, P11 | Bounded graph + list alternative | NOT STARTED | - |
| FR-13 | Repository-scoped AI assistant | P12 | Evaluation set; injection tests [AM-01] | NOT STARTED | - |
| FR-14 | Authentication | P3 | Login/logout/expiry tests | USER-VERIFIED (2026-12-12, D-045) | ADR-0013; TE-043 (local and live, Google and GitHub) |
| FR-15 | Authorization and resource ownership | P3, P4, every phase, P13 | Cross-user tests per resource | IN PROGRESS | P3 part USER-VERIFIED (TE-043). P4 part: analysis ownership and cross-user denial; tests written, NOT RUN by the builder (TE-045) |
| FR-16 | Anonymous exploration | P3, P4, P6 | Policy undefined: SI-07 [AM-03: no anonymous analysis or preview, D-021] | DEFERRED (partial) | - |
| FR-17 | Registered user capabilities | P3, P6, P9, P12 | Per-feature authz tests | NOT STARTED | - |
| FR-18 | Saved analyses and analysis versions | P4, P8, P9 | Reopen does not re-run; comparison scope SI-09 [AM-02, AM-04] | IN PROGRESS | P4 part: runs are versioned and never overwritten; tests written, NOT RUN by the builder (TE-045) P9: saved results paged; reopening only reads; explicit re-analysis (TE-063) |
| FR-19 | Quotas and abuse controls | P4, P5, P6, P12 | Concurrency tests; policy SI-07 [AM-03: 2 per rolling 24h default, configurable; accounting approved, D-022] | NOT STARTED | - |
| FR-20 | User settings and integrations | P3, P6 | Installation status/revocation tests [AM-04, AM-05] | NOT STARTED | - |
| FR-21 | Error, limitation and status communication | P1, P9, every phase | Error envelope; coverage/limitation display | IN PROGRESS | P1 part (error envelope, safe messages) VERIFIED in sandbox: TE-014, TE-015; limitation/coverage display still pending (P9) P9: coverage, limits and failure views (TE-063) |

## Non-functional requirements

| ID | Requirement | Phase(s) | Verification approach / note | Status | Evidence |
|---|---|---|---|---|---|
| NFR-01 | Modular maintainability | P1 onward | Module-boundary review each phase | IN PROGRESS | P1 part: module map + import-boundary test VERIFIED: TE-014 |
| NFR-02 | Integration consistency | Every phase gate | Vertical-slice integration checks | IN PROGRESS | P1 part: frontend client checked against the OpenAPI contract, VERIFIED: TE-014, TE-015, TE-017 |
| NFR-03 | Reliability and recovery | P5, P8, P13 | Crash/recovery/cancel tests [AM-02] | IN PROGRESS | P5: lost-worker recovery, fencing, lost-message redelivery, graceful release, cleanup retries; real-process tests written, NOT RUN (TE-047). Graph repair is P8 P8: graph outage, retry, sweeper rebuild and deletion tests (TE-060); real Neo4j pending. |
| NFR-04 | Reproducibility | P4, P6, P8 | Commit/engine/config recorded per run | IN PROGRESS | P4 part: commit, engine and configuration version recorded per run (schema); tests written, NOT RUN by the builder (TE-045) |
| NFR-05 | Security | Every phase, P13 | Security tests; secret scan | IN PROGRESS | P2 part: CORS exact-origin policy, forwarded headers untrusted by default, baseline security headers, secrets only in the GitHub Environment, secret scan extended to deploy hooks (TE-023, TE-025, TE-028); authn/authz, SSRF, injection and the rest pending P3: token verification, least-privilege database role, secret-key build guard and CSP USER-VERIFIED (TE-043).|
| NFR-06 | Privacy | P6, P8, P12, P13 | Policy decisions SI-05, SI-08 [AM-01, AM-04] | NOT STARTED | - |
| NFR-07 | Performance and resource management | P6, P7, P10, P13 | Configurable limits + resource tests | NOT STARTED | - |
| NFR-08 | Scalability within project scope | P1, P5 | Separate API/worker processes | IN PROGRESS | P1: API entry point and shared code. P5: separate worker process (`python -m app.workers`), local only (D-050); deployment decided at the P6 gate |
| NFR-09 | Observability | P1, P5, P13 | Structured logs, correlation IDs, health | IN PROGRESS | P1 part USER-VERIFIED. P2: health reports the deployed commit (confirmed live: `615e080e...`, TE-034); temporary forwarded-header diagnostic; smoke test (API and CORS checks pass live; frontend checks pending KI-16); worker visibility pending (P5) |
| NFR-10 | Compatibility and portability | P1, P2 | Env config, reproducible setup, no builder lock-in | IN PROGRESS | P1 part USER-VERIFIED on Windows 11 (D-035). P2: container is host-portable (`PORT`, `CAE_*`), deployment config separated from code; backend also verified on Python 3.13 (TE-021) |
| NFR-11 | Documentation | Every phase | Docs updated per phase | IN PROGRESS | P1 docs updated (README, MODULE_MAP, ADR-0007 to 0009, verification guide) |
| NFR-12 | Testing | Every phase, P13 | Test layers per Doc 07 | IN PROGRESS | 206 automated tests (174 backend, 32 frontend) pass in the sandbox: TE-021, TE-022, TE-029, TE-030, TE-038; the user's Windows run (before the correction) passed 145 backend with 1 platform skip and 32 frontend (TE-031); new layers: deployment-configuration guard tests with mutation checks, script end-to-end tests (TE-025, TE-026); other layers pending P3: backend (with PostgreSQL) and frontend suites and the PostgreSQL CI job passed on your machine and in CI (TE-043).|
| NFR-13 | Deployment | P2, P14 | Early deploy; release runbook | IN PROGRESS | P1 groundwork USER-VERIFIED (D-035). P2: manual approved pipeline, Render and Cloudflare configuration, runbook and rollback IMPLEMENTED. **Deployed 2026-12-07 (your reports): Render API and Cloudflare Worker published through the approved workflow** (TE-033 to TE-035); the API and CORS checks pass live; **the integrated 13-check verification is NOT yet passing**: 4 frontend checks failed on Cloudflare error 1010 (TE-036, KI-16); correction implemented and sandbox-verified only (TE-038); rollback rehearsal and proxy-chain procedure pending |
| NFR-14 | User experience consistency | P9, P10 | Design Constitution checklist | IN PROGRESS | P1 part: tokens implemented per ADR-0007 (TE-015); full checklist at P9/P10 |

## Product-level acceptance criteria (PRD section 12)

| ID | Criterion | Phase(s) | Status | Evidence |
|---|---|---|---|---|
| AC-01 | Submit and analyze supported public repositories within limits | P6, P7, P8 | NOT STARTED | - |
| AC-02 | Private repository analysis only via explicit GitHub App access | P6 | NOT STARTED | - |
| AC-03 | Acquisition, target resolution, processing, cleanup and job lifecycle verified | P5, P6 | NOT STARTED | - |
| AC-04 | Analysis results persisted and queryable | P8 | NOT STARTED | - |
| AC-05 | Reopening a saved analysis uses persisted results | P8, P9 | NOT STARTED | - |
| AC-06 | Language capabilities and limitations documented and validated | P7 | NOT STARTED | - |
| AC-07 | Overview and structure work on actual analyzed data | P9 | NOT STARTED | - |
| AC-08 | Symbol and dependency exploration for documented coverage | P8, P10 | NOT STARTED | - |
| AC-09 | Cycle detection validated on known cycle/non-cycle repositories | P11 | NOT STARTED | - |
| AC-10 | Potential-unused analysis shows evidence and limits, validated | P11 | NOT STARTED | - |
| AC-11 | Architecture inference evidence-based, qualified, validated | P11 | NOT STARTED | - |
| AC-12 | Historical analysis within documented limits, tested | P6, P11 | NOT STARTED | - |
| AC-13 | Search works on repository data and respects permissions | P10 | NOT STARTED | - |
| AC-14 | Graph visualization interactive and connected to persisted data | P10 | NOT STARTED | - |
| AC-15 | AI assistant grounded, permissioned, injection-protected, with evidence references | P12 | NOT STARTED | - |
| AC-16 | Authentication, authorization and cross-user protection verified | P3, P13 | IN PROGRESS | P3 part USER-VERIFIED (TE-043); the full criterion needs the P4+ resources and P13 |
| AC-17 | Anonymous and registered limits and capabilities enforced [read per AM-03: anonymous users cannot analyze; registered limits enforced] | P4, P5, P6, P13 | IN PROGRESS | P4 part: registered limits in the ledger; tests written, NOT RUN by the builder (TE-045) |
| AC-18 | Analysis versions, commit identity and configuration metadata preserved | P4, P8 | IN PROGRESS | P4 part: run identity, commit and configuration columns; tests written, NOT RUN by the builder (TE-045) |
| AC-19 | Relevant test levels implemented and executed; failures reported honestly | Every phase, P13 | NOT STARTED | - |
| AC-20 | Deployment operational for the defined target environment | P2, P14 | NOT STARTED | - |
| AC-21 | Documentation sufficient to run and maintain the project | Every phase, P14 | NOT STARTED | - |
| AC-22 | All phases passed gates and final user verification | P14 | NOT STARTED | - |

## Phase 6 (implemented, awaiting verification)
| Requirement | Where | Evidence |
|---|---|---|
| FR-01 submission, validation, target resolution | `repository_input.py`, `connections.py`, `git_client.py` | `test_inventory.py`, `test_git_client.py` |
| PRD s5, FR-15: GitHub App access, scoped and revocable | ADR-0016 | `test_github_connections.py`, `test_github_client.py` |
| Doc 03 s8, PRD s15.3: bounded acquisition, exclusions, cleanup, no execution | ADR-0017 | `test_acquisition.py`, `test_git_client.py` |
| Doc 05 s6: picker and submission | `features/repositories/` | `repositories.test.tsx` |
| Doc 06 s9 gate: real public, private, invalid repositories | | PHASE_6_VERIFICATION D (yours) |
