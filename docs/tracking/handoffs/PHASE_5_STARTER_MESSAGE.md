# Phase 5 starter message (paste into a new conversation)

Use this only after you have verified Phase 4. Upload: the latest project snapshot (`python scripts/snapshot.py make` from your verified folder, or the delivered `codebase-archaeology-engine_phase4.zip` if you changed nothing) and `PHASE_5_HANDOFF.md`. Project Knowledge must already hold the Phase 4 `09_Project_Status_and_Continuity.md`.

Replace the bracketed line with your real result before sending.

---

Phase 4 (PostgreSQL data foundations) is verified and APPROVED. [State what you ran, the results, and any fixes you made.] **I authorize Phase 5: background jobs and worker lifecycle.**

Attached: the complete project ZIP and PHASE_5_HANDOFF.md. Follow the permanent Project Instructions.

Before any Phase 5 code:
1. Verify the ZIP against its SNAPSHOT_MANIFEST.sha256 and report the result. If it fails, stop and tell me what differs.
2. Read PHASE_5_HANDOFF.md, docs/09_Project_Status_and_Continuity.md, the Phase 4 report, ADR-0014, the other documents the handoff lists, and the existing code and tests. Record my Phase 4 approval, confirm the starting state and flag any discrepancy.
3. Present a short plan covering the five points in section 4 of the handoff (hosting gate with current prices and limits, proxy-chain procedure, what a job does before acquisition exists, worker database access, Redis), the job state machine, dispatch recovery, the test plan and what you need from me. **Wait for my go-ahead before implementing.**

After my go-ahead, work autonomously within Phase 5 and stop at the phase boundary. I run all tests myself; do not run test suites in your sandbox (static checks, linters, type checks and builds are fine). Record anything not run as NOT RUN. No paid service without my approval (D-029).

At the end, deliver the full phase package and the Phase 6 handoff, starter message and Project Knowledge replacement, then wait for my approval.
