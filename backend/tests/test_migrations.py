"""Migrations on a real PostgreSQL: from empty, forward, back down, and no drift from the models."""

import pytest
from alembic import command
from sqlalchemy.exc import IntegrityError

from conftest import alembic_config, run_sql

TABLES = "select table_name from information_schema.tables where table_schema = 'app' order by 1"
EXPECTED_TABLES = [
    "alembic_version",
    "analysis_files",
    "analysis_imports",
    "analysis_runs",
    "analysis_symbols",
    "cleanup_intents",
    "cleanup_steps",
    "dispatch_outbox",
    "github_connect_states",
    "github_connections",
    "graph_projections",
    "job_attempts",
    "jobs",
    "repository_sources",
    "source_snippets",
    "usage_events",
    "users",
]


def test_upgrade_from_empty_creates_the_schema(migrated_database: str) -> None:
    assert run_sql(migrated_database, TABLES) == [(name,) for name in EXPECTED_TABLES]
    public = run_sql(
        migrated_database,
        "select count(*) from information_schema.tables where table_schema = 'public' "
        "and table_name = any(:names)",
        names=EXPECTED_TABLES,
    )
    assert public == [(0,)]  # nothing lands in the schema Supabase exposes over HTTP


def test_the_models_and_the_migrations_agree(migrated_database: str) -> None:
    command.check(alembic_config())  # raises if autogenerate would produce any change


def test_downgrade_and_upgrade_again(migrated_database: str) -> None:
    command.downgrade(alembic_config(), "base")
    assert run_sql(migrated_database, TABLES) == [("alembic_version",)]
    command.upgrade(alembic_config(), "head")
    assert run_sql(migrated_database, TABLES) == [(name,) for name in EXPECTED_TABLES]


def test_upgrade_from_the_deployed_schema_keeps_existing_accounts(empty_database: str) -> None:
    command.upgrade(alembic_config(), "0001")
    run_sql(
        empty_database,
        "insert into app.users (auth_subject, provider) "
        "values ('00000000-0000-0000-0000-000000000009', 'github')",
    )
    command.upgrade(alembic_config(), "head")
    rows = run_sql(empty_database, "select provider, status, tier from app.users")
    assert rows == [("github", "active", "free")]


def test_the_previous_release_can_still_create_accounts(migrated_database: str) -> None:
    # Rolling the code back does not downgrade the database: an insert that knows nothing about
    # the new column must still work (ADR-0013).
    run_sql(
        migrated_database,
        "insert into app.users (auth_subject, provider) "
        "values ('00000000-0000-0000-0000-000000000010', 'google')",
    )
    assert run_sql(migrated_database, "select tier from app.users") == [("free",)]


def test_downgrade_to_the_previous_revision(migrated_database: str) -> None:
    command.downgrade(alembic_config(), "0001")
    assert run_sql(migrated_database, TABLES) == [("alembic_version",), ("users",)]
    command.upgrade(alembic_config(), "head")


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
