"""Symbols, imports and excerpts of a run (ADR-0018): written once by the worker, read by owners."""

from collections.abc import Iterable, Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, aliased

from app.persistence.models import (
    AnalysisFile,
    AnalysisImport,
    AnalysisRun,
    AnalysisSymbol,
    SourceSnippet,
)

_BATCH = 1_000


def file_ids(session: Session, run_id: UUID) -> dict[str, UUID]:
    query = select(AnalysisFile.path, AnalysisFile.id).where(AnalysisFile.run_id == run_id)
    return {row.path: row.id for row in session.execute(query)}


def _insert_all(session: Session, model: type, rows: Iterable[dict[str, Any]]) -> None:
    """In batches, in the order given (a parent is always given before its children)."""
    batch: list[dict[str, Any]] = []
    for row in rows:
        batch.append(row)
        if len(batch) == _BATCH:
            session.execute(insert(model).on_conflict_do_nothing(index_elements=["id"]), batch)
            batch = []
    if batch:
        session.execute(insert(model).on_conflict_do_nothing(index_elements=["id"]), batch)


def insert_symbols(session: Session, rows: Iterable[dict[str, Any]]) -> None:
    _insert_all(session, AnalysisSymbol, rows)


def insert_imports(session: Session, rows: Iterable[dict[str, Any]]) -> None:
    _insert_all(session, AnalysisImport, rows)


def insert_snippets(session: Session, rows: Iterable[dict[str, Any]]) -> None:
    _insert_all(session, SourceSnippet, rows)


def snippet_bytes_of_owner(session: Session, owner_id: UUID, *, without_run: UUID) -> int:
    """Stored excerpt bytes across the account's visible runs."""
    total = session.scalar(
        select(func.coalesce(func.sum(SourceSnippet.byte_size), 0))
        .join(AnalysisRun, AnalysisRun.id == SourceSnippet.run_id)
        .where(
            AnalysisRun.owner_id == owner_id,
            AnalysisRun.deleted_at.is_(None),
            AnalysisRun.id != without_run,
        )
    )
    return int(total or 0)


def list_symbols(
    session: Session,
    run_id: UUID,
    *,
    file_id: UUID | None,
    kind: str | None,
    after: int | None,
    limit: int,
) -> Sequence[tuple[AnalysisSymbol, str]]:
    query = (
        select(AnalysisSymbol, AnalysisFile.path)
        .join(AnalysisFile, AnalysisFile.id == AnalysisSymbol.file_id)
        .where(AnalysisSymbol.run_id == run_id)
    )
    if file_id is not None:
        query = query.where(AnalysisSymbol.file_id == file_id)
    if kind is not None:
        query = query.where(AnalysisSymbol.kind == kind)
    if after is not None:
        query = query.where(AnalysisSymbol.ordinal > after)
    rows = session.execute(query.order_by(AnalysisSymbol.ordinal).limit(limit))
    return [(symbol, path) for symbol, path in rows]


def find_symbol(
    session: Session, run_id: UUID, symbol_id: UUID
) -> tuple[AnalysisSymbol, str] | None:
    row = session.execute(
        select(AnalysisSymbol, AnalysisFile.path)
        .join(AnalysisFile, AnalysisFile.id == AnalysisSymbol.file_id)
        .where(AnalysisSymbol.run_id == run_id, AnalysisSymbol.id == symbol_id)
    ).first()
    return None if row is None else (row[0], row[1])


def snippet_of_symbol(session: Session, run_id: UUID, symbol_id: UUID) -> SourceSnippet | None:
    return session.scalars(
        select(SourceSnippet).where(
            SourceSnippet.run_id == run_id, SourceSnippet.symbol_id == symbol_id
        )
    ).first()


def list_imports(
    session: Session,
    run_id: UUID,
    *,
    file_id: UUID | None,
    resolution: str | None,
    after: int | None,
    limit: int,
) -> Sequence[tuple[AnalysisImport, str, str | None]]:
    """(import, the importing file's path, the target's path if it is one file)."""
    target = aliased(AnalysisFile)
    query = (
        select(AnalysisImport, AnalysisFile.path, target.path)
        .join(AnalysisFile, AnalysisFile.id == AnalysisImport.file_id)
        .outerjoin(target, target.id == AnalysisImport.target_file_id)
        .where(AnalysisImport.run_id == run_id)
    )
    if file_id is not None:
        query = query.where(AnalysisImport.file_id == file_id)
    if resolution is not None:
        query = query.where(AnalysisImport.resolution == resolution)
    if after is not None:
        query = query.where(AnalysisImport.ordinal > after)
    rows = session.execute(query.order_by(AnalysisImport.ordinal).limit(limit))
    return [(item, path, target_path) for item, path, target_path in rows]


_FILE_EXCERPT = "file_excerpt"


def files_with_excerpt(session: Session, run_id: UUID, file_ids: Sequence[UUID]) -> set[UUID]:
    if not file_ids:
        return set()
    return set(
        session.scalars(
            select(SourceSnippet.file_id).where(
                SourceSnippet.run_id == run_id,
                SourceSnippet.file_id.in_(file_ids),
                SourceSnippet.kind == _FILE_EXCERPT,
            )
        )
    )


def excerpt_of_file(session: Session, run_id: UUID, file_id: UUID) -> SourceSnippet | None:
    return session.scalars(
        select(SourceSnippet).where(
            SourceSnippet.run_id == run_id,
            SourceSnippet.file_id == file_id,
            SourceSnippet.kind == _FILE_EXCERPT,
        )
    ).first()
