"""Graph projections and the rows a graph is built from (ADR-0019).

PostgreSQL is the record of what a run contains and of where its graph stands. Queries that find
work for the sweeper skip hidden runs and runs that already have a graph job.
"""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import case, exists, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.persistence.models import (
    ACTIVE_JOB_STATES,
    CORE_COMPLETED,
    JOB_KIND_GRAPH,
    AnalysisFile,
    AnalysisImport,
    AnalysisRun,
    AnalysisSymbol,
    CleanupStep,
    DispatchOutbox,
    GraphProjection,
    Job,
)

PENDING = "pending"
WRITING = "writing"
VALIDATED = "validated"
FAILED = "failed"


@dataclass(frozen=True)
class GraphRows:
    files: list[tuple[UUID, bool]]  # (id, left out of analysis)
    symbols: list[tuple[UUID, UUID, UUID | None, str]]  # (id, file, parent, kind)
    imports: list[tuple[UUID, UUID]]  # (from file, to file)


@dataclass(frozen=True)
class NodeFacts:
    """What a node is, for showing. Names and paths are untrusted repository text."""

    id: UUID
    label: str
    kind: str
    name: str
    qualified_name: str | None
    path: str
    language: str | None
    line: int | None


def graph_rows(session: Session, run_id: UUID) -> GraphRows:
    files = session.execute(
        select(AnalysisFile.id, AnalysisFile.exclusion_reason.is_not(None))
        .where(AnalysisFile.run_id == run_id)
        .order_by(AnalysisFile.path)
    ).all()
    symbols = session.execute(
        select(
            AnalysisSymbol.id,
            AnalysisSymbol.file_id,
            AnalysisSymbol.parent_id,
            AnalysisSymbol.kind,
        )
        .where(AnalysisSymbol.run_id == run_id)
        .order_by(AnalysisSymbol.ordinal)
    ).all()
    imports = session.execute(
        select(AnalysisImport.file_id, AnalysisImport.target_file_id)
        .where(AnalysisImport.run_id == run_id, AnalysisImport.target_file_id.is_not(None))
        .order_by(AnalysisImport.ordinal)
    ).all()
    return GraphRows(
        [(row[0], bool(row[1])) for row in files],
        [(row[0], row[1], row[2], row[3]) for row in symbols],
        [(row[0], row[1]) for row in imports if row[1] is not None],
    )


def imports_without_edge(session: Session, run_id: UUID) -> dict[str, int]:
    """Imports that name no file of the run, by why."""
    rows = session.execute(
        select(AnalysisImport.resolution, func.count())
        .where(AnalysisImport.run_id == run_id, AnalysisImport.target_file_id.is_(None))
        .group_by(AnalysisImport.resolution)
        .order_by(AnalysisImport.resolution)
    ).all()
    return {str(row[0]): int(row[1]) for row in rows}


def node_facts(session: Session, run_id: UUID, ids: Collection[UUID]) -> dict[UUID, NodeFacts]:
    """The files and declarations of this run among ``ids``. Anything else is simply absent."""
    if not ids:
        return {}
    found: dict[UUID, NodeFacts] = {}
    for file in session.scalars(
        select(AnalysisFile).where(AnalysisFile.run_id == run_id, AnalysisFile.id.in_(ids))
    ):
        name = file.path.rsplit("/", 1)[-1]
        found[file.id] = NodeFacts(
            file.id, "file", "file", name, None, file.path, file.language, None
        )
    rows = session.execute(
        select(AnalysisSymbol, AnalysisFile.path, AnalysisFile.language)
        .join(AnalysisFile, AnalysisFile.id == AnalysisSymbol.file_id)
        .where(AnalysisSymbol.run_id == run_id, AnalysisSymbol.id.in_(ids))
    ).all()
    for symbol, path, language in rows:
        found[symbol.id] = NodeFacts(
            symbol.id,
            "symbol",
            symbol.kind,
            symbol.name,
            symbol.qualified_name,
            path,
            language,
            symbol.start_line,
        )
    return found


# --- where a graph stands ------------------------------------------------------------------------


def find_projection(session: Session, run_id: UUID, version: int) -> GraphProjection | None:
    query = select(GraphProjection).where(
        GraphProjection.run_id == run_id, GraphProjection.projection_version == version
    )
    return session.scalars(query).one_or_none()


def projections_by_run(
    session: Session, run_ids: Sequence[UUID], version: int
) -> dict[UUID, GraphProjection]:
    if not run_ids:
        return {}
    query = select(GraphProjection).where(
        GraphProjection.run_id.in_(run_ids), GraphProjection.projection_version == version
    )
    return {row.run_id: row for row in session.scalars(query)}


def set_projection(
    session: Session,
    run_id: UUID,
    version: int,
    *,
    status: str,
    error_code: str | None = None,
    node_count: int | None = None,
    edge_count: int | None = None,
    reset_repairs: bool = False,
    count_repair: bool = False,
) -> None:
    """Create the run's projection record, or move it to ``status``."""
    values: dict[str, Any] = {
        "status": status,
        "error_code": error_code,
        "node_count": node_count,
        "edge_count": edge_count,
    }
    changes: dict[str, Any] = {**values, "updated_at": func.now()}
    if reset_repairs:
        changes["auto_repairs"] = 0
        changes["checked_at"] = func.now()
    elif count_repair:
        changes["auto_repairs"] = GraphProjection.auto_repairs + 1
    statement = insert(GraphProjection).values(run_id=run_id, projection_version=version, **values)
    session.execute(
        statement.on_conflict_do_update(
            index_elements=["run_id", "projection_version"], set_=changes
        )
    )


def mark_lost(session: Session, run_id: UUID, version: int, error_code: str) -> None:
    """A validated graph that is no longer in Neo4j."""
    session.execute(
        update(GraphProjection)
        .where(
            GraphProjection.run_id == run_id,
            GraphProjection.projection_version == version,
            GraphProjection.status == VALIDATED,
        )
        .values(
            status=FAILED,
            error_code=error_code,
            node_count=None,
            edge_count=None,
            auto_repairs=0,
            updated_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )


def mark_checked(session: Session, run_ids: Collection[UUID], version: int) -> None:
    if not run_ids:
        return
    session.execute(
        update(GraphProjection)
        .where(GraphProjection.run_id.in_(run_ids), GraphProjection.projection_version == version)
        .values(checked_at=func.now())
        .execution_options(synchronize_session=False)
    )


# --- graph jobs ----------------------------------------------------------------------------------


def projectable_owner(session: Session, run_id: UUID) -> UUID | None:
    """The owner, if the run's results are complete and it has not been deleted."""
    return session.scalar(
        select(AnalysisRun.owner_id).where(
            AnalysisRun.id == run_id,
            AnalysisRun.core_status == CORE_COMPLETED,
            AnalysisRun.deleted_at.is_(None),
        )
    )


def active_graph_job(session: Session, run_id: UUID) -> Job | None:
    query = select(Job).where(
        Job.run_id == run_id, Job.kind == JOB_KIND_GRAPH, Job.state.in_(ACTIVE_JOB_STATES)
    )
    return session.scalars(query).one_or_none()


def runs_with_active_graph_job(session: Session, run_ids: Sequence[UUID]) -> set[UUID]:
    if not run_ids:
        return set()
    query = select(Job.run_id).where(
        Job.run_id.in_(run_ids), Job.kind == JOB_KIND_GRAPH, Job.state.in_(ACTIVE_JOB_STATES)
    )
    return set(session.scalars(query))


def add_graph_job(
    session: Session, run_id: UUID, *, max_attempts: int | None, correlation_id: str | None
) -> UUID:
    """Queue a graph job with its dispatch record. The caller holds the account lock."""
    job = Job(run_id=run_id, kind=JOB_KIND_GRAPH, correlation_id=correlation_id)
    if max_attempts is not None:
        job.max_attempts = max_attempts
    session.add(job)
    session.flush()
    session.add(DispatchOutbox(job_id=job.id))
    session.flush()
    return job.id


def request_cancel_of_graph_jobs(session: Session, run_ids: Sequence[UUID]) -> None:
    """Deleting a run stops its graph job; the worker (or the sweeper) ends it."""
    if not run_ids:
        return
    session.execute(
        update(Job)
        .where(
            Job.run_id.in_(run_ids),
            Job.kind == JOB_KIND_GRAPH,
            Job.state.in_(("queued", "running")),
        )
        .values(
            state="cancel_requested",
            cancel_requested_at=func.now(),
            state_version=Job.state_version + 1,
            updated_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )


# --- what the sweeper looks for ------------------------------------------------------------------


def _visible_and_idle() -> tuple[Any, ...]:
    """Completed, not deleted, and no graph job waiting or running."""
    busy = exists().where(
        Job.run_id == AnalysisRun.id,
        Job.kind == JOB_KIND_GRAPH,
        Job.state.in_(ACTIVE_JOB_STATES),
    )
    return (
        AnalysisRun.core_status == CORE_COMPLETED,
        AnalysisRun.deleted_at.is_(None),
        ~busy,
    )


def unprojected_runs(session: Session, version: int, *, limit: int) -> list[tuple[UUID, UUID]]:
    """(run, owner) of completed runs with no graph record at all, oldest first."""
    recorded = exists().where(
        GraphProjection.run_id == AnalysisRun.id, GraphProjection.projection_version == version
    )
    rows = session.execute(
        select(AnalysisRun.id, AnalysisRun.owner_id)
        .where(*_visible_and_idle(), ~recorded)
        .order_by(AnalysisRun.completed_at, AnalysisRun.id)
        .limit(limit)
    ).all()
    return [(row[0], row[1]) for row in rows]


def repairable_runs(
    session: Session,
    version: int,
    *,
    max_repairs: int,
    cooldown: timedelta,
    never_retry: Collection[str],
    limit: int,
) -> list[tuple[UUID, UUID]]:
    """(run, owner) of graphs that failed, or were left unfinished with no job, and are due.

    Each repair waits twice as long as the one before.
    """
    wait = cooldown * case(
        (GraphProjection.auto_repairs <= 0, 1),
        (GraphProjection.auto_repairs == 1, 2),
        (GraphProjection.auto_repairs == 2, 4),
        else_=8,
    )
    rows = session.execute(
        select(AnalysisRun.id, AnalysisRun.owner_id)
        .join(GraphProjection, GraphProjection.run_id == AnalysisRun.id)
        .where(
            *_visible_and_idle(),
            GraphProjection.projection_version == version,
            GraphProjection.status.in_((PENDING, WRITING, FAILED)),
            or_(
                GraphProjection.error_code.is_(None),
                GraphProjection.error_code.not_in(never_retry),
            ),
            GraphProjection.auto_repairs < max_repairs,
            GraphProjection.updated_at <= func.now() - wait,
        )
        .order_by(GraphProjection.updated_at)
        .limit(limit)
    ).all()
    return [(row[0], row[1]) for row in rows]


def validated_runs_to_check(
    session: Session, version: int, *, older_than: timedelta, limit: int
) -> list[UUID]:
    query = (
        select(GraphProjection.run_id)
        .join(AnalysisRun, AnalysisRun.id == GraphProjection.run_id)
        .where(
            *_visible_and_idle(),
            GraphProjection.projection_version == version,
            GraphProjection.status == VALIDATED,
            or_(
                GraphProjection.checked_at.is_(None),
                GraphProjection.checked_at <= func.now() - older_than,
            ),
        )
        .order_by(GraphProjection.checked_at.nulls_first())
        .limit(limit)
    )
    return list(session.scalars(query))


# --- deletions that happened while no graph database was configured ------------------------------


def skipped_graph_removals(session: Session, code: str, *, limit: int) -> list[tuple[UUID, UUID]]:
    """(cleanup step, run) of graph removals recorded as skipped."""
    rows = session.execute(
        select(CleanupStep.id, CleanupStep.namespace_id)
        .where(
            CleanupStep.store == "neo4j",
            CleanupStep.status == "done",
            CleanupStep.last_error_code == code,
        )
        .limit(limit)
    ).all()
    return [(row[0], row[1]) for row in rows]


def clear_skipped_removal(session: Session, step_id: UUID) -> None:
    session.execute(
        update(CleanupStep)
        .where(CleanupStep.id == step_id)
        .values(last_error_code=None)
        .execution_options(synchronize_session=False)
    )
