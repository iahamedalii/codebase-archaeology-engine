"""Repository acquisition (ADR-0016, ADR-0017): GitHub App connections and the file inventory.

Expand-only. Four defaulted or nullable columns are added to ``analysis_files`` and two tables are
created, so the previously deployed API keeps working and code can be rolled back without a
downgrade. No role gains DELETE.

Revision ID: 0004
Revises: 0003
Create Date: 2026-12-22
"""

import sqlalchemy as sa
from alembic import op

revision: str = "0004"
down_revision: str | None = "0003"

SCHEMA = "app"
FILES = "analysis_files"
CONNECTIONS = "github_connections"
STATES = "github_connect_states"


def _id() -> "sa.Column[object]":
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _moment(name: str) -> "sa.Column[object]":
    return sa.Column(name, sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False)


def _user_fk(table: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["user_id"],
        [f"{SCHEMA}.users.id"],
        name=op.f(f"fk_{table}_user_id_users"),
        ondelete="CASCADE",
    )


def upgrade() -> None:
    _inventory_columns()
    _connections()
    _grant_api_role()
    _grant_worker_role()


def _inventory_columns() -> None:
    op.add_column(
        FILES,
        sa.Column("kind", sa.String(16), server_default="file", nullable=False),
        schema=SCHEMA,
    )
    op.add_column(
        FILES,
        sa.Column("size_bytes", sa.BigInteger(), server_default=sa.text("0"), nullable=False),
        schema=SCHEMA,
    )
    op.add_column(FILES, sa.Column("language", sa.String(32), nullable=True), schema=SCHEMA)
    op.add_column(FILES, sa.Column("exclusion_reason", sa.String(32), nullable=True), schema=SCHEMA)
    op.create_check_constraint(
        op.f("ck_analysis_files_kind"),
        FILES,
        "kind in ('file', 'symlink', 'submodule')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        op.f("ck_analysis_files_size"), FILES, "size_bytes >= 0", schema=SCHEMA
    )


def _connections() -> None:
    op.create_table(
        CONNECTIONS,
        _id(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("installation_id", sa.BigInteger(), nullable=True),
        sa.Column("account_id", sa.BigInteger(), nullable=True),
        sa.Column("account_login", sa.String(39), nullable=True),
        _moment("created_at"),
        _moment("updated_at"),
        sa.CheckConstraint(
            "status in ('active', 'disconnected')", name=op.f("ck_github_connections_status")
        ),
        sa.CheckConstraint(
            "(status = 'active') = (installation_id is not null and account_id is not null "
            "and account_login is not null)",
            name=op.f("ck_github_connections_identity"),
        ),
        _user_fk(CONNECTIONS),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_github_connections")),
        sa.UniqueConstraint("user_id", name=op.f("uq_github_connections_user_id")),
        schema=SCHEMA,
    )
    op.create_table(
        STATES,
        _id(),
        sa.Column("user_id", sa.Uuid(), nullable=False),
        sa.Column("state_sha256", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("consumed_at", sa.DateTime(timezone=True), nullable=True),
        _moment("created_at"),
        _user_fk(STATES),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_github_connect_states")),
        sa.UniqueConstraint("state_sha256", name=op.f("uq_github_connect_states_state_sha256")),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_github_connect_states_user_id", STATES, ["user_id", "expires_at"], schema=SCHEMA
    )


def _grant_api_role() -> None:
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_app') then
            grant select, insert on app.github_connections, app.github_connect_states to cae_app;
            grant update (status, installation_id, account_id, account_login, updated_at)
              on app.github_connections to cae_app;
            grant update (consumed_at) on app.github_connect_states to cae_app;
          end if;
        end $$
        """
    )


def _grant_worker_role() -> None:
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_worker') then
            grant select on app.github_connections to cae_worker;
            grant insert on app.analysis_files to cae_worker;
            grant update (coverage_summary) on app.analysis_runs to cae_worker;
            grant update (visibility, provider_repo_id) on app.repository_sources to cae_worker;
          end if;
        end $$
        """
    )


def downgrade() -> None:
    # For development only.
    op.drop_table(STATES, schema=SCHEMA)
    op.drop_table(CONNECTIONS, schema=SCHEMA)
    op.drop_constraint(op.f("ck_analysis_files_size"), FILES, schema=SCHEMA, type_="check")
    op.drop_constraint(op.f("ck_analysis_files_kind"), FILES, schema=SCHEMA, type_="check")
    for column in ("exclusion_reason", "language", "size_bytes", "kind"):
        op.drop_column(FILES, column, schema=SCHEMA)
