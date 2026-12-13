# Phase 4 starter message (paste into a new conversation)

Upload first: `codebase-archaeology-engine_phase3_approved.zip` and `PHASE_4_HANDOFF.md`. Project Knowledge must already hold the replaced `09_Project_Status_and_Continuity.md`.

---

Phase 3 (authentication and account boundary) is verified and APPROVED (D-045). P-019 is decided (D-046). **I authorize Phase 4: PostgreSQL data foundations.**

Attached: the complete project ZIP and PHASE_4_HANDOFF.md. Follow the permanent Project Instructions.

Before any Phase 4 code:
1. Verify the ZIP against its SNAPSHOT_MANIFEST.sha256 and report the result. If it fails, stop and tell me what differs (this happened at the start of Phase 3, KI-17).
2. Read PHASE_4_HANDOFF.md, docs/09_Project_Status_and_Continuity.md, the Phase 3 report, ADR-0013, ADR-0003, ADR-0004, ADR-0005, ADR-0006, Documents 03, 04 and 06, and the existing persistence, application, migration and test code. Confirm the starting state and flag any discrepancy.
3. Present a short Phase 4 plan: the tables and relationships, how the quota reservation stays atomic under concurrency, how deletion and tombstones are modelled (including D-046), the migration and `cae_app` grant approach, the test plan, and anything you need from me. **Wait for my go-ahead before implementing**, because a schema is expensive to undo.

After my go-ahead, work autonomously within Phase 4 and stop at the phase boundary. I run all tests myself; do not run test suites in your sandbox (static checks, linters, type checks and builds are fine). Record anything not run as NOT RUN. No paid service without my approval (D-029).

At the end, deliver the full phase package and the Phase 5 handoff, starter message and Project Knowledge replacement, then wait for my approval.
