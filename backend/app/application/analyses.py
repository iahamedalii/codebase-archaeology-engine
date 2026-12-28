"""Asking for an analysis, and reading back the ones that are yours.

A submission writes the quota reservation, the run, its job and the dispatch record in one
transaction: all of them or none. Nothing is queued yet; Phase 5 adds the dispatcher and worker.
"""

import hashlib
import json
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from uuid import UUID, uuid4

from sqlalchemy.orm import Session

from app.application.accounts import Account
from app.application.admission import Admission
from app.application.errors import (
    AccountSuspendedError,
    IdempotencyConflictError,
    InvalidRequestError,
    ResourceNotFoundError,
    RetryNotAllowedError,
)
from app.application.github import GitHubRepository
from app.application.graph_status import GraphState, availability, states_of
from app.application.ownership import ensure_owner
from app.application.quota import QuotaService
from app.application.store import store_errors
from app.observability.context import correlation_id_var
from app.persistence import analyses, files, jobs, ledger, results
from app.persistence.database import Database
from app.persistence.models import (
    CORE_FAILED,
    JOB_KIND_ANALYSIS,
    REASON_NEW_ANALYSIS,
    REASON_PLATFORM_FAILURE,
    REASON_REANALYSIS,
    REASON_RETRY,
    REVISION_TYPES,
    STATUS_ACTIVE,
    AnalysisFile,
    AnalysisRun,
    DispatchOutbox,
    Job,
    RepositorySource,
    User,
)
from app.persistence.users import lock_by_id

HOST = "github.com"
# Bumped when the meaning of a run's stored configuration changes. No options exist yet.
CONFIG_VERSION = 1
MAX_LISTED_RUNS = 100

_OWNER = re.compile(r"[A-Za-z0-9._-]{1,39}")
_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")
# A full hash only: git cannot fetch an abbreviated one.
_COMMIT = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")
# Characters and sequences git itself forbids in a branch or tag name.
_BAD_REF = re.compile(r"\.\.|@\{|//|[~^:?*\[\\]|^/|/$|\.$|\.lock$")
MAX_FILE_PAGE = 200
MAX_PATH_LENGTH = 2_048
_IDEMPOTENCY_KEY = re.compile(r"[A-Za-z0-9_-]{8,128}")


@dataclass(frozen=True)
class RepositoryRef:
    """A repository by name. Turning a URL into this safely is Phase 6."""

    owner: str
    name: str

    def __post_init__(self) -> None:
        dots = (".", "..")
        if (
            not _OWNER.fullmatch(self.owner)
            or not _NAME.fullmatch(self.name)
            or self.owner in dots
            or self.name in dots
        ):
            raise InvalidRequestError("that is not a repository owner and name")

    @property
    def key(self) -> str:
        return f"{self.owner}/{self.name}".lower()


@dataclass(frozen=True)
class Revision:
    type: str = "default_branch"
    name: str | None = None

    def __post_init__(self) -> None:
        if self.type not in REVISION_TYPES:
            raise InvalidRequestError("unknown revision type")
        if self.type == "default_branch":
            if self.name is not None:
                raise InvalidRequestError("the default branch takes no name")
        elif self.type == "commit":
            if self.name is None or not _COMMIT.fullmatch(self.name):
                raise InvalidRequestError("a commit is the full 40-character lower-case hash")
        elif (
            not self.name
            or len(self.name) > 255
            or self.name.startswith("-")  # must never be read as an option by git
            or not self.name.isprintable()
            or any(character.isspace() for character in self.name)
            or _BAD_REF.search(self.name)
        ):
            raise InvalidRequestError("that is not a valid branch or tag name")


class SubmissionOutcome(StrEnum):
    CREATED = "created"  # one unit of quota was spent
    REPLAYED = "replayed"  # the same idempotency key as an earlier request
    ALREADY_ACTIVE = "already_active"  # an identical request is waiting or running
    ALREADY_COMPLETED = "already_completed"  # open it, or ask again with reanalyze


@dataclass(frozen=True)
class Submission:
    outcome: SubmissionOutcome
    run_id: UUID
    # The run's newest job, so a caller can follow it. Set by the service, always for a stored run.
    job_id: UUID | None = None


@dataclass(frozen=True)
class RunSummary:
    id: UUID
    source_id: UUID
    revision_type: str
    revision_name: str | None
    resolved_commit: str | None
    engine_version: str
    core_status: str
    retry_of_run_id: UUID | None
    created_at: datetime
    # The run's newest job: what to poll. Empty only for a run that has none.
    job_id: UUID | None = None
    job_state: str | None = None
    repository: str | None = None  # "owner/name"
    coverage: Mapping[str, object] | None = None
    # The graph is a second copy of the results, tracked apart from them (ADR-0004).
    graph_status: str = "none"
    graph_error_code: str | None = None
    availability: str | None = None  # "complete", "degraded" or "failed" once finished
    visibility: str = "unknown"  # as GitHub reported it when the repository was last read
    can_retry: bool = False  # the platform failed it and it has not been retried


@dataclass(frozen=True)
class FileEntry:
    id: UUID
    path: str
    kind: str
    size_bytes: int
    language: str | None
    exclusion_reason: str | None
    parse_status: str | None
    parse_note: str | None
    error_lines: int | None
    symbol_count: int | None
    import_count: int | None
    has_excerpt: bool


@dataclass(frozen=True)
class FilePage:
    items: list[FileEntry]
    next_after: str | None  # pass back to get the following page


@dataclass(frozen=True)
class RunPage:
    items: list[RunSummary]
    next_after: tuple[datetime, UUID] | None


@dataclass(frozen=True)
class Folder:
    name: str
    path: str
    files: int  # at any depth below it
    excluded: int
    failed: int  # files the parser could not read


@dataclass(frozen=True)
class TreePage:
    """What one directory holds: its folders first, then its files, one page at a time."""

    path: str
    folders: list[Folder]
    files: list[FileEntry]
    next_after: tuple[str, str] | None  # ("d", folder name) or ("f", file path)


class AnalysisService:
    def __init__(
        self,
        database: Database,
        quota: QuotaService,
        *,
        engine_version: str,
        admission: Admission | None = None,
        job_max_attempts: int | None = None,
        run_config: dict[str, object] | None = None,
    ) -> None:
        self._database = database
        self._quota = quota
        self._engine_version = engine_version
        self._admission = admission
        self._job_max_attempts = job_max_attempts
        # Stored on every run this service creates. Empty for real analyses; the development-only
        # rehearsal command marks its runs so the rehearsal stand-in takes them.
        self._run_config = dict(run_config or {})

    def submit(
        self,
        account: Account,
        repository: RepositoryRef,
        revision: Revision | None = None,
        *,
        idempotency_key: str | None = None,
        reanalyze: bool = False,
        preflight: Callable[[], GitHubRepository | None] | None = None,
    ) -> Submission:
        revision = revision or Revision()
        _check_key(idempotency_key)
        if self._admission is not None:
            self._admission.limit_rate(account.id)
        # After the rate limit, before any lock: it may call GitHub.
        facts = None if preflight is None else preflight()
        fingerprint = _digest("submit", repository.key, revision.type, revision.name, reanalyze)
        request_key = self._request_key(repository.key, revision, CONFIG_VERSION)
        with store_errors(), self._database.transaction() as session:
            user = _lock_active(session, account)
            if idempotency_key is not None:
                replay = _replay(session, user.id, idempotency_key, fingerprint)
                if replay is not None:
                    return replay

            source = analyses.find_live_source(
                session, owner_id=user.id, host=HOST, full_name_key=repository.key
            )
            completed = None
            if source is None:
                source = RepositorySource(
                    owner_id=user.id,
                    host=HOST,
                    owner_name=repository.owner,
                    repo_name=repository.name,
                    full_name_key=repository.key,
                )
                if facts is not None:
                    source.visibility = "private" if facts.private else "public"
                analyses.insert(session, source)
            else:
                active = analyses.find_active_run(
                    session, owner_id=user.id, request_key=request_key
                )
                if active is not None:
                    return _submission(session, SubmissionOutcome.ALREADY_ACTIVE, active.id)
                completed = analyses.find_completed_run(
                    session, owner_id=user.id, request_key=request_key
                )
                if completed is not None and not reanalyze:
                    return _submission(session, SubmissionOutcome.ALREADY_COMPLETED, completed.id)

            if self._admission is not None:
                self._admission.check_cooldown(session, user.id, repository.key)
            run = AnalysisRun(
                id=uuid4(),
                owner_id=user.id,
                source_id=source.id,
                revision_type=revision.type,
                revision_name=revision.name,
                engine_version=self._engine_version,
                config_version=CONFIG_VERSION,
                config=dict(self._run_config),
                request_key=request_key,
            )
            reason = REASON_NEW_ANALYSIS if completed is None else REASON_REANALYSIS
            self._create(session, user, run, reason, idempotency_key, fingerprint)
            return _submission(session, SubmissionOutcome.CREATED, run.id)

    def retry(
        self, account: Account, run_id: UUID, *, idempotency_key: str | None = None
    ) -> Submission:
        """A new run that repeats one the platform failed. The failed run stays as it is."""
        _check_key(idempotency_key)
        if self._admission is not None:
            self._admission.limit_rate(account.id)
        fingerprint = _digest("retry", str(run_id))
        with store_errors(), self._database.transaction() as session:
            user = _lock_active(session, account)
            if idempotency_key is not None:
                replay = _replay(session, user.id, idempotency_key, fingerprint)
                if replay is not None:
                    return replay

            failed = _owned_run(session, account, run_id)
            source = analyses.find_source(session, failed.source_id)
            if source is None:
                raise ResourceNotFoundError
            # The retry runs on today's engine, so its key is worked out again.
            request_key = self._request_key(
                source.full_name_key,
                Revision(failed.revision_type, failed.revision_name),
                failed.config_version,
            )
            active = analyses.find_active_run(session, owner_id=user.id, request_key=request_key)
            if active is not None:
                return _submission(session, SubmissionOutcome.ALREADY_ACTIVE, active.id)
            reservation = ledger.find_reservation_for_run(session, failed.id)
            refund = None if reservation is None else ledger.find_refund_of(session, reservation.id)
            if (
                failed.core_status != CORE_FAILED
                or refund is None
                or refund.reason != REASON_PLATFORM_FAILURE
                or analyses.find_retry_of(session, failed.id) is not None
            ):
                raise RetryNotAllowedError

            run = AnalysisRun(
                id=uuid4(),
                owner_id=user.id,
                source_id=failed.source_id,
                retry_of_run_id=failed.id,
                revision_type=failed.revision_type,
                revision_name=failed.revision_name,
                engine_version=self._engine_version,
                config_version=failed.config_version,
                config=failed.config,
                request_key=request_key,
            )
            self._create(session, user, run, REASON_RETRY, idempotency_key, fingerprint)
            return _submission(session, SubmissionOutcome.CREATED, run.id)

    def get_run(self, account: Account, run_id: UUID) -> RunSummary:
        with store_errors(), self._database.transaction() as session:
            run = _owned_run(session, account, run_id)
            return _summaries(session, [run])[0]

    def list_runs(self, account: Account, *, limit: int = 50) -> list[RunSummary]:
        return self.page_runs(account, limit=limit).items

    def page_runs(
        self, account: Account, *, after: tuple[datetime, UUID] | None = None, limit: int = 50
    ) -> RunPage:
        """The caller's runs, newest first."""
        bounded = max(1, min(limit, MAX_LISTED_RUNS))
        with store_errors(), self._database.transaction() as session:
            rows = analyses.list_runs(session, owner_id=account.id, after=after, limit=bounded + 1)
            shown = rows[:bounded]
            last = shown[-1] if len(rows) > bounded else None
            return RunPage(
                _summaries(session, shown),
                None if last is None else (last.created_at, last.id),
            )

    def list_files(
        self,
        account: Account,
        run_id: UUID,
        *,
        after: str | None = None,
        excluded: bool | None = None,
        limit: int = 100,
    ) -> FilePage:
        """One page of the run's inventory, in path order."""
        bounded = max(1, min(limit, MAX_FILE_PAGE))
        with store_errors(), self._database.transaction() as session:
            run = _owned_run(session, account, run_id)
            rows = files.list_files(
                session, run.id, after_path=after, excluded=excluded, limit=bounded + 1
            )
            items = _entries(session, run.id, rows[:bounded])
        return FilePage(items, items[-1].path if len(rows) > bounded else None)

    def get_file(self, account: Account, run_id: UUID, file_id: UUID) -> FileEntry:
        with store_errors(), self._database.transaction() as session:
            run = _owned_run(session, account, run_id)
            row = files.find_file(session, run.id, file_id)
            if row is None:
                raise ResourceNotFoundError
            return _entries(session, run.id, [row])[0]

    def list_tree(
        self,
        account: Account,
        run_id: UUID,
        *,
        path: str = "",
        after: tuple[str, str] | None = None,
        limit: int = 100,
    ) -> TreePage:
        """One directory of the run's inventory: folders by name, then files by path."""
        if len(path) > MAX_PATH_LENGTH or "\x00" in path or path.startswith("/"):
            raise InvalidRequestError("that is not a directory path")
        if path.endswith("/"):
            raise InvalidRequestError("that is not a directory path")
        bounded = max(1, min(limit, MAX_FILE_PAGE))
        kind, value = after if after is not None else ("d", None)
        with store_errors(), self._database.transaction() as session:
            run = _owned_run(session, account, run_id)
            folders: list[Folder] = []
            if kind == "d":
                found = files.list_folders(
                    session, run.id, path, after_name=value, limit=bounded + 1
                )
                folders = [
                    Folder(
                        row.name,
                        f"{path}/{row.name}" if path else row.name,
                        row.files,
                        row.excluded,
                        row.failed,
                    )
                    for row in found[:bounded]
                ]
                if len(found) > bounded:
                    return TreePage(path, folders, [], ("d", folders[-1].name))
                value = None  # the folders are done: files start from the beginning
            room = bounded - len(folders)
            rows = files.list_directory_files(
                session, run.id, path, after_path=value, limit=room + 1
            )
            items = _entries(session, run.id, rows[:room])
        next_after: tuple[str, str] | None = None
        if len(rows) > room:
            # With no room left, the next page starts at the first file.
            next_after = ("f", items[-1].path) if items else ("f", "")
        return TreePage(path, folders, items, next_after)

    def _request_key(self, repository_key: str, revision: Revision, config_version: int) -> str:
        """Two requests with the same key would produce the same analysis."""
        return _digest(
            "request",
            repository_key,
            revision.type,
            revision.name,
            self._engine_version,
            config_version,
        )

    def _create(
        self,
        session: Session,
        user: User,
        run: AnalysisRun,
        reason: str,
        idempotency_key: str | None,
        fingerprint: str,
    ) -> None:
        if self._admission is not None:
            self._admission.check_capacity(session, user.id)
        reservation = self._quota.reserve(
            session,
            user,
            run_id=run.id,
            reason=reason,
            idempotency_key=idempotency_key,
            fingerprint=fingerprint,
        )
        run.reservation_id = reservation.id
        analyses.insert(session, run)
        job = Job(
            id=uuid4(),
            run_id=run.id,
            kind=JOB_KIND_ANALYSIS,
            correlation_id=correlation_id_var.get(),
        )
        if self._job_max_attempts is not None:
            job.max_attempts = self._job_max_attempts
        analyses.insert(session, job)
        analyses.insert(session, DispatchOutbox(job_id=job.id))


def _submission(session: Session, outcome: SubmissionOutcome, run_id: UUID) -> Submission:
    job = jobs.latest_job_of_run(session, run_id)
    return Submission(outcome, run_id, None if job is None else job.id)


def _check_key(key: str | None) -> None:
    if key is not None and not _IDEMPOTENCY_KEY.fullmatch(key):
        raise InvalidRequestError("an idempotency key is 8 to 128 letters, digits, '-' or '_'")


def _digest(*parts: object) -> str:
    # JSON keeps the parts apart, so different requests cannot run together into one string.
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def _lock_active(session: Session, account: Account) -> User:
    """Lock the account for this transaction and re-check it may still start work."""
    user = lock_by_id(session, account.id)
    if user is None:
        raise ResourceNotFoundError
    if user.status != STATUS_ACTIVE:
        raise AccountSuspendedError
    return user


def _replay(session: Session, user_id: UUID, key: str, fingerprint: str) -> Submission | None:
    entry = ledger.find_reservation_by_key(session, user_id, key)
    if entry is None:
        return None
    if entry.request_fingerprint != fingerprint:
        raise IdempotencyConflictError
    run = analyses.find_run(session, entry.run_id)
    if run is None:  # deleted since: the key stays spent and never charges again
        raise ResourceNotFoundError
    return _submission(session, SubmissionOutcome.REPLAYED, run.id)


def _owned_run(session: Session, account: Account, run_id: UUID) -> AnalysisRun:
    run = analyses.find_run(session, run_id)
    if run is None:
        raise ResourceNotFoundError
    ensure_owner(account, run.owner_id)
    return run


def _entries(session: Session, run_id: UUID, rows: Sequence[AnalysisFile]) -> list[FileEntry]:
    with_text = results.files_with_excerpt(session, run_id, [row.id for row in rows])
    return [
        FileEntry(
            row.id,
            row.path,
            row.kind,
            row.size_bytes,
            row.language,
            row.exclusion_reason,
            row.parse_status,
            row.parse_note,
            row.error_lines,
            row.symbol_count,
            row.import_count,
            row.id in with_text,
        )
        for row in rows
    ]


def _summaries(session: Session, rows: Sequence[AnalysisRun]) -> list[RunSummary]:
    ids = [row.id for row in rows]
    latest = jobs.latest_jobs_by_run(session, ids)
    sources = {
        source_id: analyses.find_source(session, source_id)
        for source_id in {row.source_id for row in rows}
    }
    states = states_of(session, rows)
    failed = [row.id for row in rows if row.core_status == CORE_FAILED]
    # The same rule `retry` enforces, so the button is offered only when it would be accepted.
    retryable: set[UUID] = set()
    if failed:
        retryable = ledger.platform_refunded_runs(session, failed)
        retryable -= analyses.retried_run_ids(session, failed)
    return [
        _summary(
            row,
            latest.get(row.id),
            sources[row.source_id],
            states[row.id],
            can_retry=row.id in retryable,
        )
        for row in rows
    ]


def _summary(
    run: AnalysisRun,
    job: Job | None,
    source: RepositorySource | None,
    graph_state: GraphState,
    *,
    can_retry: bool,
) -> RunSummary:
    return RunSummary(
        graph_status=graph_state.status,
        graph_error_code=graph_state.error_code,
        availability=availability(run.core_status, graph_state),
        repository=None if source is None else f"{source.owner_name}/{source.repo_name}",
        visibility="unknown" if source is None else source.visibility,
        can_retry=can_retry and source is not None,
        coverage=run.coverage_summary,
        id=run.id,
        source_id=run.source_id,
        revision_type=run.revision_type,
        revision_name=run.revision_name,
        resolved_commit=run.resolved_commit,
        engine_version=run.engine_version,
        core_status=run.core_status,
        retry_of_run_id=run.retry_of_run_id,
        created_at=run.created_at,
        job_id=None if job is None else job.id,
        job_state=None if job is None else job.state,
    )
