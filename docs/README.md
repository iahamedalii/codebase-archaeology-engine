# Documentation index

| Path | Purpose |
|---|---|
| `spec/` | Immutable specification baseline (Documents 01-08 including the 06 audit addendum). Checksums in `spec/SPEC_MANIFEST.sha256`. |
| `09_Project_Status_and_Continuity.md` | Living status/continuity file (Document 09). Updated after every meaningful change. |
| `CONVENTIONS.md` | Status vocabulary, ID schemes, commit and branch rules, definition of done. |
| `DECISION_LOG.md` | Decisions the user has made and decisions still pending. |
| `adr/` | Architecture Decision Records (template + accepted/proposed ADRs). |
| `tracking/SPEC_AMENDMENTS.md` | Maps each approved decision onto the spec sections it refines, narrows, defers or completes. |
| `tracking/ROADMAP_TRACKER.md` | Phases 0-14: objectives, tasks, gates, status. |
| `tracking/REQUIREMENTS_TRACEABILITY.md` | PRD FR/NFR/product-acceptance items mapped to phases and evidence. |
| `tracking/CAPABILITY_COVERAGE.md` | Analysis-engine, AI, search and evolution capability coverage (audit addendum sections 2-4). |
| `tracking/SPEC_ISSUES_REGISTER.md` | Conflicts, gaps and risks found while cross-referencing the specification. |
| `tracking/handoffs/` | Phase handoff packages: the next phase's map and the starter message for a new conversation. |
| `tracking/TEST_EVIDENCE.md` | Every verification command actually run, with date and result. |
| `tracking/KNOWN_ISSUES.md` | Known defects and limitations. |
| `tracking/phase-reports/` | One report per phase in the Document 08 section 11 format. |
| `MODULE_MAP.md` | Where code lives, the allowed import directions (enforced by a test), request lifecycle. |
| `setup/PHASE_8_VERIFICATION.md` | How to verify Phase 8 (Neo4j, graph tests, outage, rebuild, deletion). |
| `setup/PHASE_4_VERIFICATION.md` | How to verify Phase 4 (tests, migration, deploy). |
| `setup/PHASE_5_VERIFICATION.md` | How to verify Phase 5 (queue, worker, jobs: tests, rehearsals, crash recovery). |
| `setup/PHASE_3_SETUP.md`, `setup/PHASE_3_VERIFICATION.md` | Provider and database setup, and how to verify Phase 3. |
| `setup/PHASE_1_VERIFICATION.md` | Step-by-step Windows verification of Phase 1 with expected output. |
| `setup/WORKSPACE_CAPABILITIES.md` | What the AI builder's working environment can and cannot do (verified). |
| `setup/LOCAL_ENVIRONMENT_PLAN.md` | Windows 11 + Docker plan, who does what, your Git/update workflow, Docker verification. |
| `../scripts/verify_phase0.py`, `../scripts/snapshot.py`, `../scripts/dev.py` | Documentation baseline checks; snapshot build/verify/changes for the ZIP workflow; cross-platform developer commands. |
| `setup/PROVIDER_CHECKLIST.md` | External services, when each is needed, what is verified, what the user must do. |

## Authority order

1. Explicit user decisions (`DECISION_LOG.md`, mapped onto the spec in `tracking/SPEC_AMENDMENTS.md`).
2. Specification package (`spec/`), with the 06 audit addendum supplementing Document 06 (see ADR-0001).
3. Accepted ADRs and phase acceptance criteria.
4. Existing implementation, tests and committed contracts.
5. The builder's judgment, only in delegated areas (Document 08 section 10).
