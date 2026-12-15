# Phase 4 report: PostgreSQL data foundations

## 1. Phase and status
**Implemented 2026-12-14; awaiting your verification and approval.** By your instruction (D-043) the builder ran no tests.

| Requirement (Doc 06 s7, handoff) | State |
|---|---|
| Models, Alembic migration, connection and session lifecycle | done; migration checked by the builder (TE-045) |
| Account, source, analysis, job and dispatch records | done |
| Quota ledger, atomic reservation, refunds, cap | done; tests NOT RUN |
| Constraints, indexes, transactions, safe queries | done; tests NOT RUN |
| Ownership queries and cross-user denial | done; tests NOT RUN |
| Cleanup (tombstone) records, cascades | done; tests NOT RUN |
| Test database lifecycle and fixtures | done; NOT RUN |

**Gate:** not yet met. It needs your test run, local migration, CI and deploy.

## 2. Implementation
```
AnalysisService.submit ─ one transaction ──────────────────────────────┐
  lock account → replay key? → identical run? → count units (24 h)     │
  → ledger entry → run → job → dispatch record                         │
QuotaService.refund ─ lock → already refunded? → cap → ledger entry    │
DeletionService ─ lock → owner? → busy? → hide → intent + steps ───────┘
```
- **Database:** migration `0002`: 11 new tables, `users.tier`, status `deletion_pending`; grants for `cae_app`; `sql/runtime_role.sql` mirrors them.
- **Code:** `app/persistence` (`models.py`, `analyses.py`, `ledger.py`, `cleanup.py`, account lock in `users.py`); `app/application` (`analyses.py`, `quota.py`, `deletion.py`, `store.py`, new errors); `Settings.quota_tiers`; `build_quota_policies`.
- **API and frontend:** unchanged. No endpoint, so nothing a user can see.
- **Configuration:** `CAE_QUOTA_TIERS`, optional; the default is the approved policy, so Render needs nothing.
- **Decisions:** ADR-0014, D-047, D-048, AM-11.

## 3. Concepts
- **Check-then-act is a race.** "Count, and if under two, insert" is wrong when two requests count at once. Locking the account row makes them take turns; the second one counts after the first has committed. `test_concurrency.py` shows exactly that interleaving.
- **Why a ledger, not a counter.** A counter says how many; a ledger says why, survives refunds and a moving 24-hour window, and can be audited.
- **`now()` is not "now".** It is when the transaction started. After waiting for a lock you want `clock_timestamp()`.
- **Put invariants in the schema.** A unique index refuses a second refund even if the code is wrong. A composite foreign key makes "another user's source" unrepresentable.
- **Partial unique indexes** express rules such as "one *active* job per run" that a plain unique constraint cannot.
- **Transactional outbox.** A database commit and a queue send cannot be atomic. Saving the intent to send in the same commit means a lost send is detected and repeated (Phase 5).
- **Expand, then contract.** Old code must work with the new schema, because rollback does not undo a migration.

Try it: open two `psql` windows on your local database. In both, `begin;`. Run `select 1 from app.users for no key update;` in the first, then in the second and watch it wait; `commit;` in the first. Then remove the lock from `lock_by_id` in a scratch copy and run `test_concurrency.py` to see it fail.

## 4. Trade-offs
Per-user repository rows duplicate a little data for simpler privacy and deletion. A row lock serialises one user's submissions, which is harmless at this scale. Grants are tight, so each later phase must widen them in a migration. The alternatives are listed in ADR-0014.

## 5. Verification evidence
TE-044 (starting state), TE-045 (static checks and migrations). Every test is NOT RUN.

## 6. Your verification
`docs/setup/PHASE_4_VERIFICATION.md`.

## 7. Risks and limitations
KI-22 to KI-26: a token could re-create a deleted account once deletion exists; quota reset by re-registering; nothing runs jobs yet; deduplicated requests do not store their key; the builder used PostgreSQL 16. The free database still has no backups (KI-20), and this migration is the first to add tables to it since Phase 3.

## 8. Files
No file was removed. Added: migration `0002`, `app/persistence/{analyses,ledger,cleanup}.py`, `app/application/{analyses,quota,deletion,store}.py`, six test files, ADR-0014, this report, the Phase 4 verification guide, the Phase 5 handoff and starter message. Changed: `models.py`, `users.py`, `errors.py`, `settings.py`, `app/__init__.py`, `migrations/env.py`, `runtime_role.sql`, `conftest.py`, `test_migrations.py`, `test_deployment_config.py`, `pyproject.toml` (lint ignores), `.env.example` and records.

Suggested commit message: `Phase 4: PostgreSQL data foundations (schema 0002, quota ledger, deletion records)`

## 9. Approval request
Please run the verification guide and send the results. Approve Phase 4 when satisfied. Phase 5 does not start without your authorization.
