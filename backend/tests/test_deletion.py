"""Deletion at the PostgreSQL level (ADR-0006): hide, record the cleanup, and cascade."""

from functools import partial
from uuid import UUID

import pytest

from app.application.accounts import Account
from app.application.analyses import RepositoryRef, SubmissionOutcome
from app.application.errors import ResourceBusyError, ResourceNotFoundError
from conftest import Services, create_account, finish_jobs, run_sql

REPOSITORY = RepositoryRef("octo", "widgets")
STEPS = (
    "select s.store, s.namespace_id, s.status from app.cleanup_steps s "
    "where s.intent_id = :intent order by s.store, s.namespace_id"
)


def _finished_run(services: Services, account: Account, name: str = "widgets") -> UUID:
    run = services.analyses.submit(account, RepositoryRef("octo", name)).run_id
    finish_jobs(services.url, run)
    return run


def test_deleting_an_analysis_hides_it_and_records_a_step_per_store(services: Services) -> None:
    account = create_account(services.url)
    run = _finished_run(services, account)

    intent = services.deletion.delete_run(account, run)

    with pytest.raises(ResourceNotFoundError):
        services.analyses.get_run(account, run)
    assert services.analyses.list_runs(account) == []
    assert run_sql(services.url, STEPS, intent=intent) == [
        (store, run, "pending") for store in ("neo4j", "postgres", "redis", "workspace")
    ]
    with pytest.raises(ResourceNotFoundError):
        services.deletion.delete_run(account, run)


def test_an_analysis_with_an_active_job_cannot_be_deleted(services: Services) -> None:
    account = create_account(services.url)
    run = services.analyses.submit(account, REPOSITORY).run_id
    source = services.analyses.get_run(account, run).source_id

    for attempt in (
        partial(services.deletion.delete_run, account, run),
        partial(services.deletion.delete_source, account, source),
    ):
        with pytest.raises(ResourceBusyError):
            attempt()

    assert [r.id for r in services.analyses.list_runs(account)] == [run]
    assert run_sql(services.url, "select count(*) from app.cleanup_intents") == [(0,)]


def test_deleting_a_repository_hides_all_its_analyses(services: Services) -> None:
    account = create_account(services.url)
    first = _finished_run(services, account)
    source = services.analyses.get_run(account, first).source_id
    services.deletion.delete_run(account, first)  # already hidden, still needs its stores cleaned
    # Make room in the quota for the submissions below: deleting gave nothing back.
    run_sql(services.url, "update app.usage_events set created_at = now() - interval '25 hours'")
    second = services.analyses.submit(account, REPOSITORY).run_id
    finish_jobs(services.url, second)

    intent = services.deletion.delete_source(account, source)

    assert services.analyses.list_runs(account) == []
    steps = run_sql(services.url, STEPS, intent=intent)
    assert ("postgres", source, "pending") in steps
    assert {(store, run) for store, run, _ in steps if store == "neo4j"} == {
        ("neo4j", first),
        ("neo4j", second),
    }
    # The repository can be added again, as a new record.
    again = services.analyses.submit(account, REPOSITORY)
    assert again.outcome is SubmissionOutcome.CREATED
    assert services.analyses.get_run(account, again.run_id).source_id != source


def test_removing_an_account_row_cascades_but_keeps_the_ledger_and_cleanup_records(
    services: Services,
) -> None:
    account = create_account(services.url)
    run = _finished_run(services, account)
    deleted = _finished_run(services, account, "gadgets")
    services.deletion.delete_run(account, deleted)
    for statement in (
        "insert into app.job_attempts (job_id, attempt_number, worker_id, lease_expires_at) "
        "select id, 1, 'w', now() from app.jobs where run_id = :run",
        "insert into app.graph_projections (run_id, projection_version) values (:run, 1)",
        "insert into app.analysis_files (run_id, path) values (:run, 'a.py')",
        "insert into app.source_snippets (run_id, file_id, kind, start_line, end_line, content, "
        "content_sha256, byte_size) select run_id, id, 'file_excerpt', 1, 1, 'x', "
        "repeat('a', 64), 1 from app.analysis_files where run_id = :run",
    ):
        run_sql(services.url, statement, run=run)

    # What the Phase 5 cleanup worker will do, as a role that is allowed to.
    run_sql(services.url, "delete from app.users where id = :id", id=account.id)

    for table in (
        "repository_sources",
        "analysis_runs",
        "jobs",
        "job_attempts",
        "dispatch_outbox",
        "graph_projections",
        "analysis_files",
        "source_snippets",
    ):
        assert run_sql(services.url, f"select count(*) from app.{table}") == [(0,)], table
    assert run_sql(services.url, "select count(*) from app.usage_events") == [(2,)]
    assert run_sql(services.url, "select count(*) from app.cleanup_intents") == [(1,)]
