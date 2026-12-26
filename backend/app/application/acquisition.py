"""The analysis job: copy a commit, list it, parse it, store the results, remove the copy.

Doc 03 s8-s9, ADR-0017 and ADR-0018. No repository content is executed: the parsers receive bytes.
The copy lives in the run's workspace and is removed on every way out. What stays is paths, sizes,
symbols, imports and capped, redacted excerpts of definitions.
"""

import logging
from collections.abc import Callable, Iterator, Sequence
from contextlib import AbstractContextManager
from dataclasses import dataclass, replace
from pathlib import Path
from typing import Any

from app.analysis import inventory
from app.application import git as git_port
from app.application.connections import ConnectionService
from app.application.errors import ResourceNotFoundError
from app.application.git import Git, GitError, Workspaces
from app.application.github import GitHubError
from app.application.job_errors import PermanentJobError, TransientJobError
from app.application.job_runner import JobContext
from app.application.parsing import (
    AnalysisLimits,
    AnalysisRows,
    Parsed,
    Parser,
    ParserUnavailableError,
    assemble,
    collect_documents,
    parse_files,
    parseable,
    wanted_documents,
)
from app.persistence import analyses
from app.persistence.database import Database

logger = logging.getLogger(__name__)

# git's failure kind -> (job code, worth retrying, caused by the repository or request)
_GIT_FAILURES: dict[str, tuple[str, bool, bool]] = {
    git_port.NOT_ACCESSIBLE: ("REPOSITORY_NOT_ACCESSIBLE", False, True),
    git_port.REVISION_NOT_FOUND: ("REVISION_NOT_FOUND", False, True),
    git_port.TOO_LARGE: ("REPOSITORY_TOO_LARGE", False, True),
    git_port.TOO_MANY_ENTRIES: ("TOO_MANY_FILES", False, True),
    git_port.TIMEOUT: ("ACQUISITION_TIMEOUT", False, True),
    git_port.NETWORK: ("GITHUB_UNAVAILABLE", True, False),
    git_port.NOT_INSTALLED: ("GIT_NOT_AVAILABLE", False, False),
    git_port.FAILED: ("ACQUISITION_FAILED", True, False),
}


@dataclass(frozen=True)
class AcquisitionLimits:
    max_repository_bytes: int
    max_disk_bytes: int
    max_files: int
    max_file_bytes: int
    history_depth: int


ParserFactory = Callable[[], AbstractContextManager[Parser]]


@dataclass(frozen=True)
class Engine:
    """The analysis half of the job: how to start a parser, and what may be kept."""

    parser: ParserFactory
    limits: AnalysisLimits


@dataclass(frozen=True)
class _Target:
    owner: str
    name: str
    revision_type: str
    revision_name: str | None
    commit: str | None  # already recorded by an earlier attempt
    provider_repo_id: int | None


class AcquisitionHandler:
    def __init__(
        self,
        database: Database,
        git: Git,
        workspaces: Workspaces,
        connections: ConnectionService,
        limits: AcquisitionLimits,
        engine: Engine,
    ) -> None:
        self._database = database
        self._git = git
        self._workspaces = workspaces
        self._connections = connections
        self._limits = limits
        self._engine = engine

    def __call__(self, context: JobContext) -> None:
        context.enter_stage("acquiring")
        target = self._target(context)
        try:
            self._acquire(context, target)
        except GitError as error:
            code, transient, user_caused = _GIT_FAILURES[error.kind]
            if transient:
                raise TransientJobError(code) from error
            raise PermanentJobError(code, user_caused=user_caused) from error
        except GitHubError as error:
            raise TransientJobError("GITHUB_UNAVAILABLE") from error
        finally:
            self._workspaces.remove(context.run_id)

    def _acquire(self, context: JobContext, target: _Target) -> None:
        token, facts = self._connections.access(context.owner_id, target.owner, target.name)
        if facts is not None:
            if facts.size_kb * 1024 > self._limits.max_repository_bytes:
                raise PermanentJobError("REPOSITORY_TOO_LARGE")
            if target.provider_repo_id is not None and facts.id != target.provider_repo_id:
                raise PermanentJobError("REPOSITORY_CHANGED")
        directory = self._workspaces.create(context.run_id)
        url = self._git.remote_url(target.owner, target.name)
        context.poll()
        # A retry copies the same commit as the first attempt, even if the branch has moved.
        commit = target.commit or self._git.resolve(
            url, target.revision_type, target.revision_name, token=token, checkpoint=context.poll
        )
        fetched = self._git.fetch(
            url,
            commit,
            directory,
            depth=self._limits.history_depth,
            token=token,
            checkpoint=context.poll,
            max_bytes=self._limits.max_disk_bytes,
        )
        if fetched.bytes_on_disk > self._limits.max_repository_bytes:
            raise PermanentJobError("REPOSITORY_TOO_LARGE")
        context.record_commit(commit)

        context.enter_stage("inventory")
        records, unsafe_paths = self._inventory(context, directory, commit)

        analysis = self._analyse(context, directory, records)
        if analysis is not None:
            # A ``.h`` file's language is settled from its text while it is parsed.
            records = [
                replace(r, language=analysis.languages.get(r.path, r.language)) for r in records
            ]

        context.enter_stage("persistence")
        summary = inventory.coverage(
            records,
            commit=commit,
            unsafe_paths=unsafe_paths,
            history_commits=fetched.history_commits,
            history_truncated=fetched.history_truncated,
            history_depth=self._limits.history_depth,
        )
        if analysis is not None:
            summary.update(analysis.coverage)
            if analysis.languages:
                summary["analysis"] = "completed"
        context.record_inventory(
            [
                {
                    "path": record.path,
                    "kind": record.kind,
                    "size_bytes": record.size,
                    "language": record.language,
                    "exclusion_reason": record.exclusion,
                    **_parse_columns(analysis, record.path),
                }
                for record in records
            ],
            summary,
            visibility=None if facts is None else ("private" if facts.private else "public"),
            provider_repo_id=None if facts is None else facts.id,
            analysis=analysis,
        )
        context.enter_stage("cleanup")
        logger.info(
            "repository analysed",
            extra={
                "run_id": str(context.run_id),
                "files": len(records),
                "symbols": 0 if analysis is None else len(analysis.symbols),
            },
        )

    def _analyse(
        self, context: JobContext, directory: Path, records: Sequence[inventory.FileRecord]
    ) -> AnalysisRows | None:
        wanted, shown = parseable(records), wanted_documents(records)
        if not wanted and not shown:
            return None
        limits = self._engine.limits

        def reader(limit: int) -> Callable[[Sequence[str]], Iterator[tuple[str, bytes]]]:
            return lambda object_ids: self._git.heads(
                directory, object_ids, limit=limit, checkpoint=context.poll
            )

        parsed, memory_capped = Parsed(), None
        if wanted:  # with nothing to parse, the parsing stage is never entered
            # From here the run is charged if the repository makes it fail (ADR-0014).
            context.enter_stage("parsing")
            read = reader(self._limits.max_file_bytes)
            try:
                with self._engine.parser() as parser:
                    parsed = parse_files(wanted, read, parser, limits, context.poll)
                    memory_capped = parser.memory_limited
            except ParserUnavailableError as error:
                raise PermanentJobError("PARSER_NOT_AVAILABLE", user_caused=False) from error
        context.enter_stage("analysis")
        rows = assemble(context.run_id, records, parsed, limits, context.poll)
        if wanted:
            rows.coverage["parsing"]["memory_capped"] = memory_capped
        else:
            rows.coverage.clear()  # no parsing happened, so it has no totals to report
        rows.snippets += collect_documents(
            context.run_id,
            shown,
            reader(2 * limits.document_max_bytes),
            limits,
            context.poll,
        )
        rows.eligible_documents = len(shown)
        return rows

    def _inventory(
        self, context: JobContext, directory: Path, commit: str
    ) -> tuple[list[inventory.FileRecord], int]:
        entries = self._git.tree(
            directory, commit, max_entries=self._limits.max_files, checkpoint=context.poll
        )
        records: list[inventory.FileRecord] = []
        unsafe_paths = 0
        for entry in entries:
            record = inventory.describe(entry, max_file_bytes=self._limits.max_file_bytes)
            if record is None:
                unsafe_paths += 1
            else:
                records.append(record)
        unread: dict[str, list[int]] = {}
        for index, record in enumerate(records):
            if record.needs_content:
                unread.setdefault(record.object_id, []).append(index)
        for object_id, head in self._git.heads(
            directory, list(unread), limit=inventory.SNIFF_BYTES, checkpoint=context.poll
        ):
            for index in unread[object_id]:
                records[index] = inventory.inspect_content(records[index], head)
        return records, unsafe_paths

    def _target(self, context: JobContext) -> _Target:
        with self._database.transaction() as session:
            run = analyses.find_run(session, context.run_id)
            source = None if run is None else analyses.find_source(session, run.source_id)
            if run is None or source is None:
                raise ResourceNotFoundError  # deleted while queued: nothing to do
            return _Target(
                source.owner_name,
                source.repo_name,
                run.revision_type,
                run.revision_name,
                run.resolved_commit,
                source.provider_repo_id,
            )


def _parse_columns(analysis: AnalysisRows | None, path: str) -> dict[str, Any]:
    empty = dict.fromkeys(
        ("parse_status", "parse_note", "error_lines", "symbol_count", "import_count")
    )
    return empty if analysis is None else {**empty, **analysis.files.get(path, {})}
