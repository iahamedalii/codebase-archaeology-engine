"""The relational model (ADR-0014). The database enforces the invariants, not only the code.

Statuses are ``varchar`` plus a ``check`` rather than PostgreSQL enum types: widening a check is a
small, backward-compatible migration, while changing an enum type is awkward to roll back.
"""

from datetime import datetime
from typing import Any
from uuid import UUID, uuid4

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    SmallInteger,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    false,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, MappedColumn, mapped_column

from app.persistence.base import SCHEMA, Base

# --- Accepted values. Application code uses these names; migrations spell them out literally. ---

STATUS_ACTIVE = "active"
STATUS_SUSPENDED = "suspended"
STATUS_DELETION_PENDING = "deletion_pending"
ACCOUNT_STATUSES = (STATUS_ACTIVE, STATUS_SUSPENDED, STATUS_DELETION_PENDING)
DEFAULT_TIER = "free"

VISIBILITIES = ("unknown", "public", "private")
REVISION_TYPES = ("default_branch", "branch", "tag", "commit")

# Core analysis status (ADR-0004). The graph projection has its own, separate status.
CORE_PENDING = "pending"
CORE_RUNNING = "running"
CORE_COMPLETED = "core_completed"
CORE_FAILED = "core_failed"
CORE_CANCELLED = "cancelled"
CORE_STATUSES = (CORE_PENDING, CORE_RUNNING, CORE_COMPLETED, CORE_FAILED, CORE_CANCELLED)

JOB_KIND_ANALYSIS = "analysis"
# Builds or rebuilds a run's graph (ADR-0019). The name dates from ADR-0004; it covers the first
# build too. It never changes the run's own status or its quota.
JOB_KIND_GRAPH = "graph_repair"
JOB_KINDS = (JOB_KIND_ANALYSIS, JOB_KIND_GRAPH)
JOB_QUEUED = "queued"
ACTIVE_JOB_STATES = (JOB_QUEUED, "running", "cancel_requested")
TERMINAL_JOB_STATES = ("cancelled", "completed", "failed")
JOB_STAGES = (
    "queued",
    "acquiring",
    "inventory",
    "parsing",
    "analysis",
    "persistence",
    "graph_projection",
    "cleanup",
)
ATTEMPT_OUTCOMES = ("succeeded", "failed", "cancelled", "abandoned")
# An attempt released on purpose (a worker told to stop) does not use up the job's attempts.
ERROR_WORKER_SHUTDOWN = "WORKER_SHUTDOWN"
ERROR_WORKER_LOST = "WORKER_LOST"
ERROR_JOB_TIMEOUT = "JOB_TIMEOUT"
EVENT_JOB_ENQUEUE = "job.enqueue"

# The engine's vocabulary (ADR-0018), spelled out here because persistence imports nothing above it.
PARSE_STATUSES = ("parsed", "partial", "failed", "skipped")
SYMBOL_KINDS = (
    "class",
    "interface",
    "struct",
    "union",
    "enum",
    "record",
    "annotation",
    "type_alias",
    "namespace",
    "function",
    "method",
    "constructor",
    "macro",
)
IMPORT_KINDS = (
    "import",
    "from",
    "require",
    "dynamic",
    "reexport",
    "static",
    "include_quote",
    "include_system",
    "source",
)
IMPORT_RESOLUTIONS = ("internal", "external", "ambiguous", "unresolved")

PROJECTION_STATUSES = ("pending", "writing", "validated", "failed", "cleanup")
SNIPPET_KINDS = ("symbol_definition", "finding_evidence", "file_excerpt")

# Quota ledger (ADR-0005). Reason codes say who caused a refund, which decides whether it is capped.
KIND_RESERVATION = "reservation"
KIND_REFUND = "refund"
REASON_NEW_ANALYSIS = "new_analysis"
REASON_REANALYSIS = "reanalysis"
REASON_RETRY = "retry"
RESERVATION_REASONS = (REASON_NEW_ANALYSIS, REASON_REANALYSIS, REASON_RETRY)
REASON_CANCELLED_BEFORE_PARSING = "cancelled_before_parsing"
REASON_FAILED_BEFORE_PARSING = "failed_before_parsing"
REASON_PLATFORM_FAILURE = "platform_failure"
USER_CAUSED_REFUND_REASONS = (REASON_CANCELLED_BEFORE_PARSING, REASON_FAILED_BEFORE_PARSING)
REFUND_REASONS = (*USER_CAUSED_REFUND_REASONS, REASON_PLATFORM_FAILURE)

TARGET_RUN = "run"
TARGET_SOURCE = "source"
TARGET_ACCOUNT = "account"
CLEANUP_TARGETS = (TARGET_RUN, TARGET_SOURCE, TARGET_ACCOUNT)
CLEANUP_STORES = ("postgres", "neo4j", "redis", "workspace", "auth_identity")
CLEANUP_STEP_STATUSES = ("pending", "done", "failed")

CONNECTION_ACTIVE = "active"
CONNECTION_DISCONNECTED = "disconnected"
CONNECTION_STATUSES = (CONNECTION_ACTIVE, CONNECTION_DISCONNECTED)

FILE_KINDS = ("file", "symlink", "submodule")


def _one_of(column: str, values: tuple[str, ...]) -> str:
    listed = ", ".join(f"'{value}'" for value in values)
    return f"{column} in ({listed})"


def _uuid_pk() -> MappedColumn[Any]:
    return mapped_column(
        Uuid, primary_key=True, default=uuid4, server_default=text("gen_random_uuid()")
    )


def _created_at() -> MappedColumn[Any]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


def _timestamp() -> MappedColumn[Any]:
    """An optional moment: empty until the thing it records has happened."""
    return mapped_column(DateTime(timezone=True))


# --- Accounts and repository sources ------------------------------------------------------------


class User(Base):
    """A local application account, mapped one-to-one to an identity-provider subject."""

    __tablename__ = "users"
    __table_args__ = (CheckConstraint(_one_of("status", ACCOUNT_STATUSES), name="status"),)

    id: Mapped[UUID] = _uuid_pk()
    auth_subject: Mapped[UUID] = mapped_column(Uuid, unique=True)
    # Contact data, not identity: not unique, may change or be absent.
    email: Mapped[str | None] = mapped_column(String(320))
    display_name: Mapped[str | None] = mapped_column(String(200))
    provider: Mapped[str] = mapped_column(String(32))
    status: Mapped[str] = mapped_column(String(16), server_default=STATUS_ACTIVE)
    # Names the quota policy that applies (ADR-0005 clause 5).
    tier: Mapped[str] = mapped_column(String(32), server_default=DEFAULT_TIER)
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _created_at()
    last_seen_at: Mapped[datetime] = _created_at()


class RepositorySource(Base):
    """A repository as one user added it. Rows are never shared between users (ADR-0014)."""

    __tablename__ = "repository_sources"
    __table_args__ = (
        UniqueConstraint("id", "owner_id", name="uq_repository_sources_id_owner_id"),
        CheckConstraint("host = 'github.com'", name="host"),
        CheckConstraint(
            "owner_name ~ '^[A-Za-z0-9._-]+$' and repo_name ~ '^[A-Za-z0-9._-]+$' "
            "and owner_name not in ('.', '..') and repo_name not in ('.', '..')",
            name="names",
        ),
        CheckConstraint("full_name_key = lower(owner_name || '/' || repo_name)", name="key"),
        CheckConstraint(_one_of("visibility", VISIBILITIES), name="visibility"),
        CheckConstraint("provider_repo_id > 0", name="provider_repo_id"),
        Index(
            "ux_repository_sources_live_name",
            "owner_id",
            "host",
            "full_name_key",
            unique=True,
            postgresql_where=text("deleted_at is null"),
        ),
        Index(
            "ux_repository_sources_live_provider_id",
            "owner_id",
            "host",
            "provider_repo_id",
            unique=True,
            postgresql_where=text("deleted_at is null and provider_repo_id is not null"),
        ),
        Index("ix_repository_sources_owner_id", "owner_id", "created_at"),
    )

    id: Mapped[UUID] = _uuid_pk()
    owner_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.users.id", ondelete="CASCADE"))
    host: Mapped[str] = mapped_column(String(64), server_default="github.com")
    owner_name: Mapped[str] = mapped_column(String(39))
    repo_name: Mapped[str] = mapped_column(String(100))
    # Lower-cased "owner/name": GitHub treats names case-insensitively.
    full_name_key: Mapped[str] = mapped_column(String(140))
    visibility: Mapped[str] = mapped_column(String(8), server_default="unknown")
    provider_repo_id: Mapped[int | None] = mapped_column(BigInteger)
    created_at: Mapped[datetime] = _created_at()
    deleted_at: Mapped[datetime | None] = _timestamp()


# --- Analyses, jobs, dispatch -------------------------------------------------------------------


class AnalysisRun(Base):
    """One execution over one revision and configuration. Never overwritten by another run."""

    __tablename__ = "analysis_runs"
    __table_args__ = (
        # The pair, not only the id: a run cannot belong to anyone but its source's owner.
        ForeignKeyConstraint(
            ["source_id", "owner_id"],
            [f"{SCHEMA}.repository_sources.id", f"{SCHEMA}.repository_sources.owner_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(_one_of("revision_type", REVISION_TYPES), name="revision_type"),
        CheckConstraint(
            "(revision_type = 'default_branch') = (revision_name is null)", name="revision_name"
        ),
        CheckConstraint("resolved_commit ~ '^([0-9a-f]{40}|[0-9a-f]{64})$'", name="commit"),
        CheckConstraint(_one_of("core_status", CORE_STATUSES), name="core_status"),
        CheckConstraint(
            "core_status <> 'core_completed' "
            "or (resolved_commit is not null and completed_at is not null)",
            name="completed_has_commit",
        ),
        CheckConstraint("config_version > 0", name="config_version"),
        CheckConstraint("jsonb_typeof(config) = 'object'", name="config_object"),
        Index(
            "ix_analysis_runs_owner_id",
            "owner_id",
            "created_at",
            postgresql_where=text("deleted_at is null"),
        ),
        Index("ix_analysis_runs_source_id", "source_id", "owner_id"),
        # An identical request while one is waiting or running cannot create a second run.
        Index(
            "ux_analysis_runs_active_request",
            "owner_id",
            "request_key",
            unique=True,
            postgresql_where=text("core_status in ('pending', 'running') and deleted_at is null"),
        ),
        # A failed run is retried once; a failed retry is retried from the retry.
        Index(
            "ux_analysis_runs_live_retry",
            "retry_of_run_id",
            unique=True,
            postgresql_where=text("retry_of_run_id is not null and deleted_at is null"),
        ),
        UniqueConstraint("reservation_id", name="uq_analysis_runs_reservation_id"),
    )

    id: Mapped[UUID] = _uuid_pk()
    owner_id: Mapped[UUID] = mapped_column(Uuid)
    source_id: Mapped[UUID] = mapped_column(Uuid)
    retry_of_run_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.analysis_runs.id", ondelete="SET NULL")
    )
    # The quota unit that paid for this run. Emptied only if the ledger row is later purged.
    reservation_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.usage_events.id", ondelete="SET NULL")
    )
    revision_type: Mapped[str] = mapped_column(String(16))
    revision_name: Mapped[str | None] = mapped_column(String(255))
    resolved_commit: Mapped[str | None] = mapped_column(String(64))
    engine_version: Mapped[str] = mapped_column(String(32))
    config_version: Mapped[int] = mapped_column(Integer)
    config: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default=text("'{}'::jsonb"))
    # Digest of what was asked for, used to recognise an identical request.
    request_key: Mapped[str] = mapped_column(String(64))
    core_status: Mapped[str] = mapped_column(String(16), server_default=CORE_PENDING)
    coverage_summary: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = _created_at()
    started_at: Mapped[datetime | None] = _timestamp()
    # Set once by the worker (Phase 5). Before it, a failure can be refunded; after it, not.
    parsing_started_at: Mapped[datetime | None] = _timestamp()
    completed_at: Mapped[datetime | None] = _timestamp()
    deleted_at: Mapped[datetime | None] = _timestamp()


class Job(Base):
    """A unit of background work. PostgreSQL, not the queue, says what state it is in."""

    __tablename__ = "jobs"
    __table_args__ = (
        CheckConstraint(_one_of("kind", JOB_KINDS), name="kind"),
        CheckConstraint(_one_of("state", ACTIVE_JOB_STATES + TERMINAL_JOB_STATES), name="state"),
        CheckConstraint(_one_of("stage", JOB_STAGES), name="stage"),
        CheckConstraint(
            _one_of("state", TERMINAL_JOB_STATES) + " = (finished_at is not null)", name="finished"
        ),
        CheckConstraint(
            "state <> 'cancel_requested' or cancel_requested_at is not null",
            name="cancel_requested",
        ),
        CheckConstraint("max_attempts between 1 and 10", name="max_attempts"),
        CheckConstraint("state_version >= 0", name="state_version"),
        Index(
            "ux_jobs_one_active_per_run",
            "run_id",
            "kind",
            unique=True,
            postgresql_where=text("state in ('queued', 'running', 'cancel_requested')"),
        ),
        Index("ix_jobs_run_id", "run_id"),
        Index(
            "ix_jobs_unfinished",
            "state",
            "updated_at",
            postgresql_where=text("state in ('queued', 'running', 'cancel_requested')"),
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{SCHEMA}.analysis_runs.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(16))
    state: Mapped[str] = mapped_column(String(16), server_default=JOB_QUEUED)
    stage: Mapped[str] = mapped_column(String(24), server_default="queued")
    # Incremented on every transition, so a worker can claim with "only if still at version n".
    state_version: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    max_attempts: Mapped[int] = mapped_column(SmallInteger, server_default=text("3"))
    error_code: Mapped[str | None] = mapped_column(String(64))
    correlation_id: Mapped[str | None] = mapped_column(String(64))
    cancel_requested_at: Mapped[datetime | None] = _timestamp()
    # A retry waits for this moment before it may be claimed (backoff). Empty means "now".
    not_before: Mapped[datetime | None] = _timestamp()
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _created_at()
    finished_at: Mapped[datetime | None] = _timestamp()


class JobAttempt(Base):
    """One worker's try at a job, with the lease that shows it is still alive (Phase 5)."""

    __tablename__ = "job_attempts"
    __table_args__ = (
        UniqueConstraint("job_id", "attempt_number", name="uq_job_attempts_job_id_number"),
        CheckConstraint("attempt_number > 0", name="attempt_number"),
        CheckConstraint(_one_of("outcome", ATTEMPT_OUTCOMES), name="outcome"),
        CheckConstraint("(finished_at is null) = (outcome is null)", name="finished"),
        Index(
            "ux_job_attempts_one_unfinished",
            "job_id",
            unique=True,
            postgresql_where=text("finished_at is null"),
        ),
        Index(
            "ix_job_attempts_lease",
            "lease_expires_at",
            postgresql_where=text("finished_at is null"),
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    job_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.jobs.id", ondelete="CASCADE"))
    attempt_number: Mapped[int] = mapped_column(SmallInteger)
    worker_id: Mapped[str] = mapped_column(String(128))
    started_at: Mapped[datetime] = _created_at()
    heartbeat_at: Mapped[datetime] = _created_at()
    lease_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = _timestamp()
    outcome: Mapped[str | None] = mapped_column(String(16))
    error_code: Mapped[str | None] = mapped_column(String(64))


class DispatchOutbox(Base):
    """The intent to queue a job, committed with the job, so a queue failure loses nothing."""

    __tablename__ = "dispatch_outbox"
    __table_args__ = (
        CheckConstraint(_one_of("event_type", (EVENT_JOB_ENQUEUE,)), name="event_type"),
        CheckConstraint("message_version > 0", name="message_version"),
        CheckConstraint("publish_attempts >= 0", name="publish_attempts"),
        Index(
            "ix_dispatch_outbox_unpublished",
            "available_at",
            postgresql_where=text("published_at is null"),
        ),
        Index("ix_dispatch_outbox_job_id", "job_id"),
    )

    id: Mapped[UUID] = _uuid_pk()
    job_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.jobs.id", ondelete="CASCADE"))
    event_type: Mapped[str] = mapped_column(String(32), server_default=EVENT_JOB_ENQUEUE)
    message_version: Mapped[int] = mapped_column(SmallInteger, server_default=text("1"))
    publish_attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    available_at: Mapped[datetime] = _created_at()
    created_at: Mapped[datetime] = _created_at()
    published_at: Mapped[datetime | None] = _timestamp()
    last_error_code: Mapped[str | None] = mapped_column(String(64))


class GraphProjection(Base):
    """Where the Neo4j copy of a run stands. Failure here never invalidates the run (ADR-0004)."""

    __tablename__ = "graph_projections"
    __table_args__ = (
        UniqueConstraint("run_id", "projection_version", name="uq_graph_projections_run_version"),
        CheckConstraint("projection_version > 0", name="projection_version"),
        CheckConstraint(_one_of("status", PROJECTION_STATUSES), name="status"),
        CheckConstraint("node_count >= 0 and edge_count >= 0", name="counts"),
        CheckConstraint(
            "status <> 'validated' or (node_count is not null and edge_count is not null)",
            name="validated_has_counts",
        ),
        CheckConstraint("status <> 'failed' or error_code is not null", name="failed_has_code"),
        CheckConstraint("auto_repairs >= 0", name="auto_repairs"),
    )

    id: Mapped[UUID] = _uuid_pk()
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{SCHEMA}.analysis_runs.id", ondelete="CASCADE")
    )
    projection_version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    node_count: Mapped[int | None] = mapped_column(Integer)
    edge_count: Mapped[int | None] = mapped_column(Integer)
    error_code: Mapped[str | None] = mapped_column(String(64))
    # Repairs the sweeper has queued since the graph was last validated (ADR-0019).
    auto_repairs: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    # When a validated graph was last confirmed to still be in Neo4j.
    checked_at: Mapped[datetime | None] = _timestamp()
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _created_at()


# --- Source excerpts (ADR-0003). Designed now, written in Phases 7 and 8. ----------------------


class AnalysisFile(Base):
    """A file seen by a run: what it is, and if it was left out of analysis, why. No content."""

    __tablename__ = "analysis_files"
    __table_args__ = (
        UniqueConstraint("run_id", "path", name="uq_analysis_files_run_id_path"),
        UniqueConstraint("run_id", "id", name="uq_analysis_files_run_id_id"),
        # Relative and normalised: no leading slash, no "..", no backslash. Short enough to index.
        CheckConstraint(
            r"path <> '' and octet_length(path) <= 2048 "
            r"and path !~ '(^/)|(^|/)\.\.(/|$)' and strpos(path, chr(92)) = 0",
            name="path",
        ),
        CheckConstraint(_one_of("kind", FILE_KINDS), name="kind"),
        CheckConstraint("size_bytes >= 0", name="size"),
        CheckConstraint(_one_of("parse_status", PARSE_STATUSES), name="parse_status"),
        CheckConstraint(
            "error_lines >= 0 and symbol_count >= 0 and import_count >= 0", name="parse_counts"
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{SCHEMA}.analysis_runs.id", ondelete="CASCADE")
    )
    path: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(String(16), server_default="file")
    size_bytes: Mapped[int] = mapped_column(BigInteger, server_default=text("0"))
    language: Mapped[str | None] = mapped_column(String(32))
    # Null means the file will be analysed.
    exclusion_reason: Mapped[str | None] = mapped_column(String(32))
    # Null for a file the engine does not parse (left out, or not a supported language).
    parse_status: Mapped[str | None] = mapped_column(String(16))
    parse_note: Mapped[str | None] = mapped_column(String(32))
    error_lines: Mapped[int | None] = mapped_column(Integer)
    symbol_count: Mapped[int | None] = mapped_column(Integer)
    import_count: Mapped[int | None] = mapped_column(Integer)


class AnalysisSymbol(Base):
    """A declaration found in a file. Names and signatures are untrusted repository text."""

    __tablename__ = "analysis_symbols"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "file_id"],
            [f"{SCHEMA}.analysis_files.run_id", f"{SCHEMA}.analysis_files.id"],
            ondelete="CASCADE",
        ),
        UniqueConstraint("run_id", "ordinal", name="uq_analysis_symbols_run_id_ordinal"),
        CheckConstraint(_one_of("kind", SYMBOL_KINDS), name="kind"),
        CheckConstraint("start_line >= 1 and end_line >= start_line", name="lines"),
        Index("ix_analysis_symbols_file", "run_id", "file_id", "ordinal"),
        # Without it, deleting a run would search the table once per symbol.
        Index(
            "ix_analysis_symbols_parent_id",
            "parent_id",
            postgresql_where=text("parent_id is not null"),
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    run_id: Mapped[UUID] = mapped_column(Uuid)
    file_id: Mapped[UUID] = mapped_column(Uuid)
    parent_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.analysis_symbols.id", ondelete="CASCADE")
    )
    ordinal: Mapped[int] = mapped_column(Integer)  # position in the run: path, then source order
    kind: Mapped[str] = mapped_column(String(16))
    name: Mapped[str] = mapped_column(String(200))
    qualified_name: Mapped[str] = mapped_column(String(500))
    signature: Mapped[str] = mapped_column(String(300))
    bases: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    annotations: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)


class AnalysisImport(Base):
    """An import statement, and which file of the run it names, if that can be told."""

    __tablename__ = "analysis_imports"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "file_id"],
            [f"{SCHEMA}.analysis_files.run_id", f"{SCHEMA}.analysis_files.id"],
            ondelete="CASCADE",
        ),
        ForeignKeyConstraint(
            ["run_id", "target_file_id"],
            [f"{SCHEMA}.analysis_files.run_id", f"{SCHEMA}.analysis_files.id"],
            name="fk_analysis_imports_target_file_id_analysis_files",
            ondelete="CASCADE",
        ),
        UniqueConstraint("run_id", "ordinal", name="uq_analysis_imports_run_id_ordinal"),
        CheckConstraint(_one_of("kind", IMPORT_KINDS), name="kind"),
        CheckConstraint(_one_of("resolution", IMPORT_RESOLUTIONS), name="resolution"),
        CheckConstraint("resolution = 'internal' or target_file_id is null", name="target"),
        CheckConstraint("line >= 1", name="line"),
        Index("ix_analysis_imports_file", "run_id", "file_id", "ordinal"),
        Index(
            "ix_analysis_imports_target",
            "run_id",
            "target_file_id",
            postgresql_where=text("target_file_id is not null"),
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    run_id: Mapped[UUID] = mapped_column(Uuid)
    file_id: Mapped[UUID] = mapped_column(Uuid)
    ordinal: Mapped[int] = mapped_column(Integer)
    line: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(String(16))
    specifier: Mapped[str] = mapped_column(String(500))
    names: Mapped[list[str]] = mapped_column(JSONB, server_default=text("'[]'::jsonb"))
    resolution: Mapped[str] = mapped_column(String(16))
    target_file_id: Mapped[UUID | None] = mapped_column(Uuid)


class SourceSnippet(Base):
    """A capped excerpt of repository source: untrusted text, never a whole-file copy."""

    __tablename__ = "source_snippets"
    __table_args__ = (
        ForeignKeyConstraint(
            ["run_id", "file_id"],
            [f"{SCHEMA}.analysis_files.run_id", f"{SCHEMA}.analysis_files.id"],
            ondelete="CASCADE",
        ),
        CheckConstraint("start_line >= 1 and end_line >= start_line", name="lines"),
        CheckConstraint(_one_of("kind", SNIPPET_KINDS), name="kind"),
        CheckConstraint("content_sha256 ~ '^[0-9a-f]{64}$'", name="digest"),
        CheckConstraint("byte_size > 0 and byte_size = octet_length(content)", name="size"),
        Index("ix_source_snippets_run_id", "run_id", "file_id"),
        Index(
            "ix_source_snippets_symbol_id",
            "symbol_id",
            postgresql_where=text("symbol_id is not null"),
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    run_id: Mapped[UUID] = mapped_column(Uuid)
    file_id: Mapped[UUID] = mapped_column(Uuid)
    symbol_id: Mapped[UUID | None] = mapped_column(
        ForeignKey(f"{SCHEMA}.analysis_symbols.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(String(32))
    start_line: Mapped[int] = mapped_column(Integer)
    end_line: Mapped[int] = mapped_column(Integer)
    content: Mapped[str] = mapped_column(Text)
    content_sha256: Mapped[str] = mapped_column(String(64))
    byte_size: Mapped[int] = mapped_column(Integer)
    redacted: Mapped[bool] = mapped_column(Boolean, server_default=false())
    created_at: Mapped[datetime] = _created_at()


# --- Quota ledger and deletion records. No foreign keys out: they outlive what they describe. ---


class UsageEvent(Base):
    """One line of the append-only quota ledger (ADR-0005). Holds no repository content."""

    __tablename__ = "usage_events"
    __table_args__ = (
        UniqueConstraint("id", "user_id", name="uq_usage_events_id_user_id"),
        # A second refund of one reservation is impossible, whatever the code does.
        UniqueConstraint("refunds_id", name="uq_usage_events_refunds_id"),
        ForeignKeyConstraint(
            ["refunds_id", "user_id"],
            [f"{SCHEMA}.usage_events.id", f"{SCHEMA}.usage_events.user_id"],
            ondelete="CASCADE",
        ),
        CheckConstraint(_one_of("kind", (KIND_RESERVATION, KIND_REFUND)), name="kind"),
        CheckConstraint(
            f"(kind = 'reservation' and {_one_of('reason', RESERVATION_REASONS)}) "
            f"or (kind = 'refund' and {_one_of('reason', REFUND_REASONS)})",
            name="reason",
        ),
        CheckConstraint("(kind = 'refund') = (refunds_id is not null)", name="refund_target"),
        CheckConstraint("kind = 'reservation' or idempotency_key is null", name="key_owner"),
        CheckConstraint(
            "(idempotency_key is null) = (request_fingerprint is null)", name="key_fingerprint"
        ),
        CheckConstraint("limit_applied >= 0 and window_seconds > 0", name="policy"),
        Index(
            "ux_usage_events_idempotency_key",
            "user_id",
            "idempotency_key",
            unique=True,
            postgresql_where=text("idempotency_key is not null"),
        ),
        Index(
            "ux_usage_events_reservation_per_run",
            "run_id",
            unique=True,
            postgresql_where=text("kind = 'reservation'"),
        ),
        Index("ix_usage_events_user_id", "user_id", "kind", "created_at"),
    )

    id: Mapped[UUID] = _uuid_pk()
    user_id: Mapped[UUID] = mapped_column(Uuid)
    kind: Mapped[str] = mapped_column(String(16))
    reason: Mapped[str] = mapped_column(String(32))
    run_id: Mapped[UUID] = mapped_column(Uuid)
    refunds_id: Mapped[UUID | None] = mapped_column(Uuid)
    idempotency_key: Mapped[str | None] = mapped_column(String(128))
    request_fingerprint: Mapped[str | None] = mapped_column(String(64))
    # The policy in force when the entry was written, so later changes stay explainable.
    tier: Mapped[str] = mapped_column(String(32))
    limit_applied: Mapped[int] = mapped_column(Integer)
    window_seconds: Mapped[int] = mapped_column(Integer)
    created_at: Mapped[datetime] = _created_at()


class CleanupIntent(Base):
    """A recorded request to delete something, written in the same transaction that hides it."""

    __tablename__ = "cleanup_intents"
    __table_args__ = (
        UniqueConstraint("target_type", "target_id", name="uq_cleanup_intents_target"),
        CheckConstraint(_one_of("target_type", CLEANUP_TARGETS), name="target_type"),
        # Account deletion (D-046) must still know the identity after the account row is gone.
        CheckConstraint("(target_type = 'account') = (auth_subject is not null)", name="subject"),
        Index(
            "ix_cleanup_intents_auth_subject",
            "auth_subject",
            postgresql_where=text("auth_subject is not null"),
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    target_type: Mapped[str] = mapped_column(String(16))
    target_id: Mapped[UUID] = mapped_column(Uuid)
    requested_by: Mapped[UUID] = mapped_column(Uuid)
    auth_subject: Mapped[UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = _created_at()
    completed_at: Mapped[datetime | None] = _timestamp()


class CleanupStep(Base):
    """One store to clean for one intent. Each step is retried on its own."""

    __tablename__ = "cleanup_steps"
    __table_args__ = (
        UniqueConstraint("intent_id", "store", "namespace_id", name="uq_cleanup_steps_target"),
        CheckConstraint(_one_of("store", CLEANUP_STORES), name="store"),
        CheckConstraint(_one_of("status", CLEANUP_STEP_STATUSES), name="status"),
        CheckConstraint("(status = 'done') = (completed_at is not null)", name="completed"),
        CheckConstraint("attempts >= 0", name="attempts"),
        Index(
            "ix_cleanup_steps_due",
            "next_attempt_at",
            postgresql_where=text("status <> 'done'"),
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    intent_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{SCHEMA}.cleanup_intents.id", ondelete="CASCADE")
    )
    store: Mapped[str] = mapped_column(String(16))
    # What to remove in that store: a run, source or account id, or the identity subject.
    namespace_id: Mapped[UUID] = mapped_column(Uuid)
    status: Mapped[str] = mapped_column(String(16), server_default="pending")
    attempts: Mapped[int] = mapped_column(Integer, server_default=text("0"))
    next_attempt_at: Mapped[datetime] = _created_at()
    completed_at: Mapped[datetime | None] = _timestamp()
    last_error_code: Mapped[str | None] = mapped_column(String(64))


# --- GitHub App connections (ADR-0016) -----------------------------------------------------------


class GitHubConnection(Base):
    """One person's GitHub App installation on their own account, proven by GitHub itself.

    Disconnecting empties the GitHub identifiers and keeps the row (the API never deletes rows).
    """

    __tablename__ = "github_connections"
    __table_args__ = (
        CheckConstraint(_one_of("status", CONNECTION_STATUSES), name="status"),
        CheckConstraint(
            "(status = 'active') = (installation_id is not null and account_id is not null "
            "and account_login is not null)",
            name="identity",
        ),
    )

    id: Mapped[UUID] = _uuid_pk()
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey(f"{SCHEMA}.users.id", ondelete="CASCADE"), unique=True
    )
    status: Mapped[str] = mapped_column(String(16))
    installation_id: Mapped[int | None] = mapped_column(BigInteger)
    account_id: Mapped[int | None] = mapped_column(BigInteger)
    account_login: Mapped[str | None] = mapped_column(String(39))
    created_at: Mapped[datetime] = _created_at()
    updated_at: Mapped[datetime] = _created_at()


class GitHubConnectState(Base):
    """A single-use, short-lived secret that ties GitHub's redirect to the person who started it.

    Only its hash is stored.
    """

    __tablename__ = "github_connect_states"
    __table_args__ = (Index("ix_github_connect_states_user_id", "user_id", "expires_at"),)

    id: Mapped[UUID] = _uuid_pk()
    user_id: Mapped[UUID] = mapped_column(ForeignKey(f"{SCHEMA}.users.id", ondelete="CASCADE"))
    state_sha256: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = _timestamp()
    created_at: Mapped[datetime] = _created_at()
