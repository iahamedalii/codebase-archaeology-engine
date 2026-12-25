"""Least privilege, checked against PostgreSQL itself by acting as ``cae_app``."""

from collections.abc import Iterator

import pytest
from alembic import command
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from app.application.analyses import RepositoryRef, SubmissionOutcome
from app.application.quota import RefundOutcome
from app.application.results import ResultService
from conftest import (
    BACKEND,
    Services,
    alembic_config,
    build_services,
    create_account,
    finish_jobs,
    run_sql,
)

CREATE_ROLE = """
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'cae_app') then
    create role cae_app nologin;
  end if;
end $$
"""


@pytest.fixture
def role_database(empty_database: str) -> str:
    """Migrated with the API's role already present, as in production."""
    run_sql(empty_database, CREATE_ROLE)
    command.upgrade(alembic_config(), "head")
    return empty_database


def _as_runtime_role(url: str) -> str:
    parsed = make_url(url).update_query_dict({"options": "-c role=cae_app"})
    return parsed.render_as_string(hide_password=False)


@pytest.fixture
def restricted(role_database: str) -> Iterator[Services]:
    """The use cases, connected with only the API's privileges."""
    services = build_services(_as_runtime_role(role_database))
    yield services
    services.database.dispose()


def test_every_phase_4_use_case_works_with_the_api_role(
    role_database: str, restricted: Services
) -> None:
    assert run_sql(restricted.url, "select current_user") == [("cae_app",)]
    account = create_account(role_database)

    first = restricted.analyses.submit(account, RepositoryRef("octo", "one"))
    assert first.outcome is SubmissionOutcome.CREATED
    finish_jobs(role_database, first.run_id, "failed")  # the worker's work, not the API's
    run_sql(
        role_database,
        "update app.analysis_runs set core_status = 'core_failed' where id = :run",
        run=first.run_id,
    )
    assert restricted.quota.refund(first.run_id, "platform_failure") is RefundOutcome.REFUNDED
    again = restricted.analyses.retry(account, first.run_id)
    finish_jobs(role_database, again.run_id)

    assert len(restricted.analyses.list_runs(account)) == 2
    assert restricted.quota.status(account).used == 1
    source_id = restricted.analyses.get_run(account, again.run_id).source_id
    restricted.deletion.delete_run(account, first.run_id)
    restricted.deletion.delete_source(account, source_id)
    assert restricted.analyses.list_runs(account) == []


FORBIDDEN = [
    "delete from app.users",
    "delete from app.analysis_runs",
    "delete from app.usage_events",
    "truncate app.usage_events",
    "update app.usage_events set reason = 'platform_failure'",  # the ledger is append-only
    "update app.analysis_runs set core_status = 'core_completed'",
    "update app.analysis_runs set owner_id = owner_id",
    "update app.repository_sources set repo_name = repo_name",
    # The API may set jobs.state (the cancel request, KI-32) but nothing else about a job.
    "update app.jobs set stage = 'parsing'",
    "update app.jobs set finished_at = now()",
    "update app.cleanup_steps set status = 'done'",
    "insert into app.job_attempts default values",
    "insert into app.source_snippets default values",
    "insert into app.analysis_symbols default values",
    "insert into app.analysis_imports default values",
    "delete from app.analysis_symbols",
    "delete from app.analysis_imports",
    "create table app.sneaky (id int)",
    "drop table app.usage_events",
]


@pytest.mark.parametrize("statement", FORBIDDEN)
def test_the_api_role_may_not(role_database: str, statement: str) -> None:
    engine = create_engine(_as_runtime_role(role_database))
    try:
        with (
            pytest.raises(ProgrammingError, match=r"permission denied|must be owner"),
            engine.begin() as connection,
        ):
            connection.execute(text(statement))
    finally:
        engine.dispose()


def _privileges(url: str) -> list[tuple[object, ...]]:
    tables = run_sql(
        url,
        "select table_name, '', privilege_type from information_schema.role_table_grants "
        "where grantee = 'cae_app' and table_schema = 'app'",
    )
    columns = run_sql(
        url,
        "select table_name, column_name, privilege_type "
        "from information_schema.column_privileges "
        "where grantee = 'cae_app' and table_schema = 'app'",
    )
    return sorted(tables + columns, key=str)


def test_the_api_role_can_read_results(role_database: str, restricted: Services) -> None:
    account = create_account(role_database)
    run_id = restricted.analyses.submit(account, RepositoryRef("octo", "one")).run_id
    results = ResultService(restricted.database)

    assert results.list_symbols(account, run_id).items == []
    assert results.list_imports(account, run_id).items == []


def test_the_setup_script_grants_exactly_what_the_migrations_grant(role_database: str) -> None:
    from_migrations = _privileges(role_database)
    assert from_migrations
    assert not [row for row in from_migrations if row[2] in ("DELETE", "TRUNCATE")]
    run_sql(role_database, "revoke all on all tables in schema app from cae_app")
    assert _privileges(role_database) == []

    script = (BACKEND / "sql" / "runtime_role.sql").read_text(encoding="utf-8")
    script = "\n".join(
        line for line in script.splitlines() if not line.startswith(("--", "create role"))
    )
    engine = create_engine(role_database)
    try:
        with engine.begin() as connection:
            # Several statements in one string: send it without parameters.
            connection.execution_options(no_parameters=True).exec_driver_sql(script)
    finally:
        engine.dispose()

    assert _privileges(role_database) == from_migrations
