"""Reading a job's status and asking for it to be cancelled (Doc 04 s7.2 and s7.3).

The API only records the request; the worker ends the job at its next checkpoint (or the
supervisor does, if no worker holds it). So "cancel_requested" is honest: it is not "cancelled".
"""

import logging
from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.accounts import Account
from app.application.errors import ResourceNotFoundError
from app.application.ownership import ensure_owner
from app.application.store import store_errors
from app.persistence import analyses, jobs
from app.persistence.database import Database
from app.persistence.models import JOB_KIND_GRAPH, TERMINAL_JOB_STATES, AnalysisRun, Job

logger = logging.getLogger(__name__)

# What a person is told. Codes are stored; these are the only words they become.
FAILURE_MESSAGES: dict[str, str] = {
    "PIPELINE_NOT_AVAILABLE": "This kind of analysis is not available yet. Nothing was charged.",
    "WORKER_LOST": "The analysis was interrupted on our side. Nothing was charged.",
    "JOB_TIMEOUT": "The analysis took longer than the time allowed.",
    "INTERNAL_ERROR": "The analysis failed because of a problem on our side. Nothing was charged.",
    "NO_COMMIT_RECORDED": "The analysis ended without recording which commit it examined.",
    "REPOSITORY_NOT_ACCESSIBLE": (
        "GitHub would not give us this repository. It may not exist, or it is private and your "
        "connected GitHub account does not include it."
    ),
    "REVISION_NOT_FOUND": (
        "That branch, tag or commit was not found (an empty repository has none)."
    ),
    "REPOSITORY_TOO_LARGE": "The repository is larger than this service accepts.",
    "TOO_MANY_FILES": "The repository has more files than this service accepts.",
    "ACQUISITION_TIMEOUT": "Copying the repository took longer than the time allowed.",
    "REPOSITORY_CHANGED": (
        "A different repository now has this name. Delete the old analyses and submit it again."
    ),
    "GITHUB_UNAVAILABLE": "GitHub could not be reached. Nothing was charged.",
    "ACQUISITION_FAILED": "The repository could not be copied. Nothing was charged.",
    "GIT_NOT_AVAILABLE": "This server cannot copy repositories at the moment. Nothing was charged.",
    "PARSER_NOT_AVAILABLE": "This server cannot analyse code at the moment. Nothing was charged.",
}
# A graph job never affects the analysis or its quota, and says so.
GRAPH_FAILURE_MESSAGE = "The graph could not be built. The analysis itself is not affected."
DEFAULT_FAILURE_MESSAGE = "The analysis could not be completed."


@dataclass(frozen=True)
class JobFailure:
    code: str
    message: str


@dataclass(frozen=True)
class JobStatus:
    id: UUID
    analysis_id: UUID
    kind: str
    state: str
    stage: str
    # Always None until a stage can report real progress: no invented percentages (Doc 03 s1).
    progress: None
    cancel_requested: bool
    attempt: int
    max_attempts: int
    started_at: datetime | None
    updated_at: datetime
    finished_at: datetime | None
    retry_at: datetime | None
    failure: JobFailure | None
    correlation_id: str | None


@dataclass(frozen=True)
class CancelResult:
    accepted: bool  # False when it was already asked for, or already over
    status: JobStatus


class JobService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def get_status(self, account: Account, job_id: UUID) -> JobStatus:
        with store_errors(), self._database.transaction() as session:
            job, run = _owned(session, account, job_id)
            return _status(session, job, run)

    def request_cancel(self, account: Account, job_id: UUID) -> CancelResult:
        """Idempotent. Never says it is cancelled: only the worker can end a running job."""
        with store_errors(), self._database.transaction() as session:
            _owned(session, account, job_id)
            accepted = jobs.request_cancel(session, job_id)
            session.expire_all()
            job, run = _owned(session, account, job_id)
            return CancelResult(accepted, _status(session, job, run))


def _owned(session: Session, account: Account, job_id: UUID) -> tuple[Job, AnalysisRun]:
    job = jobs.find_job(session, job_id)
    if job is None:
        raise ResourceNotFoundError
    run = analyses.find_run(session, job.run_id)
    if run is None:
        raise ResourceNotFoundError
    ensure_owner(account, run.owner_id)
    if run.deleted_at is not None:
        raise ResourceNotFoundError
    return job, run


def _status(session: Session, job: Job, run: AnalysisRun) -> JobStatus:
    failure = None
    if job.state == "failed" and job.error_code is not None:
        failure = JobFailure(
            job.error_code,
            GRAPH_FAILURE_MESSAGE
            if job.kind == JOB_KIND_GRAPH
            else FAILURE_MESSAGES.get(job.error_code, DEFAULT_FAILURE_MESSAGE),
        )
    return JobStatus(
        id=job.id,
        analysis_id=job.run_id,
        kind=job.kind,
        state=job.state,
        stage=job.stage,
        progress=None,
        cancel_requested=job.cancel_requested_at is not None,
        attempt=jobs.attempts_used(session, job.id),
        max_attempts=job.max_attempts,
        started_at=run.started_at,
        updated_at=job.updated_at,
        finished_at=job.finished_at,
        retry_at=job.not_before if job.state == "queued" else None,
        failure=failure,
        correlation_id=job.correlation_id,
    )


def is_terminal(state: str) -> bool:
    return state in TERMINAL_JOB_STATES
