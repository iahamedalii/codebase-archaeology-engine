"""``python -m app.workers.rehearse``: watch the job lifecycle with a real worker (development).

Submits one rehearsal run through the real submission path (quota, admission, dispatch record),
then follows the job until it ends. A worker must be running in another terminal
(``python scripts/dev.py worker``). Nothing here analyses a repository: it exists so a person can
see queue, claim, stages, retry, cancel and failure happen, and check the numbers in the ledger.

Refuses to run unless ``CAE_ENV=development``.
"""

import argparse
import sys
import time
from uuid import UUID, uuid4

from app.application.accounts import AccountService
from app.application.analyses import AnalysisService, RepositoryRef
from app.application.jobs import JobService, is_terminal
from app.application.quota import QuotaService
from app.application.usage import UsageService
from app.auth.identity import Identity
from app.composition import build_admission, build_quota_policies
from app.config import load_settings
from app.persistence.database import Database
from app.version import ENGINE_VERSION
from app.workers.rehearsal import OUTCOMES

REHEARSAL_SUBJECT = UUID("00000000-0000-4000-8000-000000000005")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.workers.rehearse")
    parser.add_argument("--outcome", choices=OUTCOMES, default="complete")
    parser.add_argument("--stage-seconds", type=float, default=1.0)
    parser.add_argument(
        "--cancel-after", type=float, default=None, help="seconds before cancelling"
    )
    args = parser.parse_args(argv)

    settings = load_settings()
    if not settings.rehearsal_allowed:
        sys.exit("Rehearsals run only with CAE_ENV=development.")
    if settings.runtime_database_url is None:
        sys.exit("Set CAE_DATABASE_URL first.")

    database = Database(settings.runtime_database_url)
    try:
        account = AccountService(database).resolve(
            Identity(
                subject=REHEARSAL_SUBJECT, provider="github", email=None, display_name="Rehearsal"
            )
        )
        quota = QuotaService(database, build_quota_policies(settings))
        service = AnalysisService(
            database,
            quota,
            engine_version=ENGINE_VERSION,
            # No cooldown: rehearsals fail on purpose.
            admission=build_admission(settings, None, cooldown=False),
            job_max_attempts=settings.job_max_attempts,
            run_config={
                "rehearsal": True,
                "outcome": args.outcome,
                "stage_seconds": args.stage_seconds,
            },
        )
        submission = service.submit(
            account, RepositoryRef("rehearsal", "demo"), idempotency_key=uuid4().hex, reanalyze=True
        )
        print(
            f"submitted: {submission.outcome.value}  run={submission.run_id}  "
            f"job={submission.job_id}"
        )
        if submission.job_id is None:
            return 1
        jobs = JobService(database)
        started = time.monotonic()
        cancelled = False
        last = ""
        while True:
            status = jobs.get_status(account, submission.job_id)
            line = (
                f"state={status.state:<16} stage={status.stage:<16} "
                f"attempt={status.attempt}/{status.max_attempts}"
                + (f" retry_at={status.retry_at:%H:%M:%S}" if status.retry_at else "")
            )
            if line != last:
                print(f"  {time.monotonic() - started:5.1f}s  {line}")
                last = line
            if is_terminal(status.state):
                break
            if (
                args.cancel_after is not None
                and not cancelled
                and time.monotonic() - started >= args.cancel_after
            ):
                jobs.request_cancel(account, submission.job_id)
                print("  cancel requested")
                cancelled = True
            time.sleep(0.5)
        if status.failure is not None:
            print(f"failure: {status.failure.code}: {status.failure.message}")
        run = service.get_run(account, submission.run_id)
        print(f"run status: {run.core_status}  commit: {run.resolved_commit}")
        overview = UsageService(database, quota).overview(account)
        print(
            f"quota: {overview.quota.used}/{overview.quota.limit} used in the last "
            f"{overview.window_hours} h"
        )
        for entry in overview.entries[:6]:
            print(f"  ledger  {entry.kind:<12} {entry.reason}")
        return 0
    finally:
        database.dispose()


if __name__ == "__main__":
    sys.exit(main())
