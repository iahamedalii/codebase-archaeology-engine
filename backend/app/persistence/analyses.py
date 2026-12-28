"""Queries on repository sources, analysis runs and their jobs. Soft-deleted rows stay hidden."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.orm import Session

from app.persistence.base import Base
from app.persistence.models import (
    ACTIVE_JOB_STATES,
    CORE_COMPLETED,
    CORE_PENDING,
    CORE_RUNNING,
    JOB_KIND_ANALYSIS,
    AnalysisRun,
    Job,
    RepositorySource,
)


def insert(session: Session, row: Base) -> None:
    """Write one row now. Explicit, so that a parent always exists before its children."""
    session.add(row)
    session.flush()


def find_live_source(
    session: Session, *, owner_id: UUID, host: str, full_name_key: str
) -> RepositorySource | None:
    query = select(RepositorySource).where(
        RepositorySource.owner_id == owner_id,
        RepositorySource.host == host,
        RepositorySource.full_name_key == full_name_key,
        RepositorySource.deleted_at.is_(None),
    )
    return session.scalars(query).one_or_none()


def find_source(session: Session, source_id: UUID) -> RepositorySource | None:
    query = select(RepositorySource).where(
        RepositorySource.id == source_id, RepositorySource.deleted_at.is_(None)
    )
    return session.scalars(query).one_or_none()


def find_run(session: Session, run_id: UUID) -> AnalysisRun | None:
    """The run, whoever owns it. Callers must apply the ownership rule."""
    query = select(AnalysisRun).where(AnalysisRun.id == run_id, AnalysisRun.deleted_at.is_(None))
    return session.scalars(query).one_or_none()


def list_runs(
    session: Session, *, owner_id: UUID, limit: int, after: tuple[datetime, UUID] | None = None
) -> Sequence[AnalysisRun]:
    """Newest first. ``after`` is the (creation time, id) of the last run already seen."""
    query = (
        select(AnalysisRun)
        .where(AnalysisRun.owner_id == owner_id, AnalysisRun.deleted_at.is_(None))
        .order_by(AnalysisRun.created_at.desc(), AnalysisRun.id)
        .limit(limit)
    )
    if after is not None:
        moment, run_id = after
        query = query.where(
            or_(
                AnalysisRun.created_at < moment,
                and_(AnalysisRun.created_at == moment, AnalysisRun.id > run_id),
            )
        )
    return session.scalars(query).all()


def find_active_run(session: Session, *, owner_id: UUID, request_key: str) -> AnalysisRun | None:
    query = select(AnalysisRun).where(
        AnalysisRun.owner_id == owner_id,
        AnalysisRun.request_key == request_key,
        AnalysisRun.core_status.in_((CORE_PENDING, CORE_RUNNING)),
        AnalysisRun.deleted_at.is_(None),
    )
    return session.scalars(query).one_or_none()


def find_completed_run(session: Session, *, owner_id: UUID, request_key: str) -> AnalysisRun | None:
    """The newest finished run for an identical request."""
    query = (
        select(AnalysisRun)
        .where(
            AnalysisRun.owner_id == owner_id,
            AnalysisRun.request_key == request_key,
            AnalysisRun.core_status == CORE_COMPLETED,
            AnalysisRun.deleted_at.is_(None),
        )
        .order_by(AnalysisRun.created_at.desc())
        .limit(1)
    )
    return session.scalar(query)


def find_retry_of(session: Session, run_id: UUID) -> AnalysisRun | None:
    query = select(AnalysisRun).where(
        AnalysisRun.retry_of_run_id == run_id, AnalysisRun.deleted_at.is_(None)
    )
    return session.scalars(query).one_or_none()


def retried_run_ids(session: Session, run_ids: Sequence[UUID]) -> set[UUID]:
    query = select(AnalysisRun.retry_of_run_id).where(
        AnalysisRun.retry_of_run_id.in_(run_ids), AnalysisRun.deleted_at.is_(None)
    )
    return {run_id for run_id in session.scalars(query) if run_id is not None}


def run_ids_of_source(session: Session, source_id: UUID) -> Sequence[UUID]:
    """Every run of a source, including ones already hidden: their other stores still need work."""
    query = select(AnalysisRun.id).where(AnalysisRun.source_id == source_id)
    return session.scalars(query).all()


def has_active_job(
    session: Session, run_ids: Sequence[UUID], *, analysis_only: bool = False
) -> bool:
    if not run_ids:
        return False
    query = select(Job.id).where(Job.run_id.in_(run_ids), Job.state.in_(ACTIVE_JOB_STATES))
    if analysis_only:
        query = query.where(Job.kind == JOB_KIND_ANALYSIS)
    return session.scalar(query.limit(1)) is not None


def hide_runs(session: Session, run_ids: Sequence[UUID]) -> None:
    # Only deleted_at: the API's database role may not change any other column of a run.
    if run_ids:
        session.execute(
            update(AnalysisRun)
            .where(AnalysisRun.id.in_(run_ids), AnalysisRun.deleted_at.is_(None))
            .values(deleted_at=func.now())
        )


def hide_source(session: Session, source_id: UUID) -> None:
    session.execute(
        update(RepositorySource)
        .where(RepositorySource.id == source_id, RepositorySource.deleted_at.is_(None))
        .values(deleted_at=func.now())
    )
