"""Graph projection bookkeeping and the worker's right to queue graph jobs (ADR-0019).

Adds two columns with defaults and widens grants, so the previous release keeps working. The
previous release cannot run graph jobs: if any are queued when rolling back, finish or cancel them
first (its worker leaves them queued, and its API would count them against the active-run limit).

Revision ID: 0007
Revises: 0006
Create Date: 2026-12-27
"""

import sqlalchemy as sa
from alembic import op

revision: str = "0007"
down_revision: str | None = "0006"

SCHEMA = "app"


def upgrade() -> None:
    op.add_column(
        "graph_projections",
        sa.Column("auto_repairs", sa.Integer(), server_default=sa.text("0"), nullable=False),
        schema=SCHEMA,
    )
    op.add_column(
        "graph_projections",
        sa.Column("checked_at", sa.DateTime(timezone=True), nullable=True),
        schema=SCHEMA,
    )
    op.create_check_constraint(
        op.f("ck_graph_projections_auto_repairs"),
        "graph_projections",
        "auto_repairs >= 0",
        schema=SCHEMA,
    )
    # The worker creates the graph job when an analysis completes, and keeps its status. The API
    # needs nothing new: it already reads projections and queues jobs.
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_worker') then
            grant insert on app.jobs, app.graph_projections to cae_worker;
            grant update (status, node_count, edge_count, error_code, updated_at, auto_repairs,
              checked_at) on app.graph_projections to cae_worker;
          end if;
        end $$
        """
    )


def downgrade() -> None:
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_worker') then
            revoke insert on app.jobs, app.graph_projections from cae_worker;
            revoke update (status, node_count, edge_count, error_code, updated_at, auto_repairs,
              checked_at) on app.graph_projections from cae_worker;
          end if;
        end $$
        """
    )
    op.drop_constraint(
        op.f("ck_graph_projections_auto_repairs"),
        "graph_projections",
        schema=SCHEMA,
        type_="check",
    )
    op.drop_column("graph_projections", "checked_at", schema=SCHEMA)
    op.drop_column("graph_projections", "auto_repairs", schema=SCHEMA)
