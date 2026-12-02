# Decision log

Authority: decisions here are hierarchy level 1 (Document 08 section 2). They refine, narrow, defer or complete the specification without editing it; the section-by-section mapping is in `tracking/SPEC_AMENDMENTS.md`.

Updated 2026-12-01 (Phase 0 approval). Numbering note: your 2026-12-01 message used P-003 to P-006 for some items; I record each decision by its content below. Your "P-006 remote repository" is D-008; my earlier "P-006 hosting cost" is answered by D-015.

## Decisions made by the user

| ID | Date | Decision | Source | Recorded in |
|---|---|---|---|---|
| D-001 | 2026-11-30 | The builder works autonomously inside an approved phase and stops at each phase end for explicit approval before the next phase. | Project Instructions s3; kickoff | AGENTS.md, CONVENTIONS |
| D-002 | 2026-11-30 | The ten-document package (01-09 plus the 06 audit addendum) is the authoritative source of truth. | Project Instructions s1 | ADR-0001 |
| D-003 | 2026-11-30 | One cumulative integrated repository, delivered as a single archive. | Project Instructions s4 | ADR-0002 |
| D-004 | 2026-11-30, reaffirmed 2026-12-01 | Scope, architecture and languages are the approved baseline: modular monolith + separate worker; Flask, React/TypeScript/Vite/Tailwind, PostgreSQL, Neo4j, Redis/RQ, Supabase Auth, GitHub App, xAI candidate; Python, JavaScript, TypeScript, Java, C++. This is a codebase-intelligence product, not a security scanner. No agreed capability may be removed, substantially simplified or replaced without approval. | Docs 01, 02, 08; user message 2026-12-01 | README |
| D-005 | 2026-12-01 | Repository name is `codebase-archaeology-engine`. | User message (P-001) | README |
| D-006 | 2026-12-01 | No license for now. No open-source license file is added. (All rights reserved by default.) | User message (P-002) | README |
| D-007 | 2026-12-01 | Development OS is Windows 11 with Docker installed. Docker is not assumed operational until verified; I guide verification when needed and say which steps are mine and which are yours. | User message (P-005) | setup/LOCAL_ENVIRONMENT_PLAN.md, AM-08 |
| D-008 | 2026-12-01 | The GitHub remote `codebase-archaeology-engine` exists, is intended to be public, and is uninitialized. The existing Phase 0 repository, files, commits and verification work are preserved; nothing is recreated or restarted. | User message ("P-006") | ADR-0002 |
| D-009 | 2026-12-01 | **SUPERSEDED by D-019 and D-020.** (Was: GitHub contribution attribution must be the user's own Git identity; no history rewrite or force-push without approval.) | User message | ADR-0002 |
| D-010 | 2026-12-01 | Limited, controlled source-snippet persistence: no whole files by default; only capped excerpts needed for file views, evidence and AI; strict authorization, retention, deletion, privacy and security controls; no intentional persistence of secrets; temporary clones cleaned up. | User message (SI-05) | ADR-0003, AM-01 |
| D-011 | 2026-12-01 | PostgreSQL stays authoritative; Neo4j is a projection. A projection failure never invalidates PostgreSQL results. Graph-projection status is tracked separately from core analysis completion, with partial/degraded states, retries and recovery. | User message (SI-06) | ADR-0004, AM-02 |
| D-012 | 2026-12-01 | Registration is required to start a full repository analysis; anonymous full analysis is not required initially. Default quota is two new analyses per day for registered free users, configurable. Reopening is free; explicit re-analysis counts. Failed, cancelled, retried and duplicate jobs get an appropriate policy (builder drafted, see ADR-0005). Quotas are configuration; accounting rules finalized by D-022. | User message (SI-07) | ADR-0005, AM-03 |
| D-013 | 2026-12-01 | Retention is governed by a documented retention and deletion policy; temporary clones are cleaned up; disconnecting the GitHub App revokes future access but does not delete persisted analyses unless the policy or the user requires it; deleting a repository or analysis cleans PostgreSQL, Neo4j, snippets, caches and related data. | User message (SI-08) | ADR-0006, AM-04 |
| D-014 | 2026-12-01 | GitHub App installation ownership validation is mandatory. A client-supplied installation ID is never trusted without server-side validation. | User message (SI-12) | AM-05 |
| D-015 | 2026-12-01 | The separate API/worker architecture is kept. No paid hosting subscriptions are approved at this stage. Local development infrastructure is used where appropriate. Hosting cost and options are evaluated when the deployment phase requires it. The architecture is not redesigned around a provider's free tier. | User message (SI-13) | AM-06 |
| D-016 | 2026-12-01 | Neo4j stays in the architecture. The projection is designed efficiently (cleanup, indexes, constraints, repository isolation, capacity handling). Actual capacity and hosting cost are evaluated when deployment becomes relevant. | User message (SI-14) | AM-06 |
| D-017 | 2026-12-01 | The Design Constitution is unchanged. The icon-library incompatibility (SI-03) is resolved during implementation with a compatible alternative. | User message (SI-03) | AM-07 |
| D-018 | 2026-12-01 | ADR-0001 (specification governance) is approved: immutable specification baseline, SHA-256 manifest, amendments register, decision log, tracking structure, issues register and the `docs/09_Project_Status_and_Continuity.md` convention stay as established. | User message (consolidation) | ADR-0001 |
| D-019 | 2026-12-01 | New Git and delivery workflow, permanent: the user owns and manages the GitHub repository and all Git operations on Windows; the builder works in its sandbox, needs no remote, credentials or push permission, and never creates remotes, pushes, rewrites history or changes commit attribution; the builder delivers a complete project ZIP at the end of every phase that excludes `.git` and credentials; the user updates the permanent local folder, verifies, commits under their own identity and pushes; at the start of each phase the user provides the latest project snapshot. | User message (consolidation) | ADR-0002, AM-09 |
| D-020 | 2026-12-01 | P-014 (commit-attribution correction) is obsolete and closed. Reason: the user will establish a fresh local Git history under their own identity from the finalized Phase 0 ZIP, so there is no history to correct; the builder's sandbox commits are scratch and are not delivered. | User message (consolidation) | ADR-0002 |
| D-021 | 2026-12-01 | Registration is required before a full repository analysis. No anonymous full analysis and no anonymous metadata-only preview initially. A public landing page, or a demo using pre-analyzed data, can still be considered later (not decided). Closes P-015. | User message (P-015) | ADR-0005, AM-03 |
| D-022 | 2026-12-01 | P-016 quota policy approved. Q1: cancellation before `parsing` begins is refunded, after it begins is charged (C2). Q2: failures before `parsing` begins are refunded, after it begins are charged, except platform failures, which are always refunded (F2). Q3: abuse-handling clauses 13-17 approved as drafted. Q4: automatic retries within a run are free; a completed core analysis with degraded graph projection is charged and graph repair is free; retries for platform-failed runs re-reserve quota; concurrency limits are configured in Phase 5; AI usage is metered separately. | User message (P-016) | ADR-0005 (now Accepted), AM-03 |
| D-023 | 2026-12-01 | Accepted: the content of the PRD's missing "Integration Strategy & Dependency Map" is covered by the existing specification documents (Doc 04 s10, Doc 07 s4, Doc 06 s19) and `setup/PROVIDER_CHECKLIST.md`. Closes P-017 and SI-01. | User message (P-017) | SI register |
| D-024 | 2026-12-01 | The wording of revised ADR-0002 accurately reflects the agreed Git and ZIP delivery workflow. Closes P-018. | User message (P-018) | ADR-0002 |
| D-025 | 2026-12-01 | **Phase 0 is approved.** Phase 1 must not begin until the user has completed their own setup (Python, Node, Docker) and explicitly instructs the builder to start it. | User message | Tracker, status file |

## Decisions pending from the user

None are needed to start Phase 1. The items below are not needed until their phase; they are listed so nothing is lost.

| ID | Decision | Needed by | Recommendation / status |
|---|---|---|---|
| P-007 | Pull a minimal database baseline (SQLAlchemy session, Alembic baseline, `users` table) into Phase 3 (SI-04) | Phase 3 | Recommended: yes. |
| P-013 | GitHub App installation-ownership design (SI-12) | Start of Phase 6 | Validation is mandatory (D-014); I will propose the design as an ADR for approval. |
| P-012 | Snapshot/run comparison and "reports" in or out of scope (SI-09, SI-10) | Phase 8 | Confirm scope; I will not invent it. |

## Closed pending items
P-001 -> D-005. P-002 -> D-006. P-003 -> D-018. P-004 -> D-019 (the wording review is P-018). P-005 -> D-007. Hosting cost posture (earlier P-006) -> D-015. P-008 (SI-06) -> D-011. P-009 (SI-07) -> D-012, with accounting details still open as P-016. P-010 (SI-05) -> D-010. P-011 (SI-08) -> D-013. P-014 -> D-020 (obsolete). P-015 -> D-021. P-016 -> D-022. P-017 -> D-023. P-018 -> D-024.
