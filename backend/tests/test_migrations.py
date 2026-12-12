"""Migrations on a real PostgreSQL: from empty, back down, and no drift from the models."""

import pytest
from alembic import command
from sqlalchemy.exc import IntegrityError

from conftest import alembic_config, run_sql

TABLES = "select table_name from information_schema.tables where table_schema = 'app' order by 1"


def test_upgrade_from_empty_creates_the_schema(migrated_database: str) -> None:
    assert run_sql(migrated_database, TABLES) == [("alembic_version",), ("users",)]
    public = run_sql(
        migrated_database,
        "select count(*) from information_schema.tables where table_schema = 'public' "
        "and table_name in ('users', 'alembic_version')",
    )
    assert public == [(0,)]  # nothing lands in the schema Supabase exposes over HTTP


def test_the_models_and_the_migrations_agree(migrated_database: str) -> None:
    command.check(alembic_config())  # raises if autogenerate would produce any change


def test_downgrade_and_upgrade_again(migrated_database: str) -> None:
    command.downgrade(alembic_config(), "base")
    assert run_sql(migrated_database, TABLES) == [("alembic_version",)]
    command.upgrade(alembic_config(), "head")
    assert ("users",) in run_sql(migrated_database, TABLES)


def test_the_database_itself_refuses_an_unknown_status_and_a_duplicate_subject(
    migrated_database: str,
) -> None:
    insert = (
        "insert into app.users (auth_subject, provider, status) "
        "values ('00000000-0000-0000-0000-000000000001', 'google', :status) "
        "on conflict do nothing returning id"
    )
    assert len(run_sql(migrated_database, insert, status="active")) == 1
    assert run_sql(migrated_database, insert, status="active") == []
    with pytest.raises(IntegrityError, match="ck_users_status"):
        run_sql(migrated_database, "update app.users set status = 'owner'")
