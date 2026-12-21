# ADR-0015: Job lifecycle, queue and worker

- **Status:** Accepted (plan approved 2026-12-15, D-049 to D-056; implemented in Phase 5, awaiting your verification)
- **Date:** 2026-12-15
- **Related:** ADR-0004, ADR-0005, ADR-0006, ADR-0010, ADR-0011, ADR-0014; Doc 03 s6, s7, s11 to s13; Doc 04 s5, s7.2, s7.3, s9.1

## Context
Phase 4 left the schema, the quota ledger and the submission, retry and deletion use cases, but nothing ran a job. Phase 5 must make the lifecycle real (queued, claimed, completed, failed, cancelled, delivered twice, worker crashed and recovered) before acquisition (Phase 6) and analysis (Phase 7) give a job something to do, without faking that work in production (D-035).

## Decisions

1. **PostgreSQL is the lifecycle; RQ only carries a message.** A message is `{job id, correlation id}` as JSON (never pickle). Everything that matters is a compare-and-set on the job row, so a duplicate, late or lost message cannot corrupt anything. The lifecycle code (`application/job_lifecycle.py`, `job_runner.py`) is plain Python over PostgreSQL; RQ calls it. That is also what makes Windows work.
2. **State machine** (also in `job_lifecycle.py`): `queued -> running -> completed | failed | queued (retry) | cancel_requested -> cancelled`, and `queued -> cancel_requested -> cancelled`. A retry waits in `queued` until `jobs.not_before` (backoff, capped, jittered). Each ending is one transaction that closes the attempt, sets the job and the run's `core_status`, and decides the refund (ADR-0014 obligations).
3. **Lease and fencing.** A claim opens an attempt with a lease the worker renews every heartbeat. Every write a worker makes names its attempt and succeeds only while that attempt is unfinished, so a worker whose lease was taken away (a "zombie") cannot write anything. An attempt released on a stop request does not count against `max_attempts`; every other ending does, so a job that keeps killing workers is bounded.
4. **Refunds by outcome** (ADR-0005): cancelled or failed by the user's doing before `parsing` starts is refunded (capped); after it, charged; a platform failure (lost worker, internal error, no handler, retries exhausted) is always refunded and never capped. `parsing_started_at` is set in the same transaction that enters the `parsing` stage.
5. **The worker process also runs a supervisor thread** (no second process, no second host): it publishes due dispatch records, settles attempts whose lease ran out, finishes cancellations no worker holds, publishes again a queued job whose message went out long ago (Redis lost its data), and runs recorded deletions. The API never needs Redis to accept a submission; a Redis outage degrades but does not fail readiness (`queue` and `worker` are advisory checks reported as `degraded`).
6. **Cancellation** is a request. The API sets `cancel_requested` (its only new right: four columns of `jobs`); the worker finishes the job at its next checkpoint, or the supervisor does if no worker holds it. A job that completes before noticing ends `completed`.
7. **Graceful stop.** On SIGTERM the worker tells the running job to stop (in-process event, and a Redis key a forked work horse can see); the job hands itself back to the queue at its next checkpoint. If it never reaches one, the lease expires and recovery settles it.
8. **Worker class.** RQ 3.1's forking `Worker` and `SpawnWorker` need POSIX. On Windows (and with `--simple`) the worker uses `SimpleWorker`: the same job code runs inside the worker process, with a timer instead of a killable child. Linux, macOS and the Docker image fork one child per job. Pinned `rq>=3.1.0,<3.2`.
9. **Handlers.** Production registers none until Phases 6 and 7, so a production worker fails an `analysis` job as the platform's fault and refunds it. In development only (`CAE_ENV=development`), a rehearsal handler walks the stages for runs created as rehearsals (`config.rehearsal`), ends them with the all-zero commit hash and does no analysis. Guard tests enforce both.
10. **Database roles.** A separate role `cae_worker` (created by you only when a worker is deployed, `sql/worker_role.sql`): column-level `UPDATE` on what Phase 5 code changes, `INSERT` on attempts, outbox and ledger, `DELETE` only on `analysis_runs` and `repository_sources` (children go with the cascades). No `DELETE` on the ledger, users, jobs or attempts. Ledger and tombstone purge wait for Phase 13.
11. **Admission** (ADR-0005 clauses 11 to 15): a per-account request rate (Redis, fixed window, fails closed when Redis is down), active runs per account (1), and a platform backlog (20), all configuration. Per-IP limits stay off until the proxy chain is established (KI-09).
12. **Endpoints:** `GET /jobs/{id}`, `POST /jobs/{id}/cancel`, `POST /analyses` (off unless `CAE_ANALYSIS_SUBMISSION_ENABLED`), `GET /analyses`, `GET /analyses/{id}`, `POST /analyses/{id}/retry`, `DELETE /analyses/{id}`, `GET /usage`.
13. **Hosting (D-050).** No worker and no hosted Redis in Phase 5; both are decided at the start of Phase 6 with measured memory. Local Redis and the worker run in Compose or natively. `render.yaml` stays free-only (a guard test forbids anything else).

## Alternatives considered
- **RQ's own retry, failure registry and scheduler as the lifecycle.** Rejected: Redis would hold state that must survive a restart (Doc 04 s5).
- **A separate supervisor process or host.** Rejected: cost and operations for no benefit at this scale.
- **API finalises a queued cancel.** Rejected: it needs wider API privileges (runs, ledger). The price is that a queued job's cancel completes only while a worker runs (KI-34).
- **Listening with LISTEN/NOTIFY instead of polling.** Rejected: unreliable through the Supabase pooler and more moving parts; polling every 2 s is one indexed query.

## Consequences
- The lifecycle is proven end to end on one machine; nothing user-facing runs in production yet.
- Neo4j cleanup steps stay pending (no handler) and their deletion intents do not complete until Phase 8 (KI-28).
- The API role can set the `state` column of a job (column-level grants cannot restrict values); only code limits it to the cancel request (KI-32).

## Verification
`docs/setup/PHASE_5_VERIFICATION.md`; tests listed in `tracking/phase-reports/PHASE_5_REPORT.md`.
