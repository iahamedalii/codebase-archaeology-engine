# ADR-0014: Data model, quota ledger and deletion records

- **Status:** Accepted
- **Date:** 2026-12-14
- **Phase:** 4
- **Approval:** plan approved by the user on 2026-12-13 (see D-047); remaining choices delegated (D-048)
- **Related:** ADR-0003, ADR-0004, ADR-0005, ADR-0006, ADR-0013; FR-02, FR-18, FR-19, NFR-04; Doc 03 s7, s13.3, s16, s17; Doc 04 s2, s3, s9

## Context
Phase 4 builds the relational foundation for analyses, jobs, quota and deletion before anything produces an analysis. A schema is expensive to undo, and the free database has no backups, so the rules that matter are enforced by PostgreSQL where it can enforce them.

## Decision

### Tables (schema `app`, migration `0002`)
| Table | Holds |
|---|---|
| `repository_sources` | A repository as one user added it |
| `analysis_runs` | One execution over one revision and configuration |
| `jobs`, `job_attempts` | Background work and each worker's try at it |
| `dispatch_outbox` | The intent to queue a job |
| `graph_projections` | State of the Neo4j copy, separate from the run |
| `analysis_files`, `source_snippets` | Capped source excerpts (written from Phase 7) |
| `usage_events` | Append-only quota ledger |
| `cleanup_intents`, `cleanup_steps` | Deletion requests and one step per store |

`users` gains `tier` (default `free`) and the status `deletion_pending`.

1. **One repository record per user** (AM-11). No shared source and no access table. Deleting is a plain cascade and nothing about one user's repositories is visible to another. Sharing, if ever wanted, is an added table.
2. **Ownership is in the data.** `analysis_runs (source_id, owner_id)` references the pair on `repository_sources`, so a run cannot belong to anyone but its source's owner.
3. **Statuses are `varchar` with `check`**, not enum types, so that widening one is a small compatible migration. Core status, job state and projection status stay separate (ADR-0004).
4. **Jobs:** at most one active job per run and kind, and one unfinished attempt per job (partial unique indexes). `state_version` supports "claim only if unchanged". The run records `parsing_started_at`, the refund boundary of ADR-0005.
5. **Spending quota** is one transaction: lock the account row (`FOR NO KEY UPDATE`), look for a replayed key or an identical request, count unrefunded reservations newer than 24 hours using `clock_timestamp()` read after the lock, then insert reservation, run, job and outbox row. All or nothing. The count is anchored on when a unit was reserved, so refunding an expired one gives nothing extra.
6. **Refunds** take the same lock. `unique (refunds_id)` makes a second refund impossible, and a composite foreign key keeps a refund on the same account. User-caused refunds are capped at 4 per window (configurable); platform failures are not capped.
7. **Configuration:** `CAE_QUOTA_TIERS` (JSON keyed by tier). Each ledger entry records the tier, limit and window that applied.
8. **Retry** after a refunded platform failure creates a new run with `retry_of_run_id`; the failed run is untouched, each run has exactly one reservation, and a unique index allows one live retry per failed run.
9. **Deletion** hides rows (`deleted_at`) and records an intent with one step per store, in one transaction under the account lock. It is refused while a job is active. Intents and the ledger have no foreign keys outward, so they survive the rows they describe.
10. **Least privilege:** `cae_app` receives only what Phase 4 code does. It may update only `deleted_at` on sources and runs, cannot update or delete ledger rows, and has no `DELETE` anywhere.
11. Lock and statement timeouts are set per transaction (3 s, 10 s), which works through the session pooler.

## Alternatives considered
- **Serializable isolation with retries:** correct, but every caller needs a retry loop and the reason for a failure is less clear than a row lock.
- **Advisory locks:** need a hashed key, with possible collisions, and are invisible in the schema.
- **A counter column per user:** fast, but loses the audit trail and cannot express a rolling window.
- **Triggers to keep the ledger append-only:** privileges already do this for the API role with less code.
- **Shared `repository_sources` plus `repository_access`** (sketched in Doc 04 s3.1): saves a few rows and costs reference counting and a cross-user visibility surface.
- **Retrying inside the same run:** would mix two executions' history and need several reservations per run.

## Obligations for later phases
- Any transaction that **creates a job**, or could make a run deletable or busy, takes the account lock first.
- A job reaching a final state updates the run's `core_status` **in the same transaction**, or identical requests stay "already active".
- The refund reason is chosen from `parsing_started_at` (Phase 5).
- The account-deletion feature (D-046) must **stop first-use account creation** for a subject with a pending account intent: a signed-out token stays valid for up to an hour (KI-22).
- Each migration that adds a writer widens the grants. Cleanup needs `DELETE`, which requires your approval; a separate worker role is recommended.

## Consequences
- Nothing visible changes in this phase: there are no new endpoints.
- An idempotency key is stored only when a unit is spent. A replayed key whose first request was answered with an existing run is evaluated afresh.
- Deleting and re-creating an account would give a fresh allowance. To be settled in the account-deletion ADR (KI-23).
- `alembic check` does not compare check constraints, partial-index conditions or privileges; tests cover them.

## Verification
`backend/tests/`: `test_migrations.py`, `test_data_constraints.py`, `test_runtime_role.py`, `test_quota.py`, `test_concurrency.py`, `test_submission.py`, `test_deletion.py`. Builder checks: TE-045. Your run: `setup/PHASE_4_VERIFICATION.md`.

## Affected artifacts
Migration `0002`, `sql/runtime_role.sql`, `app/persistence/`, `app/application/`, `Settings.quota_tiers`, `.env.example`, module map, traceability, tracker.
