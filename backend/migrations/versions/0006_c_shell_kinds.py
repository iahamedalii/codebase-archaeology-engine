"""Allow C macros and shell ``source`` imports (ADR-0018 addendum, AM-15).

Widens two check constraints. The previous release keeps working: it never writes the new values.
Downgrading removes the rows that use them, which only a new analysis could bring back.

Revision ID: 0006
Revises: 0005
Create Date: 2026-12-25
"""

from alembic import op

revision: str = "0006"
down_revision: str | None = "0005"

SCHEMA = "app"

_SYMBOLS = (
    "'class', 'interface', 'struct', 'union', 'enum', 'record', 'annotation', 'type_alias', "
    "'namespace', 'function', 'method', 'constructor'"
)
_IMPORTS = (
    "'import', 'from', 'require', 'dynamic', 'reexport', 'static', 'include_quote', "
    "'include_system'"
)


def _kinds(table: str, values: str) -> None:
    name = op.f(f"ck_{table}_kind")
    op.drop_constraint(name, table, schema=SCHEMA, type_="check")
    op.create_check_constraint(name, table, f"kind in ({values})", schema=SCHEMA)


def upgrade() -> None:
    _kinds("analysis_symbols", f"{_SYMBOLS}, 'macro'")
    _kinds("analysis_imports", f"{_IMPORTS}, 'source'")


def downgrade() -> None:
    op.execute("delete from app.analysis_symbols where kind = 'macro'")
    op.execute("delete from app.analysis_imports where kind = 'source'")
    _kinds("analysis_symbols", _SYMBOLS)
    _kinds("analysis_imports", _IMPORTS)
