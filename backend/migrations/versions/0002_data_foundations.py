"""Data foundations: sources, analysis runs, jobs, dispatch, quota ledger, cleanup (ADR-0014).

Expand-only: new tables, one new column with a default, and one widened check on app.users. The
previously deployed API keeps working against this schema, so code can be rolled back without a
downgrade (ADR-0013).

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-13
"""

from datetime import datetime
from uuid import UUID

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002"
down_revision: str | None = "0001"

SCHEMA = "app"
ACTIVE_JOBS = "state in ('queued', 'running', 'cancel_requested')"

# Children before parents, for the downgrade.
NEW_TABLES = (
    "cleanup_steps",
    "cleanup_intents",
    "source_snippets",
    "analysis_files",
    "graph_projections",
    "dispatch_outbox",
    "job_attempts",
    "jobs",
    "analysis_runs",
    "usage_events",
    "repository_sources",
)


def _id() -> sa.Column[UUID]:
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _moment(name: str) -> sa.Column[datetime]:
    """A required timestamp that defaults to now."""
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _later(name: str) -> sa.Column[datetime]:
    """A timestamp that stays empty until the thing it records has happened."""
    return sa.Column(name, sa.DateTime(timezone=True), nullable=True)


def _check(table: str, name: str, condition: str) -> sa.CheckConstraint:
    return sa.CheckConstraint(condition, name=op.f(f"ck_{table}_{name}"))


def _foreign_key(
    name: str, columns: list[str], targets: list[str], ondelete: str
) -> sa.ForeignKeyConstraint:
    qualified = [f"{SCHEMA}.{target}" for target in targets]
    return sa.ForeignKeyConstraint(columns, qualified, name=op.f(name), ondelete=ondelete)


def _partial_index(
    name: str, table: str, columns: list[str], where: str, *, unique: bool = False
) -> None:
    op.create_index(
        name, table, columns, unique=unique, schema=SCHEMA, postgresql_where=sa.text(where)
    )


def upgrade() -> None:
    _upgrade_users()
    _create_repository_sources()
    _create_usage_events()
    _create_analysis_runs()
    _create_jobs()
    _create_graph_projections()
    _create_source_excerpts()
    _create_cleanup()
    _grant_runtime_role()


def _upgrade_users() -> None:
    op.add_column(
        "users",
        sa.Column("tier", sa.String(length=32), server_default="free", nullable=False),
        schema=SCHEMA,
    )
    op.drop_constraint(op.f("ck_users_status"), "users", schema=SCHEMA, type_="check")
    op.create_check_constraint(
        op.f("ck_users_status"),
        "users",
        "status in ('active', 'suspended', 'deletion_pending')",
        schema=SCHEMA,
    )


def _create_repository_sources() -> None:
    table = "repository_sources"
    op.create_table(
        table,
        _id(),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("host", sa.String(length=64), server_default="github.com", nullable=False),
        sa.Column("owner_name", sa.String(length=39), nullable=False),
        sa.Column("repo_name", sa.String(length=100), nullable=False),
        sa.Column("full_name_key", sa.String(length=140), nullable=False),
        sa.Column("visibility", sa.String(length=8), server_default="unknown", nullable=False),
        sa.Column("provider_repo_id", sa.BigInteger(), nullable=True),
        _moment("created_at"),
        _later("deleted_at"),
        _check(table, "host", "host = 'github.com'"),
        _check(
            table,
            "names",
            "owner_name ~ '^[A-Za-z0-9._-]+$' and repo_name ~ '^[A-Za-z0-9._-]+$' "
            "and owner_name not in ('.', '..') and repo_name not in ('.', '..')",
        ),
        _check(table, "key", "full_name_key = lower(owner_name || '/' || repo_name)"),
        _check(table, "visibility", "visibility in ('unknown', 'public', 'private')"),
        _check(table, "provider_repo_id", "provider_repo_id > 0"),
        _foreign_key("fk_repository_sources_owner_id_users", ["owner_id"], ["users.id"], "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_repository_sources")),
        sa.UniqueConstraint("id", "owner_id", name="uq_repository_sources_id_owner_id"),
        schema=SCHEMA,
    )
    _partial_index(
        "ux_repository_sources_live_name",
        table,
        ["owner_id", "host", "full_name_key"],
        "deleted_at is null",
        unique=True,
    )
    _partial_index(
        "ux_repository_sources_live_provider_id",
        table,
        ["owner_id", "host", "provider_repo_id"],
        "deleted_at is null and provider_repo_id is not null",
        unique=True,
    )
    op.create_index(
        "ix_repository_sources_owner_id", table, ["owner_id", "created_at"], schema=SCHEMA
    )


def _create_usage_events() -> None:
    table = "usage_events"
    op.create_table(
        table,
        _id(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("reason", sa.String(length=32), nullable=False),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("refunds_id", sa.Uuid(), nullable=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=True),
        sa.Column("request_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("tier", sa.String(length=32), nullable=False),
        sa.Column("limit_applied", sa.Integer(), nullable=False),
        sa.Column("window_seconds", sa.Integer(), nullable=False),
        _moment("created_at"),
        _check(table, "kind", "kind in ('reservation', 'refund')"),
        _check(
            table,
            "reason",
            "(kind = 'reservation' and reason in ('new_analysis', 'reanalysis', 'retry')) "
            "or (kind = 'refund' and reason in "
            "('cancelled_before_parsing', 'failed_before_parsing', 'platform_failure'))",
        ),
        _check(table, "refund_target", "(kind = 'refund') = (refunds_id is not null)"),
        _check(table, "key_owner", "kind = 'reservation' or idempotency_key is null"),
        _check(
            table,
            "key_fingerprint",
            "(idempotency_key is null) = (request_fingerprint is null)",
        ),
        _check(table, "policy", "limit_applied >= 0 and window_seconds > 0"),
        _foreign_key(
            "fk_usage_events_refunds_id_usage_events",
            ["refunds_id", "user_id"],
            ["usage_events.id", "usage_events.user_id"],
            "CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_usage_events")),
        sa.UniqueConstraint("id", "user_id", name="uq_usage_events_id_user_id"),
        sa.UniqueConstraint("refunds_id", name="uq_usage_events_refunds_id"),
        schema=SCHEMA,
    )
    _partial_index(
        "ux_usage_events_idempotency_key",
        table,
        ["user_id", "idempotency_key"],
        "idempotency_key is not null",
        unique=True,
    )
    _partial_index(
        "ux_usage_events_reservation_per_run",
        table,
        ["run_id"],
        "kind = 'reservation'",
        unique=True,
    )
    op.create_index(
        "ix_usage_events_user_id", table, ["user_id", "kind", "created_at"], schema=SCHEMA
    )


def _create_analysis_runs() -> None:
    table = "analysis_runs"
    op.create_table(
        table,
        _id(),
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("source_id", sa.Uuid(), nullable=False),
        sa.Column("retry_of_run_id", sa.Uuid(), nullable=True),
        sa.Column("reservation_id", sa.Uuid(), nullable=True),
        sa.Column("revision_type", sa.String(length=16), nullable=False),
        sa.Column("revision_name", sa.String(length=255), nullable=True),
        sa.Column("resolved_commit", sa.String(length=64), nullable=True),
        sa.Column("engine_version", sa.String(length=32), nullable=False),
        sa.Column("config_version", sa.Integer(), nullable=False),
        sa.Column(
            "config",
            postgresql.JSONB(astext_type=sa.Text()),
            server_default=sa.text("'{}'::jsonb"),
            nullable=False,
        ),
        sa.Column("request_key", sa.String(length=64), nullable=False),
        sa.Column("core_status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("coverage_summary", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        _moment("created_at"),
        _later("started_at"),
        _later("parsing_started_at"),
        _later("completed_at"),
        _later("deleted_at"),
        _check(
            table, "revision_type", "revision_type in ('default_branch', 'branch', 'tag', 'commit')"
        ),
        _check(
            table, "revision_name", "(revision_type = 'default_branch') = (revision_name is null)"
        ),
        _check(table, "commit", "resolved_commit ~ '^([0-9a-f]{40}|[0-9a-f]{64})$'"),
        _check(
            table,
            "core_status",
            "core_status in ('pending', 'running', 'core_completed', 'core_failed', 'cancelled')",
        ),
        _check(
            table,
            "completed_has_commit",
            "core_status <> 'core_completed' "
            "or (resolved_commit is not null and completed_at is not null)",
        ),
        _check(table, "config_version", "config_version > 0"),
        _check(table, "config_object", "jsonb_typeof(config) = 'object'"),
        _foreign_key(
            "fk_analysis_runs_source_id_repository_sources",
            ["source_id", "owner_id"],
            ["repository_sources.id", "repository_sources.owner_id"],
            "CASCADE",
        ),
        _foreign_key(
            "fk_analysis_runs_retry_of_run_id_analysis_runs",
            ["retry_of_run_id"],
            ["analysis_runs.id"],
            "SET NULL",
        ),
        _foreign_key(
            "fk_analysis_runs_reservation_id_usage_events",
            ["reservation_id"],
            ["usage_events.id"],
            "SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_runs")),
        sa.UniqueConstraint("reservation_id", name="uq_analysis_runs_reservation_id"),
        schema=SCHEMA,
    )
    _partial_index(
        "ix_analysis_runs_owner_id", table, ["owner_id", "created_at"], "deleted_at is null"
    )
    op.create_index("ix_analysis_runs_source_id", table, ["source_id", "owner_id"], schema=SCHEMA)
    _partial_index(
        "ux_analysis_runs_active_request",
        table,
        ["owner_id", "request_key"],
        "core_status in ('pending', 'running') and deleted_at is null",
        unique=True,
    )
    _partial_index(
        "ux_analysis_runs_live_retry",
        table,
        ["retry_of_run_id"],
        "retry_of_run_id is not null and deleted_at is null",
        unique=True,
    )


def _create_jobs() -> None:
    op.create_table(
        "jobs",
        _id(),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("state", sa.String(length=16), server_default="queued", nullable=False),
        sa.Column("stage", sa.String(length=24), server_default="queued", nullable=False),
        sa.Column("state_version", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("max_attempts", sa.SmallInteger(), server_default=sa.text("3"), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        sa.Column("correlation_id", sa.String(length=64), nullable=True),
        _later("cancel_requested_at"),
        _moment("created_at"),
        _moment("updated_at"),
        _later("finished_at"),
        _check("jobs", "kind", "kind in ('analysis', 'graph_repair')"),
        _check(
            "jobs",
            "state",
            "state in "
            "('queued', 'running', 'cancel_requested', 'cancelled', 'completed', 'failed')",
        ),
        _check(
            "jobs",
            "stage",
            "stage in ('queued', 'acquiring', 'inventory', 'parsing', 'analysis', "
            "'persistence', 'graph_projection', 'cleanup')",
        ),
        _check(
            "jobs",
            "finished",
            "state in ('cancelled', 'completed', 'failed') = (finished_at is not null)",
        ),
        _check(
            "jobs",
            "cancel_requested",
            "state <> 'cancel_requested' or cancel_requested_at is not null",
        ),
        _check("jobs", "max_attempts", "max_attempts between 1 and 10"),
        _check("jobs", "state_version", "state_version >= 0"),
        _foreign_key("fk_jobs_run_id_analysis_runs", ["run_id"], ["analysis_runs.id"], "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_jobs")),
        schema=SCHEMA,
    )
    _partial_index(
        "ux_jobs_one_active_per_run", "jobs", ["run_id", "kind"], ACTIVE_JOBS, unique=True
    )
    op.create_index("ix_jobs_run_id", "jobs", ["run_id"], schema=SCHEMA)
    _partial_index("ix_jobs_unfinished", "jobs", ["state", "updated_at"], ACTIVE_JOBS)

    table = "job_attempts"
    op.create_table(
        table,
        _id(),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("attempt_number", sa.SmallInteger(), nullable=False),
        sa.Column("worker_id", sa.String(length=128), nullable=False),
        _moment("started_at"),
        _moment("heartbeat_at"),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=False),
        _later("finished_at"),
        sa.Column("outcome", sa.String(length=16), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        _check(table, "attempt_number", "attempt_number > 0"),
        _check(table, "outcome", "outcome in ('succeeded', 'failed', 'cancelled', 'abandoned')"),
        _check(table, "finished", "(finished_at is null) = (outcome is null)"),
        _foreign_key("fk_job_attempts_job_id_jobs", ["job_id"], ["jobs.id"], "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_job_attempts")),
        sa.UniqueConstraint("job_id", "attempt_number", name="uq_job_attempts_job_id_number"),
        schema=SCHEMA,
    )
    _partial_index(
        "ux_job_attempts_one_unfinished", table, ["job_id"], "finished_at is null", unique=True
    )
    _partial_index("ix_job_attempts_lease", table, ["lease_expires_at"], "finished_at is null")

    table = "dispatch_outbox"
    op.create_table(
        table,
        _id(),
        sa.Column("job_id", sa.Uuid(), nullable=False),
        sa.Column("event_type", sa.String(length=32), server_default="job.enqueue", nullable=False),
        sa.Column(
            "message_version", sa.SmallInteger(), server_default=sa.text("1"), nullable=False
        ),
        sa.Column("publish_attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        _moment("available_at"),
        _moment("created_at"),
        _later("published_at"),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        _check(table, "event_type", "event_type in ('job.enqueue')"),
        _check(table, "message_version", "message_version > 0"),
        _check(table, "publish_attempts", "publish_attempts >= 0"),
        _foreign_key("fk_dispatch_outbox_job_id_jobs", ["job_id"], ["jobs.id"], "CASCADE"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_dispatch_outbox")),
        schema=SCHEMA,
    )
    _partial_index(
        "ix_dispatch_outbox_unpublished", table, ["available_at"], "published_at is null"
    )
    op.create_index("ix_dispatch_outbox_job_id", table, ["job_id"], schema=SCHEMA)


def _create_graph_projections() -> None:
    table = "graph_projections"
    op.create_table(
        table,
        _id(),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("projection_version", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("node_count", sa.Integer(), nullable=True),
        sa.Column("edge_count", sa.Integer(), nullable=True),
        sa.Column("error_code", sa.String(length=64), nullable=True),
        _moment("created_at"),
        _moment("updated_at"),
        _check(table, "projection_version", "projection_version > 0"),
        _check(
            table, "status", "status in ('pending', 'writing', 'validated', 'failed', 'cleanup')"
        ),
        _check(table, "counts", "node_count >= 0 and edge_count >= 0"),
        _check(
            table,
            "validated_has_counts",
            "status <> 'validated' or (node_count is not null and edge_count is not null)",
        ),
        _check(table, "failed_has_code", "status <> 'failed' or error_code is not null"),
        _foreign_key(
            "fk_graph_projections_run_id_analysis_runs",
            ["run_id"],
            ["analysis_runs.id"],
            "CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_graph_projections")),
        sa.UniqueConstraint(
            "run_id", "projection_version", name="uq_graph_projections_run_version"
        ),
        schema=SCHEMA,
    )


def _create_source_excerpts() -> None:
    table = "analysis_files"
    op.create_table(
        table,
        _id(),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("path", sa.Text(), nullable=False),
        _check(
            table,
            "path",
            r"path <> '' and octet_length(path) <= 2048 "
            r"and path !~ '(^/)|(^|/)\.\.(/|$)' and strpos(path, chr(92)) = 0",
        ),
        _foreign_key(
            "fk_analysis_files_run_id_analysis_runs",
            ["run_id"],
            ["analysis_runs.id"],
            "CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_files")),
        sa.UniqueConstraint("run_id", "path", name="uq_analysis_files_run_id_path"),
        sa.UniqueConstraint("run_id", "id", name="uq_analysis_files_run_id_id"),
        schema=SCHEMA,
    )

    table = "source_snippets"
    op.create_table(
        table,
        _id(),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("file_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=32), nullable=False),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("byte_size", sa.Integer(), nullable=False),
        sa.Column("redacted", sa.Boolean(), server_default=sa.false(), nullable=False),
        _moment("created_at"),
        _check(table, "lines", "start_line >= 1 and end_line >= start_line"),
        _check(table, "kind", "kind in ('symbol_definition', 'finding_evidence', 'file_excerpt')"),
        _check(table, "digest", "content_sha256 ~ '^[0-9a-f]{64}$'"),
        _check(table, "size", "byte_size > 0 and byte_size = octet_length(content)"),
        _foreign_key(
            "fk_source_snippets_run_id_analysis_files",
            ["run_id", "file_id"],
            ["analysis_files.run_id", "analysis_files.id"],
            "CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_source_snippets")),
        schema=SCHEMA,
    )
    op.create_index("ix_source_snippets_run_id", table, ["run_id", "file_id"], schema=SCHEMA)


def _create_cleanup() -> None:
    table = "cleanup_intents"
    op.create_table(
        table,
        _id(),
        sa.Column("target_type", sa.String(length=16), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("requested_by", sa.Uuid(), nullable=False),
        sa.Column("auth_subject", sa.Uuid(), nullable=True),
        _moment("created_at"),
        _later("completed_at"),
        _check(table, "target_type", "target_type in ('run', 'source', 'account')"),
        _check(table, "subject", "(target_type = 'account') = (auth_subject is not null)"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cleanup_intents")),
        sa.UniqueConstraint("target_type", "target_id", name="uq_cleanup_intents_target"),
        schema=SCHEMA,
    )
    _partial_index(
        "ix_cleanup_intents_auth_subject", table, ["auth_subject"], "auth_subject is not null"
    )

    table = "cleanup_steps"
    op.create_table(
        table,
        _id(),
        sa.Column("intent_id", sa.Uuid(), nullable=False),
        sa.Column("store", sa.String(length=16), nullable=False),
        sa.Column("namespace_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(length=16), server_default="pending", nullable=False),
        sa.Column("attempts", sa.Integer(), server_default=sa.text("0"), nullable=False),
        _moment("next_attempt_at"),
        _later("completed_at"),
        sa.Column("last_error_code", sa.String(length=64), nullable=True),
        _check(
            table,
            "store",
            "store in ('postgres', 'neo4j', 'redis', 'workspace', 'auth_identity')",
        ),
        _check(table, "status", "status in ('pending', 'done', 'failed')"),
        _check(table, "completed", "(status = 'done') = (completed_at is not null)"),
        _check(table, "attempts", "attempts >= 0"),
        _foreign_key(
            "fk_cleanup_steps_intent_id_cleanup_intents",
            ["intent_id"],
            ["cleanup_intents.id"],
            "CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_cleanup_steps")),
        sa.UniqueConstraint("intent_id", "store", "namespace_id", name="uq_cleanup_steps_target"),
        schema=SCHEMA,
    )
    _partial_index("ix_cleanup_steps_due", table, ["next_attempt_at"], "status <> 'done'")


def _grant_runtime_role() -> None:
    # Only what Phase 4 code does. Later phases widen this as their code needs it. No DELETE, and
    # the two updatable tables allow only the column that hides a row. The API's own role
    # (sql/runtime_role.sql) may be created before or after this migration.
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_app') then
            grant usage on schema app to cae_app;
            grant select, insert on app.repository_sources, app.analysis_runs, app.jobs,
              app.dispatch_outbox, app.usage_events, app.cleanup_intents, app.cleanup_steps
              to cae_app;
            grant update (deleted_at) on app.repository_sources to cae_app;
            grant update (deleted_at) on app.analysis_runs to cae_app;
            grant select on app.job_attempts, app.graph_projections, app.analysis_files,
              app.source_snippets to cae_app;
          end if;
        end $$
        """
    )


def downgrade() -> None:
    # For development only: it discards data. Production rolls back code, not the schema.
    for table in NEW_TABLES:
        op.drop_table(table, schema=SCHEMA)
    op.drop_constraint(op.f("ck_users_status"), "users", schema=SCHEMA, type_="check")
    op.create_check_constraint(
        op.f("ck_users_status"), "users", "status in ('active', 'suspended')", schema=SCHEMA
    )
    op.drop_column("users", "tier", schema=SCHEMA)
