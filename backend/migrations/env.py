"""Alembic environment. Migrations are an explicit release step, never run at API start-up."""

from alembic import context
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.pool import NullPool

from app.config import load_settings
from app.persistence.base import SCHEMA, Base
from app.persistence.models import User  # noqa: F401 - registers the table on Base.metadata


def _include_name(name: str | None, type_: str, _parents: object) -> bool:
    # Only this application's schema: autogenerate must never touch Supabase's own schemas.
    return name == SCHEMA if type_ == "schema" else True


def run() -> None:
    if context.is_offline_mode():
        raise SystemExit("offline (--sql) mode is not supported; run against a database")
    url = load_settings().schema_database_url
    if url is None:
        raise SystemExit("set CAE_MIGRATION_DATABASE_URL (or CAE_DATABASE_URL) first")
    target = make_url(url)
    # Which database is about to change, without the password.
    print(f"Migrating database {target.database!r} on {target.host}:{target.port or 5432}")
    engine = create_engine(url, poolclass=NullPool)
    with engine.connect() as connection:
        connection.execute(text(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}"))
        connection.commit()
        context.configure(
            connection=connection,
            target_metadata=Base.metadata,
            version_table_schema=SCHEMA,
            include_schemas=True,
            include_name=_include_name,
        )
        with context.begin_transaction():
            context.run_migrations()


run()
