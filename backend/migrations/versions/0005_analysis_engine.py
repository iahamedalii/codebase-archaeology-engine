"""Symbols, imports and parse results (ADR-0018).

Expand-only: five nullable columns on ``analysis_files``, one on ``source_snippets``, and two new
tables. The previously deployed API keeps working, and code can be rolled back without a downgrade.
No role gains UPDATE or DELETE.

Revision ID: 0005
Revises: 0004
Create Date: 2026-12-24
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0005"
down_revision: str | None = "0004"

SCHEMA = "app"
FILES = "analysis_files"
SYMBOLS = "analysis_symbols"
IMPORTS = "analysis_imports"
SNIPPETS = "source_snippets"


def upgrade() -> None:
    _parse_columns()
    _symbols()
    _imports()
    _snippet_symbol()
    _grant_api_role()
    _grant_worker_role()


def _id() -> "sa.Column[object]":
    return sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False)


def _list(name: str) -> "sa.Column[object]":
    return sa.Column(
        name, postgresql.JSONB(), server_default=sa.text("'[]'::jsonb"), nullable=False
    )


def _file_fk(table: str, column: str, name: str) -> sa.ForeignKeyConstraint:
    return sa.ForeignKeyConstraint(
        ["run_id", column],
        [f"{SCHEMA}.{FILES}.run_id", f"{SCHEMA}.{FILES}.id"],
        name=op.f(name),
        ondelete="CASCADE",
    )


def _parse_columns() -> None:
    op.add_column(FILES, sa.Column("parse_status", sa.String(16), nullable=True), schema=SCHEMA)
    op.add_column(FILES, sa.Column("parse_note", sa.String(32), nullable=True), schema=SCHEMA)
    for name in ("error_lines", "symbol_count", "import_count"):
        op.add_column(FILES, sa.Column(name, sa.Integer(), nullable=True), schema=SCHEMA)
    op.create_check_constraint(
        op.f("ck_analysis_files_parse_status"),
        FILES,
        "parse_status in ('parsed', 'partial', 'failed', 'skipped')",
        schema=SCHEMA,
    )
    op.create_check_constraint(
        op.f("ck_analysis_files_parse_counts"),
        FILES,
        "error_lines >= 0 and symbol_count >= 0 and import_count >= 0",
        schema=SCHEMA,
    )


def _symbols() -> None:
    op.create_table(
        SYMBOLS,
        _id(),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("file_id", sa.Uuid(), nullable=False),
        sa.Column("parent_id", sa.Uuid(), nullable=True),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("qualified_name", sa.String(500), nullable=False),
        sa.Column("signature", sa.String(300), nullable=False),
        _list("bases"),
        _list("annotations"),
        sa.Column("start_line", sa.Integer(), nullable=False),
        sa.Column("end_line", sa.Integer(), nullable=False),
        sa.CheckConstraint(
            "kind in ('class', 'interface', 'struct', 'union', 'enum', 'record', 'annotation', "
            "'type_alias', 'namespace', 'function', 'method', 'constructor')",
            name=op.f("ck_analysis_symbols_kind"),
        ),
        sa.CheckConstraint(
            "start_line >= 1 and end_line >= start_line", name=op.f("ck_analysis_symbols_lines")
        ),
        _file_fk(SYMBOLS, "file_id", "fk_analysis_symbols_run_id_analysis_files"),
        sa.ForeignKeyConstraint(
            ["parent_id"],
            [f"{SCHEMA}.{SYMBOLS}.id"],
            name=op.f("fk_analysis_symbols_parent_id_analysis_symbols"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_symbols")),
        sa.UniqueConstraint("run_id", "ordinal", name="uq_analysis_symbols_run_id_ordinal"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_analysis_symbols_file", SYMBOLS, ["run_id", "file_id", "ordinal"], schema=SCHEMA
    )
    op.create_index(
        "ix_analysis_symbols_parent_id",
        SYMBOLS,
        ["parent_id"],
        schema=SCHEMA,
        postgresql_where=sa.text("parent_id is not null"),
    )


def _imports() -> None:
    op.create_table(
        IMPORTS,
        _id(),
        sa.Column("run_id", sa.Uuid(), nullable=False),
        sa.Column("file_id", sa.Uuid(), nullable=False),
        sa.Column("ordinal", sa.Integer(), nullable=False),
        sa.Column("line", sa.Integer(), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("specifier", sa.String(500), nullable=False),
        _list("names"),
        sa.Column("resolution", sa.String(16), nullable=False),
        sa.Column("target_file_id", sa.Uuid(), nullable=True),
        sa.CheckConstraint(
            "kind in ('import', 'from', 'require', 'dynamic', 'reexport', 'static', "
            "'include_quote', 'include_system')",
            name=op.f("ck_analysis_imports_kind"),
        ),
        sa.CheckConstraint(
            "resolution in ('internal', 'external', 'ambiguous', 'unresolved')",
            name=op.f("ck_analysis_imports_resolution"),
        ),
        sa.CheckConstraint(
            "resolution = 'internal' or target_file_id is null",
            name=op.f("ck_analysis_imports_target"),
        ),
        sa.CheckConstraint("line >= 1", name=op.f("ck_analysis_imports_line")),
        _file_fk(IMPORTS, "file_id", "fk_analysis_imports_run_id_analysis_files"),
        _file_fk(IMPORTS, "target_file_id", "fk_analysis_imports_target_file_id_analysis_files"),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_analysis_imports")),
        sa.UniqueConstraint("run_id", "ordinal", name="uq_analysis_imports_run_id_ordinal"),
        schema=SCHEMA,
    )
    op.create_index(
        "ix_analysis_imports_file", IMPORTS, ["run_id", "file_id", "ordinal"], schema=SCHEMA
    )
    op.create_index(
        "ix_analysis_imports_target",
        IMPORTS,
        ["run_id", "target_file_id"],
        schema=SCHEMA,
        postgresql_where=sa.text("target_file_id is not null"),
    )


def _snippet_symbol() -> None:
    op.add_column(SNIPPETS, sa.Column("symbol_id", sa.Uuid(), nullable=True), schema=SCHEMA)
    op.create_foreign_key(
        op.f("fk_source_snippets_symbol_id_analysis_symbols"),
        SNIPPETS,
        SYMBOLS,
        ["symbol_id"],
        ["id"],
        source_schema=SCHEMA,
        referent_schema=SCHEMA,
        ondelete="CASCADE",
    )
    op.create_index(
        "ix_source_snippets_symbol_id",
        SNIPPETS,
        ["symbol_id"],
        schema=SCHEMA,
        postgresql_where=sa.text("symbol_id is not null"),
    )


def _grant_api_role() -> None:
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_app') then
            grant select on app.analysis_symbols, app.analysis_imports to cae_app;
          end if;
        end $$
        """
    )


def _grant_worker_role() -> None:
    op.execute(
        """
        do $$ begin
          if exists (select 1 from pg_roles where rolname = 'cae_worker') then
            grant select, insert on app.analysis_symbols, app.analysis_imports to cae_worker;
            grant insert on app.source_snippets to cae_worker;
          end if;
        end $$
        """
    )


def downgrade() -> None:
    # For development only.
    op.drop_index("ix_source_snippets_symbol_id", SNIPPETS, schema=SCHEMA)
    op.drop_constraint(
        op.f("fk_source_snippets_symbol_id_analysis_symbols"),
        SNIPPETS,
        schema=SCHEMA,
        type_="foreignkey",
    )
    op.drop_column(SNIPPETS, "symbol_id", schema=SCHEMA)
    op.drop_table(IMPORTS, schema=SCHEMA)
    op.drop_table(SYMBOLS, schema=SCHEMA)
    op.drop_constraint(op.f("ck_analysis_files_parse_counts"), FILES, schema=SCHEMA, type_="check")
    op.drop_constraint(op.f("ck_analysis_files_parse_status"), FILES, schema=SCHEMA, type_="check")
    for name in ("import_count", "symbol_count", "error_lines", "parse_note", "parse_status"):
        op.drop_column(FILES, name, schema=SCHEMA)
