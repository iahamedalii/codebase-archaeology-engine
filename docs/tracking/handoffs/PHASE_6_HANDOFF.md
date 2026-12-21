# Phase 6 handoff: repository acquisition

Prepared 2026-12-17 at the end of Phase 5. **Phase 6 is not authorized by this document**, and Phase 5 is not approved until you say so. If your verification leads to fixes, use the snapshot that contains them.

## 1. Read first
This file; `docs/09_Project_Status_and_Continuity.md`; `tracking/phase-reports/PHASE_5_REPORT.md`; ADR-0015 (the lifecycle you will plug into), ADR-0014, ADR-0003, ADR-0005, ADR-0006, ADR-0011; Document 03 s4.2, s5, s6, s8; Document 04 s7.1, s10.2, s10.4; Document 07 steps 3 and 9 and s3; Document 06 s9. The source ZIP is the implementation; this is the map.

## 2. Starting state
- Phases 0 to 4 approved; Phase 5 implemented and, when you start Phase 6, verified and approved.
- Schema at Alembic `0003`. Live: the API on Render (free, demo tier), the frontend on Cloudflare, Supabase Auth and Postgres. **No worker, no hosted Redis, no GitHub App** exist.
- Locally: `python scripts/dev.py db`, `redis`, `migrate`, `worker`, `rehearse`, `check`.
- You run all tests (D-043). The builder may run `alembic` on a throwaway PostgreSQL and a throwaway `redis-server` only if you grant it again (D-055 was for Phase 5): ask.

## 3. What Phase 5 left ready for acquisition
| Piece | Where |
|---|---|
| Job lifecycle, retries, cancel, recovery, refunds | `app/application/job_lifecycle.py`, `job_runner.py` |
| A handler is a function `(JobContext) -> None`; register it for kind `analysis` | `app/workers/runtime.py` `default_registry`; replace the rehearsal for production |
| Handler API: `enter_stage` (first call to `parsing` starts the charged phase), `checkpoint`, `record_commit` | `JobContext` |
| Errors a handler raises: `TransientJobError(code)` (retried), `PermanentJobError(code, user_caused=)` | `job_errors.py` |
| Failure messages shown to people | `FAILURE_MESSAGES` in `application/jobs.py` |
| Temporary workspace cleanup, one directory per run id under `CAE_WORKSPACE_ROOT` | `integrations/workspace.py` |
| Submission, retry, delete, usage, cancel endpoints; `POST /analyses` off by default | `api/v1/` |
| Limits as configuration | `config/settings.py` (job timing, admission) |
| Rehearsal scaffolding to replace (KI-27) | `app/workers/rehearsal.py`, `rehearse.py` |

## 4. Settle before any Phase 6 code
1. **Worker hosting and Redis (D-050, KI-29).** Decide where the worker runs and which Redis. Verify current prices; any cost needs your approval (D-029). Measured memory for clone and parse does not exist yet: either approve the cheapest option (Render Starter, $7/month, 512 MB) to measure, or measure locally first with Docker memory limits.
2. **Proxy-chain procedure (KI-09, D-053).** Run `docs/setup/DEPLOYMENT.md` section 8 on the live API before submission opens to real users; per-IP limits depend on it.
3. **GitHub App.** Creation is guided and needs you (Doc 07 step 3). Installation ownership validation is mandatory (D-014/AM-05; design ADR at phase start, P-013). Distinguish GitHub login from GitHub App authorization.
4. **The submission input.** AM-12 left the body as `repository: {owner, name}`; Phase 6 replaces it with a public URL and a picker, with SSRF defenses (P-010, P-011 are resolved; SI-12 design ADR is not written).
5. **The `cae_worker` role** (`backend/sql/worker_role.sql`) is created when a worker first deploys; the migration grants are already in place.

## 5. Scope and gate (Document 06 s9)
Public GitHub URL acquisition; GitHub App install flow, repository picker and private acquisition; revision resolution (default branch, branch, tag, commit); bounded clone and history; temporary workspace; inventory and exclusion rules; submodule and LFS detection; SSRF defenses; resource limits; cleanup; acquisition coverage metadata. **Gate:** controlled public, private and invalid repositories tested; commit resolution recorded; exclusions and cleanup verified; repository code is not executed.

## 6. Rules carried in
- ADR-0014 obligations: `parsing` begins only when real analysis work starts; a failure before it is the user's (capped refund) when user-caused; platform faults are always refunded.
- ADR-0003: snippet selection and secret redaction are defined with analysis (Phase 7), but acquisition must not retain whole files beyond the workspace.
- ADR-0006: cleanup after success, failure, cancellation and crash; the cleanup executor already removes workspaces by run id.
- A handler must call `checkpoint()` often and `enter_stage()` at each stage; clone and parse must be killable on Linux (forking worker) and bounded on Windows.
- Never execute repository code; treat every path, name and message as untrusted.
- Migrations stay compatible with the previous release.

- Lesson from Phase 5 verification: `pytest` turns warnings into errors (`filterwarnings = ["error"]`). Run any ad-hoc smoke script with `python -W error`, and close every `Database`, Redis client and app a test or script creates.

## 7. Open items
KI-09, KI-13, KI-19 (per-IP), KI-20, KI-22 and KI-23 (account deletion), KI-27 to KI-34, KI-03.

## 8. End of Phase 6
The same package as before, then stop for approval.
