"""Statements for the job lifecycle (ADR-0015). Every one that changes a job is a compare-and-set.

A statement says "only if the row is still in the state I expect" and returns what it changed, so a
worker that lost a race or its lease finds out from an empty result instead of overwriting someone
else's work. Times come from the database clock, never from a worker's.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.orm import Session

from app.persistence.models import (
    ACTIVE_JOB_STATES,
    CORE_FAILED,
    CORE_PENDING,
    CORE_RUNNING,
    ERROR_WORKER_SHUTDOWN,
    JOB_KIND_ANALYSIS,
    JOB_QUEUED,
    KIND_REFUND,
    REASON_PLATFORM_FAILURE,
    AnalysisRun,
    DispatchOutbox,
    Job,
    JobAttempt,
    RepositorySource,
    UsageEvent,
)

RUNNING_STATES = ("running", "cancel_requested")
FIRST_STAGE = "acquiring"


@dataclass(frozen=True)
class ClaimedRow:
    id: UUID
    run_id: UUID
    kind: str
    max_attempts: int
    correlation_id: str | None


@dataclass(frozen=True)
class ExpiredAttempt:
    attempt_id: UUID
    job_id: UUID
    run_id: UUID
    owner_id: UUID
    started_at: datetime


def find_job(session: Session, job_id: UUID) -> Job | None:
    return session.get(Job, job_id)


def job_state(session: Session, job_id: UUID) -> str | None:
    return session.scalar(select(Job.state).where(Job.id == job_id))


def claim_job(session: Session, job_id: UUID) -> ClaimedRow | None:
    """queued -> running, only if it is still queued and any retry delay has passed.

    A second message for the same job finds it already running and gets nothing back.
    """
    row = session.execute(
        update(Job)
        .where(
            Job.id == job_id,
            Job.state == JOB_QUEUED,
            or_(Job.not_before.is_(None), Job.not_before <= func.now()),
        )
        .values(
            state="running",
            stage=FIRST_STAGE,
            state_version=Job.state_version + 1,
            not_before=None,
            updated_at=func.now(),
        )
        .returning(Job.id, Job.run_id, Job.kind, Job.max_attempts, Job.correlation_id)
        .execution_options(synchronize_session=False)
    ).one_or_none()
    if row is None:
        return None
    return ClaimedRow(row.id, row.run_id, row.kind, row.max_attempts, row.correlation_id)


def start_run(session: Session, run_id: UUID) -> UUID | None:
    """Mark the run as running (once) and return its owner, or None if it cannot run."""
    return session.scalar(
        update(AnalysisRun)
        .where(AnalysisRun.id == run_id, AnalysisRun.core_status.in_((CORE_PENDING, CORE_RUNNING)))
        .values(
            core_status=CORE_RUNNING, started_at=func.coalesce(AnalysisRun.started_at, func.now())
        )
        .returning(AnalysisRun.owner_id)
        .execution_options(synchronize_session=False)
    )


def run_owner(session: Session, run_id: UUID) -> UUID | None:
    return session.scalar(select(AnalysisRun.owner_id).where(AnalysisRun.id == run_id))


def next_attempt_number(session: Session, job_id: UUID) -> int:
    top = session.scalar(
        select(func.coalesce(func.max(JobAttempt.attempt_number), 0)).where(
            JobAttempt.job_id == job_id
        )
    )
    return int(top or 0) + 1


def attempts_used(session: Session, job_id: UUID) -> int:
    """Attempts that count against the job's limit: a release on shutdown does not."""
    count = session.scalar(
        select(func.count())
        .select_from(JobAttempt)
        .where(
            JobAttempt.job_id == job_id,
            or_(
                JobAttempt.error_code.is_(None),
                JobAttempt.error_code != ERROR_WORKER_SHUTDOWN,
            ),
        )
    )
    return int(count or 0)


def open_attempt(
    session: Session, *, job_id: UUID, number: int, worker_id: str, lease: timedelta
) -> UUID:
    attempt = JobAttempt(
        job_id=job_id,
        attempt_number=number,
        worker_id=worker_id,
        lease_expires_at=func.now() + lease,
    )
    session.add(attempt)
    session.flush()
    return attempt.id


def renew_lease(session: Session, attempt_id: UUID, lease: timedelta) -> bool:
    """False when the attempt has ended or been taken away: the caller must stop at once."""
    renewed = session.scalar(
        update(JobAttempt)
        .where(JobAttempt.id == attempt_id, JobAttempt.finished_at.is_(None))
        .values(heartbeat_at=func.now(), lease_expires_at=func.now() + lease)
        .returning(JobAttempt.id)
        .execution_options(synchronize_session=False)
    )
    return renewed is not None


def close_attempt(
    session: Session, attempt_id: UUID, *, outcome: str, error_code: str | None
) -> bool:
    closed = session.scalar(
        update(JobAttempt)
        .where(JobAttempt.id == attempt_id, JobAttempt.finished_at.is_(None))
        .values(finished_at=func.now(), outcome=outcome, error_code=error_code)
        .returning(JobAttempt.id)
        .execution_options(synchronize_session=False)
    )
    return closed is not None


def set_stage(session: Session, job_id: UUID, stage: str) -> bool:
    changed = session.scalar(
        update(Job)
        .where(Job.id == job_id, Job.state == "running")
        .values(stage=stage, state_version=Job.state_version + 1, updated_at=func.now())
        .returning(Job.id)
        .execution_options(synchronize_session=False)
    )
    return changed is not None


def mark_parsing_started(session: Session, run_id: UUID) -> None:
    session.execute(
        update(AnalysisRun)
        .where(AnalysisRun.id == run_id)
        .values(parsing_started_at=func.coalesce(AnalysisRun.parsing_started_at, func.now()))
        .execution_options(synchronize_session=False)
    )


def parsing_started(session: Session, run_id: UUID) -> bool:
    return bool(
        session.scalar(
            select(AnalysisRun.parsing_started_at.is_not(None)).where(AnalysisRun.id == run_id)
        )
    )


def record_commit(session: Session, run_id: UUID, commit: str) -> bool:
    changed = session.scalar(
        update(AnalysisRun)
        .where(AnalysisRun.id == run_id, AnalysisRun.core_status == CORE_RUNNING)
        .values(resolved_commit=commit)
        .returning(AnalysisRun.id)
        .execution_options(synchronize_session=False)
    )
    return changed is not None


def has_commit(session: Session, run_id: UUID) -> bool:
    return bool(
        session.scalar(
            select(AnalysisRun.resolved_commit.is_not(None)).where(AnalysisRun.id == run_id)
        )
    )


def finish_job(session: Session, job_id: UUID, *, state: str, error_code: str | None) -> bool:
    """running or cancel_requested -> a final state."""
    changed = session.scalar(
        update(Job)
        .where(Job.id == job_id, Job.state.in_(RUNNING_STATES))
        .values(
            state=state,
            error_code=error_code,
            finished_at=func.now(),
            state_version=Job.state_version + 1,
            updated_at=func.now(),
        )
        .returning(Job.id)
        .execution_options(synchronize_session=False)
    )
    return changed is not None


def finish_orphan_cancellation(session: Session, job_id: UUID) -> bool:
    """A cancel requested while nothing holds the job: it is over."""
    changed = session.scalar(
        update(Job)
        .where(
            Job.id == job_id,
            Job.state == "cancel_requested",
            ~exists().where(JobAttempt.job_id == Job.id, JobAttempt.finished_at.is_(None)),
        )
        .values(
            state="cancelled",
            finished_at=func.now(),
            state_version=Job.state_version + 1,
            updated_at=func.now(),
        )
        .returning(Job.id)
        .execution_options(synchronize_session=False)
    )
    return changed is not None


def requeue_job(
    session: Session, job_id: UUID, *, delay: timedelta, error_code: str | None
) -> bool:
    """running -> queued, to be claimed again after ``delay``."""
    changed = session.scalar(
        update(Job)
        .where(Job.id == job_id, Job.state == "running")
        .values(
            state=JOB_QUEUED,
            stage="queued",
            error_code=error_code,
            not_before=func.now() + delay,
            state_version=Job.state_version + 1,
            updated_at=func.now(),
        )
        .returning(Job.id)
        .execution_options(synchronize_session=False)
    )
    return changed is not None


def set_run_status(session: Session, run_id: UUID, status: str, *, completed: bool = False) -> None:
    values: dict[str, object] = {"core_status": status}
    if completed:
        values["completed_at"] = func.now()
    session.execute(
        update(AnalysisRun)
        .where(AnalysisRun.id == run_id)
        .values(**values)
        .execution_options(synchronize_session=False)
    )


def request_cancel(session: Session, job_id: UUID) -> bool:
    """queued or running -> cancel_requested. False if it was neither (already asked, or over)."""
    changed = session.scalar(
        update(Job)
        .where(Job.id == job_id, Job.state.in_(("queued", "running")))
        .values(
            state="cancel_requested",
            cancel_requested_at=func.now(),
            state_version=Job.state_version + 1,
            updated_at=func.now(),
        )
        .returning(Job.id)
        .execution_options(synchronize_session=False)
    )
    return changed is not None


def expired_attempts(session: Session, *, limit: int) -> Sequence[ExpiredAttempt]:
    """Attempts whose lease ran out: their worker is gone or stuck."""
    rows = session.execute(
        select(
            JobAttempt.id,
            JobAttempt.job_id,
            Job.run_id,
            AnalysisRun.owner_id,
            JobAttempt.started_at,
        )
        .join(Job, Job.id == JobAttempt.job_id)
        .join(AnalysisRun, AnalysisRun.id == Job.run_id)
        .where(JobAttempt.finished_at.is_(None), JobAttempt.lease_expires_at < func.now())
        .order_by(JobAttempt.lease_expires_at)
        .limit(limit)
        .with_for_update(skip_locked=True, of=JobAttempt)
    ).all()
    return [ExpiredAttempt(r.id, r.job_id, r.run_id, r.owner_id, r.started_at) for r in rows]


def attempt_overran(session: Session, attempt_id: UUID, *, max_runtime: timedelta) -> bool:
    return bool(
        session.scalar(
            select(JobAttempt.started_at < func.now() - max_runtime).where(
                JobAttempt.id == attempt_id
            )
        )
    )


def orphan_cancellations(session: Session, *, limit: int) -> Sequence[tuple[UUID, UUID, UUID]]:
    """(job, run, owner) of jobs that were asked to cancel while no worker holds them."""
    rows = session.execute(
        select(Job.id, Job.run_id, AnalysisRun.owner_id)
        .join(AnalysisRun, AnalysisRun.id == Job.run_id)
        .where(
            Job.state == "cancel_requested",
            ~exists().where(JobAttempt.job_id == Job.id, JobAttempt.finished_at.is_(None)),
        )
        .limit(limit)
        .with_for_update(skip_locked=True, of=Job)
    ).all()
    return [(r.id, r.run_id, r.owner_id) for r in rows]


# --- dispatch -----------------------------------------------------------------------------------


def add_outbox(session: Session, job_id: UUID, *, delay: timedelta | None = None) -> None:
    session.add(DispatchOutbox(job_id=job_id, available_at=func.now() + (delay or timedelta(0))))
    session.flush()


@dataclass(frozen=True)
class DueMessage:
    outbox_id: UUID
    job_id: UUID
    correlation_id: str | None
    publish_attempts: int
    job_state: str


def due_messages(session: Session, *, limit: int) -> Sequence[DueMessage]:
    rows = session.execute(
        select(
            DispatchOutbox.id,
            DispatchOutbox.job_id,
            Job.correlation_id,
            DispatchOutbox.publish_attempts,
            Job.state,
        )
        .join(Job, Job.id == DispatchOutbox.job_id)
        .where(DispatchOutbox.published_at.is_(None), DispatchOutbox.available_at <= func.now())
        .order_by(DispatchOutbox.available_at)
        .limit(limit)
        .with_for_update(skip_locked=True, of=DispatchOutbox)
    ).all()
    return [DueMessage(r[0], r[1], r[2], r[3], r[4]) for r in rows]


def mark_published(session: Session, outbox_id: UUID, *, skipped: bool = False) -> None:
    session.execute(
        update(DispatchOutbox)
        .where(DispatchOutbox.id == outbox_id)
        .values(
            published_at=func.now(),
            publish_attempts=DispatchOutbox.publish_attempts + 1,
            last_error_code="SKIPPED_NOT_QUEUED" if skipped else None,
        )
        .execution_options(synchronize_session=False)
    )


def mark_publish_failed(
    session: Session, outbox_id: UUID, *, error_code: str, retry_in: timedelta
) -> None:
    session.execute(
        update(DispatchOutbox)
        .where(DispatchOutbox.id == outbox_id)
        .values(
            publish_attempts=DispatchOutbox.publish_attempts + 1,
            last_error_code=error_code,
            available_at=func.now() + retry_in,
        )
        .execution_options(synchronize_session=False)
    )


def stale_queued_jobs(session: Session, *, older_than: timedelta, limit: int) -> Sequence[UUID]:
    """Queued jobs whose last message was published long ago and which nobody has claimed.

    This is what finds a job whose message Redis lost. Publishing again is safe: a claim only
    succeeds once.
    """
    last_published = (
        select(func.max(DispatchOutbox.published_at))
        .where(DispatchOutbox.job_id == Job.id)
        .scalar_subquery()
    )
    unpublished = exists().where(
        DispatchOutbox.job_id == Job.id, DispatchOutbox.published_at.is_(None)
    )
    rows = session.scalars(
        select(Job.id)
        .where(
            Job.state == JOB_QUEUED,
            or_(Job.not_before.is_(None), Job.not_before <= func.now()),
            ~unpublished,
            last_published < func.now() - older_than,
        )
        .limit(limit)
        .with_for_update(skip_locked=True, of=Job)
    ).all()
    return list(rows)


# --- admission ----------------------------------------------------------------------------------


def count_active_jobs_of_owner(session: Session, owner_id: UUID) -> int:
    count = session.scalar(
        select(func.count())
        .select_from(Job)
        .join(AnalysisRun, AnalysisRun.id == Job.run_id)
        .where(
            AnalysisRun.owner_id == owner_id,
            # Graph jobs are the platform's upkeep: they never count against a limit (ADR-0019).
            Job.kind == JOB_KIND_ANALYSIS,
            Job.state.in_(ACTIVE_JOB_STATES),
        )
    )
    return int(count or 0)


def count_active_jobs(session: Session) -> int:
    count = session.scalar(
        select(func.count())
        .select_from(Job)
        .where(Job.kind == JOB_KIND_ANALYSIS, Job.state.in_(ACTIVE_JOB_STATES))
    )
    return int(count or 0)


def retry_at_of(session: Session, job_id: UUID) -> datetime | None:
    return session.scalar(select(Job.not_before).where(Job.id == job_id))


def latest_job_of_run(session: Session, run_id: UUID) -> Job | None:
    """The run's analysis job: graph jobs are reported through the graph's status."""
    return session.scalars(
        select(Job)
        .where(Job.run_id == run_id, Job.kind == JOB_KIND_ANALYSIS)
        .order_by(Job.created_at.desc(), Job.id)
        .limit(1)
    ).first()


def latest_jobs_by_run(session: Session, run_ids: Sequence[UUID]) -> dict[UUID, Job]:
    """The newest analysis job of each run, in one query."""
    if not run_ids:
        return {}
    rows = session.scalars(
        select(Job)
        .ext(distinct_on(Job.run_id))
        .where(Job.run_id.in_(run_ids), Job.kind == JOB_KIND_ANALYSIS)
        .order_by(Job.run_id, Job.created_at.desc(), Job.id)
    ).all()
    return {job.run_id: job for job in rows}


def run_config(session: Session, run_id: UUID) -> dict[str, object]:
    config = session.scalar(select(AnalysisRun.config).where(AnalysisRun.id == run_id))
    return dict(config or {})


def run_source_id(session: Session, run_id: UUID) -> UUID | None:
    return session.scalar(select(AnalysisRun.source_id).where(AnalysisRun.id == run_id))


def recent_repository_failures(
    session: Session, user_id: UUID, repository_key: str, *, window: timedelta
) -> tuple[int, datetime | None, datetime]:
    """(failed runs, latest failure, database now) for failures that were not the platform's.

    Keyed by the repository's name, so deleting it and adding it again does not reset the count.
    """
    platform_refund = (
        select(UsageEvent.id)
        .where(
            UsageEvent.run_id == AnalysisRun.id,
            UsageEvent.kind == KIND_REFUND,
            UsageEvent.reason == REASON_PLATFORM_FAILURE,
        )
        .exists()
    )
    count, latest, now = session.execute(
        select(func.count(), func.max(Job.finished_at), func.now())
        .select_from(Job)
        .join(AnalysisRun, AnalysisRun.id == Job.run_id)
        .join(RepositorySource, RepositorySource.id == AnalysisRun.source_id)
        .where(
            RepositorySource.owner_id == user_id,
            RepositorySource.full_name_key == repository_key,
            AnalysisRun.core_status == CORE_FAILED,
            Job.state == "failed",
            Job.finished_at > func.now() - window,
            ~platform_refund,
        )
    ).one()
    return count, latest, now
