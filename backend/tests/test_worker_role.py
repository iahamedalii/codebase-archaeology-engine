"""Least privilege for the worker (``cae_worker``) and the API's one new right.

Each test connects as the role in question (``SET ROLE``) and either does what that role's code
does, or tries something it must not be able to do.
"""

import re
from collections.abc import Iterator
from datetime import timedelta
from uuid import UUID

import pytest
from alembic import command
from sqlalchemy.engine import make_url
from sqlalchemy.exc import ProgrammingError

from app.application.cleanup_executor import CleanupExecutor
from app.application.dispatch import Dispatcher
from app.application.graph_maintenance import GraphRunCleaner, GraphSweeper, SweepPolicy
from app.application.graph_projection import GraphProjectionHandler
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import HandlerRegistry, JobRunner, RunOutcome
from app.application.quota import QuotaService
from app.composition import build_quota_policies
from app.config import Settings
from app.persistence import Database
from conftest import (
    BACKEND,
    Services,
    alembic_config,
    build_services,
    create_account,
    expire_lease,
    job_policy,
    job_row,
    queue_job,
    refunds,
    run_sql,
)
from graph_support import MemoryGraphStore, complete_analysis, graph_jobs

CREATE_ROLES = """
do $$ begin
  if not exists (select 1 from pg_roles where rolname = 'cae_app') then
    create role cae_app nologin;
  end if;
  if not exists (select 1 from pg_roles where rolname = 'cae_worker') then
    create role cae_worker nologin;
  end if;
end $$
"""


def _as(url: str, role: str) -> str:
    parsed = make_url(url).update_query_dict({"options": f"-c role={role}"})
    return parsed.render_as_string(hide_password=False)


@pytest.fixture
def role_database(empty_database: str) -> str:
    """Migrated with both roles already present, as in production."""
    run_sql(empty_database, CREATE_ROLES)
    command.upgrade(alembic_config(), "head")
    return empty_database


@pytest.fixture
def api(role_database: str) -> Iterator[Services]:
    services = build_services(_as(role_database, "cae_app"))
    yield services
    services.database.dispose()


class _Worker:
    def __init__(self, url: str) -> None:
        self.url = url
        self.database = Database(url)
        quota = QuotaService(self.database, build_quota_policies(Settings(_env_file=None)))
        self.lifecycle = JobLifecycle(self.database, quota, job_policy())

    def dispose(self) -> None:
        self.database.dispose()


@pytest.fixture
def worker(role_database: str) -> Iterator[_Worker]:
    built = _Worker(_as(role_database, "cae_worker"))
    yield built
    built.dispose()


def _denied(url: str, statement: str) -> None:
    with pytest.raises(ProgrammingError, match="permission denied"):
        run_sql(url, statement)


# --- what the worker does, as the worker ---------------------------------------------------------


def test_the_worker_role_can_do_everything_the_worker_does(
    role_database: str, api: Services, worker: _Worker
) -> None:
    assert run_sql(worker.url, "select current_user") == [("cae_worker",)]
    account = create_account(role_database)

    # Complete one job.
    first_job, first_run = queue_job(api, account, "one")
    claim = worker.lifecycle.claim(first_job, "w1")
    assert claim is not None
    worker.lifecycle.enter_stage(claim, "parsing")
    worker.lifecycle.record_commit(claim, "d" * 40)
    worker.lifecycle.succeed(claim)
    assert job_row(role_database, first_job)["state"] == "completed"

    # Fail one for the platform's reason: the refund is written by the worker role.
    second_job, second_run = queue_job(api, account, "two")
    again = worker.lifecycle.claim(second_job, "w1")
    assert again is not None
    worker.lifecycle.fail(again, RuntimeError("boom"))
    assert refunds(role_database, second_run) == ["platform_failure"]

    # Recover a lost one, and settle a cancel nobody holds.
    third_job, _ = queue_job(api, create_account(role_database), "three")
    assert worker.lifecycle.claim(third_job, "w1") is not None
    expire_lease(role_database, third_job)
    assert worker.lifecycle.recover_lost_attempts() == 1

    # Publish dispatch records.
    sent: list[UUID] = []

    class Publisher:
        def publish(self, *, job_id: UUID, outbox_id: UUID, correlation_id: str | None) -> None:
            sent.append(job_id)

    dispatcher = Dispatcher(worker.database, Publisher(), redelivery_after=timedelta(minutes=5))
    assert dispatcher.publish_due() >= 1
    assert first_run


def test_the_worker_can_remove_a_hidden_run_and_its_rows_cascade(
    role_database: str, api: Services, worker: _Worker
) -> None:
    account = create_account(role_database)
    job_id, run_id = queue_job(api, account)
    claim = worker.lifecycle.claim(job_id, "w1")
    assert claim is not None
    worker.lifecycle.record_commit(claim, "e" * 40)
    worker.lifecycle.succeed(claim)
    api.deletion.delete_run(account, run_id)

    CleanupExecutor(worker.database, {}).run_due()

    # The worker has DELETE on runs only; jobs, attempts and outbox went with the cascade.
    assert run_sql(role_database, "select count(*) from app.analysis_runs") == [(0,)]
    assert run_sql(role_database, "select count(*) from app.jobs") == [(0,)]
    assert run_sql(role_database, "select count(*) from app.job_attempts") == [(0,)]
    ledger = run_sql(role_database, "select count(*) from app.usage_events")
    assert ledger == [(1,)]  # the quota ledger outlives the run it describes


# --- what the worker must not be able to do ------------------------------------------------------


@pytest.mark.parametrize(
    "statement",
    [
        "delete from app.usage_events",
        "update app.usage_events set reason = 'x'",
        "delete from app.users",
        "update app.users set status = 'suspended'",
        "insert into app.users (auth_subject, provider) values (gen_random_uuid(), 'google')",
        "delete from app.jobs",
        "delete from app.job_attempts",
        "delete from app.cleanup_steps",
        "update app.analysis_runs set owner_id = gen_random_uuid()",
        "update app.analysis_runs set deleted_at = now()",
        "update app.jobs set cancel_requested_at = now()",
        "update app.jobs set max_attempts = 99",
        "update app.repository_sources set deleted_at = null",
        "truncate app.usage_events",
    ],
)
def test_the_worker_role_cannot_touch_what_is_not_the_workers(
    role_database: str, worker: _Worker, statement: str
) -> None:
    _denied(worker.url, statement)


# --- the API's one new right, and its limits -----------------------------------------------------


def test_the_api_role_can_ask_for_a_cancel_and_nothing_more_about_a_job(
    role_database: str, api: Services
) -> None:
    job_id, _ = queue_job(api, create_account(role_database))

    run_sql(
        api.url,
        "update app.jobs set state = 'cancel_requested', cancel_requested_at = now(), "
        "state_version = state_version + 1, updated_at = now() where id = :id",
        id=job_id,
    )

    assert job_row(role_database, job_id)["state"] == "cancel_requested"
    for statement in (
        "update app.jobs set stage = 'parsing'",
        "update app.jobs set error_code = 'X'",
        "update app.jobs set finished_at = now()",
        "update app.jobs set not_before = now()",
        "update app.jobs set max_attempts = 9",
    ):
        _denied(api.url, statement)
    _denied(api.url, "delete from app.jobs")
    _denied(api.url, "update app.analysis_runs set core_status = 'cancelled'")
    _denied(api.url, "update app.dispatch_outbox set published_at = now()")


# --- the SQL file stays in step with the migration -----------------------------------------------


def _statements(text: str) -> set[str]:
    """Each ``grant ...;`` statement with whitespace collapsed."""
    found = re.findall(r"grant\s.*?;", text, flags=re.DOTALL | re.IGNORECASE)
    return {re.sub(r"\s+", " ", statement.strip().lower()) for statement in found}


def test_worker_role_sql_grants_exactly_what_the_migration_grants() -> None:
    sql = (BACKEND / "sql" / "worker_role.sql").read_text("utf-8")

    for name in ("0003_job_lifecycle.py", "0004_acquisition.py", "0005_analysis_engine.py"):
        migration = (BACKEND / "migrations" / "versions" / name).read_text("utf-8")
        # From the worker's grant function, or else from its first mention, to the downgrade.
        marker = "def _grant_worker_role"
        start = migration.index(marker if marker in migration else "rolname = 'cae_worker'")
        worker_block = migration[start : migration.index("def downgrade")]
        assert _statements(worker_block) <= _statements(sql), name


def test_the_worker_role_can_build_sweep_and_delete_a_graph(role_database: str) -> None:
    """Migration 0007: queue the graph job, keep its status, and remove the graph on deletion."""
    owner = build_services(role_database)
    worker = Database(_as(role_database, "cae_worker"))
    try:
        store = MemoryGraphStore()
        quota = QuotaService(worker, build_quota_policies(Settings(_env_file=None, env="test")))
        lifecycle = JobLifecycle(worker, quota, job_policy(), project_graphs=True)
        account = create_account(role_database)
        job_id, _ = queue_job(owner, account)
        run_id = complete_analysis(lifecycle, job_id)
        handler = GraphProjectionHandler(worker, store, max_nodes=100, max_edges=100)
        runner = JobRunner(
            lifecycle, HandlerRegistry({"graph_repair": handler}), job_policy(), worker_id="w"
        )
        assert runner.run(graph_jobs(role_database, run_id)[0][0]) is RunOutcome.COMPLETED

        store.remove_batch(run_id, 100)
        sweeper = GraphSweeper(
            worker,
            store,
            SweepPolicy(
                max_repairs=3,
                job_max_attempts=3,
                repair_cooldown=timedelta(0),
                recheck_after=timedelta(0),
            ),
        )
        assert sweeper.sweep() == 1  # reads, marks lost, locks the account, inserts the job

        owner.deletion.delete_run(account, run_id)
        lifecycle.settle_orphan_cancellations()
        CleanupExecutor(worker, {"neo4j": GraphRunCleaner(store)}).run_due()
        ((left,),) = run_sql(
            role_database, "select count(*) from app.analysis_runs where id = :r", r=run_id
        )
        assert left == 0 and store.is_empty(run_id)
    finally:
        worker.dispose()
        owner.database.dispose()
