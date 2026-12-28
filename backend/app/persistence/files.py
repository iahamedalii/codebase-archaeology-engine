"""Queries for a run's file inventory (ADR-0017). Paths, sizes and reasons; never content."""

from collections.abc import Iterable, Mapping, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import Row, Select, func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.persistence.models import AnalysisFile, AnalysisRun, RepositorySource

_BATCH = 1_000


def insert_files(session: Session, run_id: UUID, rows: Iterable[Mapping[str, Any]]) -> None:
    """A repeated attempt inserts the same paths again; the existing rows stay."""
    batch: list[dict[str, Any]] = []
    for row in rows:
        batch.append({**row, "run_id": run_id})
        if len(batch) == _BATCH:
            _insert(session, batch)
            batch = []
    if batch:
        _insert(session, batch)


def _insert(session: Session, batch: list[dict[str, Any]]) -> None:
    session.execute(
        insert(AnalysisFile).on_conflict_do_nothing(index_elements=["run_id", "path"]), batch
    )


def set_coverage(session: Session, run_id: UUID, coverage: Mapping[str, Any]) -> None:
    session.execute(
        update(AnalysisRun)
        .where(AnalysisRun.id == run_id)
        .values(coverage_summary=dict(coverage))
        .execution_options(synchronize_session=False)
    )


def set_source_facts(
    session: Session, source_id: UUID, *, visibility: str, provider_repo_id: int
) -> None:
    """Remember GitHub's own id and visibility, unless another live source already holds the id."""
    source = session.get(RepositorySource, source_id)
    if source is None:
        return
    taken = session.scalar(
        select(RepositorySource.id).where(
            RepositorySource.owner_id == source.owner_id,
            RepositorySource.host == source.host,
            RepositorySource.provider_repo_id == provider_repo_id,
            RepositorySource.deleted_at.is_(None),
            RepositorySource.id != source.id,
        )
    )
    values: dict[str, Any] = {"visibility": visibility}
    if taken is None and source.provider_repo_id is None:
        values["provider_repo_id"] = provider_repo_id
    session.execute(
        update(RepositorySource)
        .where(RepositorySource.id == source_id)
        .values(**values)
        .execution_options(synchronize_session=False)
    )


def list_files(
    session: Session, run_id: UUID, *, after_path: str | None, excluded: bool | None, limit: int
) -> Sequence[AnalysisFile]:
    query = select(AnalysisFile).where(AnalysisFile.run_id == run_id)
    if after_path is not None:
        query = query.where(AnalysisFile.path > after_path)
    if excluded is True:
        query = query.where(AnalysisFile.exclusion_reason.is_not(None))
    elif excluded is False:
        query = query.where(AnalysisFile.exclusion_reason.is_(None))
    return session.scalars(query.order_by(AnalysisFile.path).limit(limit)).all()


def find_file(session: Session, run_id: UUID, file_id: UUID) -> AnalysisFile | None:
    query = select(AnalysisFile).where(AnalysisFile.run_id == run_id, AnalysisFile.id == file_id)
    return session.scalars(query).one_or_none()


def _under(run_id: UUID, directory: str) -> Select[Any]:
    """Every file below a directory ("" is the root). The path is data, never a pattern."""
    query = select(AnalysisFile).where(AnalysisFile.run_id == run_id)
    if directory:
        query = query.where(AnalysisFile.path.startswith(f"{directory}/", autoescape=True))
    return query


def list_folders(
    session: Session, run_id: UUID, directory: str, *, after_name: str | None, limit: int
) -> Sequence[Row[Any]]:
    """The directories directly inside one, each with what it holds at any depth."""
    start = len(directory) + 2 if directory else 1  # SQL counts characters from 1
    below = _under(run_id, directory).subquery()
    rest = func.substr(below.c.path, start)
    inner = (
        select(
            func.split_part(rest, "/", 1).label("name"),
            below.c.exclusion_reason,
            below.c.parse_status,
        )
        .where(func.strpos(rest, "/") > 0)
        .subquery()
    )
    query = select(
        inner.c.name,
        func.count().label("files"),
        func.count(inner.c.exclusion_reason).label("excluded"),
        func.count().filter(inner.c.parse_status == "failed").label("failed"),
    ).group_by(inner.c.name)
    if after_name is not None:
        query = query.where(inner.c.name > after_name)
    return session.execute(query.order_by(inner.c.name).limit(limit)).all()


def list_directory_files(
    session: Session, run_id: UUID, directory: str, *, after_path: str | None, limit: int
) -> Sequence[AnalysisFile]:
    """The files directly inside one directory, in path order."""
    start = len(directory) + 2 if directory else 1
    query = _under(run_id, directory).where(
        func.strpos(func.substr(AnalysisFile.path, start), "/") == 0
    )
    if after_path is not None:
        query = query.where(AnalysisFile.path > after_path)
    return session.scalars(query.order_by(AnalysisFile.path).limit(limit)).all()
