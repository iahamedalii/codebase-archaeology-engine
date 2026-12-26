"""Reading what the engine found, for the run's owner only (Doc 04 s7)."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.accounts import Account
from app.application.errors import InvalidRequestError, ResourceNotFoundError
from app.application.ownership import ensure_owner
from app.application.store import store_errors
from app.persistence import analyses, results
from app.persistence.database import Database
from app.persistence.models import IMPORT_RESOLUTIONS, SYMBOL_KINDS, AnalysisSymbol

MAX_PAGE = 200


@dataclass(frozen=True)
class SymbolEntry:
    id: UUID
    file_id: UUID
    path: str
    parent_id: UUID | None
    kind: str
    name: str
    qualified_name: str
    signature: str
    bases: list[str]
    annotations: list[str]
    start_line: int
    end_line: int


@dataclass(frozen=True)
class Excerpt:
    start_line: int
    end_line: int
    content: str
    redacted: bool


@dataclass(frozen=True)
class SymbolDetail:
    symbol: SymbolEntry
    excerpt: Excerpt | None


@dataclass(frozen=True)
class ImportEntry:
    id: UUID
    file_id: UUID
    path: str
    line: int
    kind: str
    specifier: str
    names: list[str]
    resolution: str
    target_file_id: UUID | None
    target_path: str | None


@dataclass(frozen=True)
class SymbolPage:
    items: list[SymbolEntry]
    next_after: int | None


@dataclass(frozen=True)
class ImportPage:
    items: list[ImportEntry]
    next_after: int | None


class ResultService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def list_symbols(
        self,
        account: Account,
        run_id: UUID,
        *,
        file_id: UUID | None = None,
        kind: str | None = None,
        after: int | None = None,
        limit: int = 100,
    ) -> SymbolPage:
        """One page, in path order and then source order."""
        if kind is not None and kind not in SYMBOL_KINDS:
            raise InvalidRequestError("unknown symbol kind")
        bounded = max(1, min(limit, MAX_PAGE))
        with store_errors(), self._database.transaction() as session:
            _check_owner(session, account, run_id)
            rows = results.list_symbols(
                session, run_id, file_id=file_id, kind=kind, after=after, limit=bounded + 1
            )
            items = [_symbol(row, path) for row, path in rows[:bounded]]
            more = rows[bounded - 1][0].ordinal if len(rows) > bounded else None
        return SymbolPage(items, more)

    def get_symbol(self, account: Account, run_id: UUID, symbol_id: UUID) -> SymbolDetail:
        with store_errors(), self._database.transaction() as session:
            _check_owner(session, account, run_id)
            found = results.find_symbol(session, run_id, symbol_id)
            if found is None:
                raise ResourceNotFoundError
            stored = results.snippet_of_symbol(session, run_id, symbol_id)
            excerpt = (
                None
                if stored is None
                else Excerpt(stored.start_line, stored.end_line, stored.content, stored.redacted)
            )
            return SymbolDetail(_symbol(*found), excerpt)

    def get_file_excerpt(self, account: Account, run_id: UUID, file_id: UUID) -> Excerpt:
        """The stored text of a configuration, build or documentation file."""
        with store_errors(), self._database.transaction() as session:
            _check_owner(session, account, run_id)
            stored = results.excerpt_of_file(session, run_id, file_id)
            if stored is None:
                raise ResourceNotFoundError
            return Excerpt(stored.start_line, stored.end_line, stored.content, stored.redacted)

    def list_imports(
        self,
        account: Account,
        run_id: UUID,
        *,
        file_id: UUID | None = None,
        resolution: str | None = None,
        after: int | None = None,
        limit: int = 100,
    ) -> ImportPage:
        if resolution is not None and resolution not in IMPORT_RESOLUTIONS:
            raise InvalidRequestError("unknown resolution")
        bounded = max(1, min(limit, MAX_PAGE))
        with store_errors(), self._database.transaction() as session:
            _check_owner(session, account, run_id)
            rows = results.list_imports(
                session,
                run_id,
                file_id=file_id,
                resolution=resolution,
                after=after,
                limit=bounded + 1,
            )
            items = _imports(rows[:bounded])
            more = rows[bounded - 1][0].ordinal if len(rows) > bounded else None
        return ImportPage(items, more)


def _check_owner(session: Session, account: Account, run_id: UUID) -> None:
    run = analyses.find_run(session, run_id)
    if run is None:
        raise ResourceNotFoundError
    ensure_owner(account, run.owner_id)


def _symbol(row: AnalysisSymbol, path: str) -> SymbolEntry:
    return SymbolEntry(
        row.id,
        row.file_id,
        path,
        row.parent_id,
        row.kind,
        row.name,
        row.qualified_name,
        row.signature,
        list(row.bases),
        list(row.annotations),
        row.start_line,
        row.end_line,
    )


def _imports(rows: Sequence[tuple]) -> list[ImportEntry]:  # type: ignore[type-arg]
    return [
        ImportEntry(
            item.id,
            item.file_id,
            path,
            item.line,
            item.kind,
            item.specifier,
            list(item.names),
            item.resolution,
            item.target_file_id,
            target_path,
        )
        for item, path, target_path in rows
    ]
