# Phase 5 handoff: background jobs and worker lifecycle

Prepared 2026-12-14 at the end of Phase 4. **Phase 5 is not authorized by this document**, and Phase 4 is not approved until you say so. If your verification leads to fixes, use the snapshot that contains them.

## 1. Read first
This file; `docs/09_Project_Status_and_Continuity.md`; `tracking/phase-reports/PHASE_4_REPORT.md`; ADR-0014, ADR-0005, ADR-0004, ADR-0006, ADR-0013, ADR-0011, ADR-0010; Document 03 sections 6, 7, 11, 12 and 13; Document 04 sections 5, 7.2, 7.3 and 9.1; Document 06 section 8. The source ZIP is the implementation; this is only the map.

## 2. Starting state
- Phases 0 to 3 approved; Phase 4 implemented and, when you start Phase 5, verified and approved.
- Schema at Alembic `0002`. Live: `https://cae-api-ec8f.onrender.com`, `https://codeatlas.ahamedali.workers.dev`, Supabase Auth and Postgres.
- You run all tests (D-043). The builder may run `alembic` commands on a throwaway PostgreSQL (D-047, given for Phase 4: ask again).

## 3. What Phase 4 left ready
| Piece | Where |
|---|---|
| Submit, retry, read, delete use cases (no endpoints) | `app/application/analyses.py`, `deletion.py` |
| Quota spend and refund with cap | `app/application/quota.py`; `refund(run_id, reason)` is for the job system |
| Jobs, attempts with lease and heartbeat, outbox | `app/persistence/models.py` |
| Quota composition from settings | `build_quota_policies` in `app/__init__.py` |
| Account lock with timeouts | `persistence/users.py` `lock_by_id` |

## 4. Settle before any Phase 5 code
1. **Hosting gate (D-031, SI-13, KI-13, KI-20).** Where the API and the worker run. Verify current pricing and limits; a paid option needs your approval (D-029).
2. **Proxy-chain procedure (KI-09)**, run by you, before per-IP rate limits.
3. **What a job does before acquisition (Phase 6) and analysis (Phase 7) exist.** No fake production behaviour (D-035). The builder should propose how the lifecycle is proven (for example, test-only handlers) and when users can first submit.
4. **Worker database access.** Cleanup needs `DELETE`: your approval, and preferably a separate role.
5. **Redis provider and connection budget** (SI-15, Doc 07 step 5).

## 5. Scope and gate (Document 06 s8)
Redis/RQ and a separate worker; durable job state; dispatch recovery; idempotent claim; queueing, status endpoint, polling; cancellation, retry, timeout, graceful shutdown; structured stages and correlation; local orchestration. **Gate:** a job is queued, claimed, completed, failed, cancelled, delivered twice, its worker crashed and recovered; API and worker run separately on your machine.

## 6. Rules carried in
- ADR-0014 "Obligations for later phases": lock the account before creating jobs; set `core_status` in the same transaction as a job's final state; choose refund reasons from `parsing_started_at`; widen grants by migration.
- ADR-0005: refund and charge table; concurrency caps and submission rate limits (values set after resource tests); you can see your own ledger entries through the usage endpoint.
- ADR-0006: cleanup steps and a sweeper execute `cleanup_steps`; purge of old ledger entries.
- A duplicate queue message must not start a second execution (Doc 03 s7.3); claim on `state` and `state_version`.
- Migrations stay compatible with the previous release. Redis holds only identifiers (Doc 04 s5).

## 7. Open items
KI-03 (frontend type generation, decide with the first endpoints), KI-09, KI-19 (rate limiting), KI-22 and KI-23 (account deletion), KI-24, KI-25. Endpoint work means OpenAPI, its contract test and `api/errors.py` mappings for the Phase 4 errors.

## 8. End of Phase 5
The same package as before, then stop for approval.
