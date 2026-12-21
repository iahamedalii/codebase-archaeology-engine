# Phase 6 starter message (paste into a new conversation)

Use this only after you have verified Phase 5. Upload: the latest project snapshot (`python scripts/snapshot.py make` from your verified folder, or the delivered `codebase-archaeology-engine_phase5.zip` if you changed nothing) and `PHASE_6_HANDOFF.md`. Project Knowledge must already hold the Phase 5 `09_Project_Status_and_Continuity.md`.

Replace the bracketed line with your real result before sending.

---

Phase 5 (background jobs and worker lifecycle) is verified and APPROVED. [State what you ran, the results, and any fixes you made; include Windows results for the queue and worker tests.] **I authorize Phase 6: repository acquisition.**

Attached: the complete project ZIP and PHASE_6_HANDOFF.md. Follow the permanent Project Instructions.

Before any Phase 6 code:
1. Verify the ZIP against its SNAPSHOT_MANIFEST.sha256 and report the result. If it fails, stop and tell me what differs.
2. Read PHASE_6_HANDOFF.md, docs/09_Project_Status_and_Continuity.md, the Phase 5 report, ADR-0015 and the other documents the handoff lists, and the existing code and tests. Record my Phase 5 approval, confirm the starting state and flag any discrepancy.
3. Present a short plan covering the five points in section 4 of the handoff (worker hosting and Redis with current prices and limits; the proxy-chain procedure; the GitHub App and installation ownership validation; the submission input and SSRF defenses; the worker role), the acquisition design (resolution, bounded clone, workspace, exclusions, submodules and LFS), the test plan and what you need from me. **Wait for my go-ahead before implementing.**

After my go-ahead, work autonomously within Phase 6 and stop at the phase boundary. I run all tests myself; do not run test suites in your sandbox (static checks, linters, type checks and builds are fine). Record anything not run as NOT RUN. No paid service without my approval (D-029). [Say here whether the builder may run `alembic`, a throwaway PostgreSQL and Redis, and `git` against fixture repositories for manual smoke checks.]

At the end, deliver the full phase package and the Phase 7 handoff, starter message and Project Knowledge replacement, then wait for my approval.
