# Phase 5 report: background jobs and worker lifecycle

Date: 2026-12-17; revised 2026-12-19 after your first verification run (section 9). Status: **implemented, fixes delivered, awaiting your re-verification.** Phase 5 is not approved until you say so.

## 1. Phase and status
Phase 5, per Document 06 s8, ADR-0015 and D-049 to D-056. Authorized on 2026-12-15 after you approved Phase 4. **Completed, with these exceptions:** every automated test is written but **not run** by the builder (D-043); nothing was run on Windows, Docker, CI or live; the hosted worker and Redis are deliberately deferred (D-050).

## 2. Implementation
**Starting state:** your Phase 4 ZIP verified against its manifest (205 of 205 files), documents identical to Project Knowledge (TE-046).

**Data flow.** A submission commits the run, the job (`queued`), the quota reservation and a dispatch record in one transaction. The worker's supervisor publishes the record to Redis (a JSON message naming the job). A worker takes the message, claims the job with a compare-and-set (`queued -> running`, plus an attempt with a lease), runs the handler for the job's kind while a heartbeat thread renews the lease, then ends the job in one transaction that also sets the run's status and decides the refund. A lost message, a lost worker, a duplicate message and a stop request each have a defined outcome (ADR-0015, `job_lifecycle.py`).

**Files** (new unless marked): `backend/app/application/` `job_lifecycle`, `job_runner`, `job_errors`, `dispatch`, `cleanup_executor`, `admission`, `jobs`, `usage`, `services` (modified: `analyses`, `quota`, `errors`); `persistence/jobs.py` (modified: `models`, `ledger`); `integrations/redis_queue.py`, `workspace.py`; `workers/` (`__main__`, `runtime`, `tasks`, `rehearsal`, `rehearse`); `composition.py`; `api/v1/` `analyses`, `jobs`, `usage`, `common` (modified: `errors`, `context`, `health`, `__init__`); `api/validation.py`; `config/settings.py`; `observability/readiness.py`; migration `0003`; `sql/worker_role.sql`; `openapi/openapi.json` (0.2.0); frontend `lib/api/*`, `features/analyses/*`, `StatusPage`; `compose.yaml`, `scripts/dev.py`, `.github/workflows/ci.yml`, `.env.example`, `requirements*`.

**Schema and configuration.** `0003` adds `jobs.not_before` and grants: the API role may set four columns of `jobs` (the cancel request); `cae_worker` (created only when a worker is deployed) gets column-level updates, inserts on attempts, outbox and ledger, and `DELETE` on runs and sources only. New settings are documented in `.env.example` (`CAE_REDIS_URL`, `CAE_ANALYSIS_SUBMISSION_ENABLED`, job timing and admission limits).

## 3. Concepts (a short tour; ask for more on any)
- **Queue versus durable state.** Redis only says "look at job X". PostgreSQL decides everything, so a message may be duplicated, delayed or lost without harm: the claim is a compare-and-set, and a job nobody claims is published again.
- **Leases and fencing.** A worker holds a job only while it keeps renewing a lease; every write it makes names its attempt, so a worker that stalled and lost the job cannot overwrite the replacement's work.
- **Outbox.** Committing the job and the intent to queue it together closes the gap between two stores that cannot share a transaction.
- **Idempotency and bounded retry.** Retries back off exponentially with jitter and are capped; deliberate shutdowns do not count; a poison job cannot loop forever.
- **Cooperative cancellation and graceful shutdown.** Nothing is killed in the middle of a write: work stops at checkpoints, and the ending is recorded in the same transaction as the refund.
- **Why Windows needs a different worker class.** `fork()` does not exist there, so RQ's `SimpleWorker` runs the job in the worker process; the lifecycle code does not change, which is why it was written as plain functions over PostgreSQL.

## 4. Verification evidence
See TE-047. **Run by the builder, passing:** ruff, format, mypy (strict, 104 files); frontend typecheck, lint, format, build; `verify_phase0.py` 20/20; dependency audit; migration up, check, down and up again on a clean PostgreSQL 16; the hand-run `worker_role.sql`; and manual smoke runs against real PostgreSQL and Redis with a real forking RQ worker and two database roles (completion, retry then failure with refund, cancel, SIGKILL recovery, SIGTERM hand-back, orphan cancellation, cleanup, the HTTP endpoints). **NOT RUN:** all automated tests, Windows, Docker, CI, Deploy, live, native `SimpleWorker`.

## 5. Your verification
`docs/setup/PHASE_5_VERIFICATION.md`: update folder, `dev.py setup/db/redis/migrate/check`, watch five rehearsals and a crash, optional Docker worker, push, Deploy, Supabase read-only checks, smoke test.

## 6. Risks and limitations
KI-27 to KI-34. The ones that matter: nothing runs jobs in production (no worker, no hosted Redis); the rehearsal handler is development scaffolding; limits (lease, runtime ceiling, backlog) are provisional until measured; a first Windows run of the new tests is the main unknown, since the builder's sandbox is Linux.

## 7. Documentation and continuity
ADR-0015; D-049 to D-056; AM-12; KI-03, KI-09, KI-19, KI-24 updated, KI-27 to KI-34 added; TE-046, TE-047; tracker, module map, README, deployment guide (section 9), provider checklist, `docs/09` updated.

## 8. Approval request
Please verify Phase 5 and approve it, or send me the failures. Phase 6 is **not** authorized; its handoff and starter message are in `docs/tracking/handoffs/`.

## 9. Verification round 1 (2026-12-18) and the fixes
Your run found 14 backend failures, 2 errors and 1 frontend failure (TE-048). All six causes were in this phase's code or tests: a deprecated SQLAlchemy `distinct` form that made `GET /analyses` answer 500 (fixed with `distinct_on`); a retry test that misread the Phase 4 rule; `runtime_role.sql` missing the four new `jobs` grants and a Phase 4 forbidden-statement test that the design had intentionally changed; a render guard test that did not skip the YAML dash; three tests that left database connections unclosed; and a frontend test with nobody signed in. The delivered ZIP is `codebase-archaeology-engine_phase5_r2.zip`; `snapshot.py changes` lists exactly which files differ from the first Phase 5 ZIP. Lesson recorded: ad-hoc smoke runs use `python -W error`, as the suite does.
