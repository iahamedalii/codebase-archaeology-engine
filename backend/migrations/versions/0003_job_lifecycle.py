"""Job lifecycle (ADR-0015): a retry delay on jobs, and the privileges the worker and the API need.

Expand-only. One nullable column is added, and privileges are widened. The previously deployed
API keeps working against this schema, so code can be rolled back without a downgrade.

The API role (``cae_app``) gains one thing: it may mark a job as wanting to be cancelled. The worker
role (``cae_worker``) is created by hand when a worker is first deployed (sql/worker_role.sql); the
grants below apply whether it exists yet or not, exactly as for ``cae_app``.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-15
"""

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"

SCHEMA = "app"


def upgrade() -> None:
    op.add_column(
        "jobs", sa.Column("not_before", sa.DateTime(timezone=True), nullable=True), schema=SCHEMA
    )
    _grant_api_role()
    _grant_worker_role()


def _grant_api_role() -> None:
    # Cancellation is a request (cancel_requested); the worker finalises it, so the API needs no
    # access to runs or the quota ledger beyond Phase 4's.
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_app') then
            grant update (state, state_version, cancel_requested_at, updated_at)
              on app.jobs to cae_app;
          end if;
        end $$
        """
    )


def _grant_worker_role() -> None:
    # Only what Phase 5 code does. DELETE is limited to the two tables a finished cleanup removes;
    # everything below them goes with the foreign-key cascades. No DELETE on the quota ledger: its
    # purge is Phase 13 work (ADR-0006), and the ledger stays append-only until then.
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_worker') then
            grant usage on schema app to cae_worker;
            grant select on app.users, app.repository_sources, app.analysis_runs, app.jobs,
              app.job_attempts, app.dispatch_outbox, app.usage_events, app.cleanup_intents,
              app.cleanup_steps, app.graph_projections, app.analysis_files, app.source_snippets
              to cae_worker;
            -- Locking the account row (FOR NO KEY UPDATE) needs UPDATE on a column; none changes.
            grant update (updated_at) on app.users to cae_worker;
            grant update (core_status, started_at, parsing_started_at, completed_at,
              resolved_commit) on app.analysis_runs to cae_worker;
            grant update (state, stage, state_version, error_code, finished_at, updated_at,
              not_before) on app.jobs to cae_worker;
            grant insert on app.job_attempts, app.dispatch_outbox, app.usage_events
              to cae_worker;
            grant update (heartbeat_at, lease_expires_at, finished_at, outcome, error_code)
              on app.job_attempts to cae_worker;
            grant update (publish_attempts, available_at, published_at, last_error_code)
              on app.dispatch_outbox to cae_worker;
            grant update (status, attempts, next_attempt_at, completed_at, last_error_code)
              on app.cleanup_steps to cae_worker;
            grant update (completed_at) on app.cleanup_intents to cae_worker;
            grant delete on app.analysis_runs, app.repository_sources to cae_worker;
          end if;
        end $$
        """
    )


def downgrade() -> None:
    # For development only. Privileges are left as they are: they name columns that still exist.
    op.drop_column("jobs", "not_before", schema=SCHEMA)
