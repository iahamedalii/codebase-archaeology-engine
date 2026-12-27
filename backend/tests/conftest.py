import logging
import os
import random
import re
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest
from alembic import command
from alembic.config import Config
from flask import Flask
from flask.testing import FlaskClient
from redis import Redis
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app import DATABASE_KEY, build_quota_policies, create_app
from app.application.accounts import Account
from app.application.analyses import AnalysisService, RepositoryRef
from app.application.deletion import DeletionService
from app.application.job_lifecycle import JobLifecycle, JobPolicy
from app.application.quota import QuotaPolicy, QuotaService
from app.config import Settings
from app.integrations import redis_queue
from app.integrations.neo4j_graph import Neo4jGraphStore
from app.persistence import Database
from identity_provider import LocalIdentityProvider, running_identity_provider

BACKEND = Path(__file__).resolve().parent.parent
TEST_DB_VARIABLE = "CAE_TEST_DATABASE_URL"


@pytest.fixture(autouse=True)
def _isolate_from_the_shell(monkeypatch: pytest.MonkeyPatch) -> None:
    # A developer's exported CAE_DATABASE_URL (perhaps the real one) must never reach a test.
    for name in Settings.model_fields:
        monkeypatch.delenv(f"CAE_{name.upper()}", raising=False)


@pytest.fixture
def settings() -> Settings:
    # _env_file=None: tests must never read a developer's local .env.
    return Settings(_env_file=None, env="test", log_level="INFO", log_format="json")


@pytest.fixture(autouse=True)
def _remove_log_handler() -> Iterator[None]:
    yield
    root = logging.getLogger()
    for handler in list(root.handlers):
        if handler.get_name() == "cae-stream":
            root.removeHandler(handler)


@pytest.fixture
def app(settings: Settings) -> Flask:
    return create_app(settings)


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture
def idp() -> Iterator[LocalIdentityProvider]:
    with running_identity_provider() as provider:
        yield provider


@pytest.fixture(scope="session")
def test_database_url() -> str:
    raw = os.environ.get(TEST_DB_VARIABLE)
    if not raw:
        message = f"database tests need {TEST_DB_VARIABLE} (docs/setup/PHASE_3_VERIFICATION.md)"
        if os.environ.get("CAE_REQUIRE_DB_TESTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    url = make_url(raw).set(drivername="postgresql+psycopg")
    name = url.database or ""
    # These tests DROP the schema. Refuse anything that is not an obviously disposable database.
    local = url.host in ("localhost", "127.0.0.1", "::1")
    if not local or not re.fullmatch(r"[A-Za-z0-9_]+_test", name):
        pytest.fail(f"{TEST_DB_VARIABLE} must be a local database whose name ends in _test")
    admin = create_engine(url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            found = connection.scalar(
                text("select 1 from pg_database where datname = :name"), {"name": name}
            )
            if not found:
                connection.execute(text(f'create database "{name}"'))
    finally:
        admin.dispose()
    return url.render_as_string(hide_password=False)


def alembic_config() -> Config:
    return Config(str(BACKEND / "alembic.ini"))


def run_sql(url: str, statement: str, **parameters: object) -> list[tuple[object, ...]]:
    engine = create_engine(url)
    try:
        with engine.begin() as connection:
            result = connection.execute(text(statement), parameters)
            return [tuple(row) for row in result] if result.returns_rows else []
    finally:
        engine.dispose()


@pytest.fixture
def empty_database(test_database_url: str, monkeypatch: pytest.MonkeyPatch) -> str:
    monkeypatch.setenv("CAE_MIGRATION_DATABASE_URL", test_database_url)
    run_sql(test_database_url, "drop schema if exists app cascade")
    return test_database_url


@pytest.fixture
def migrated_database(empty_database: str) -> str:
    command.upgrade(alembic_config(), "head")
    return empty_database


@pytest.fixture
def account_app(idp: LocalIdentityProvider, migrated_database: str) -> Iterator[Flask]:
    app = create_app(
        Settings(_env_file=None, env="test", supabase_url=idp.url, database_url=migrated_database)
    )
    yield app
    app.extensions[DATABASE_KEY].dispose()


# --- Phase 4: accounts and use cases on a real database ------------------------------------------


@dataclass(frozen=True)
class Services:
    url: str
    database: Database
    quota: QuotaService
    analyses: AnalysisService
    deletion: DeletionService


def create_account(url: str, *, status: str = "active", tier: str = "free") -> Account:
    ((identifier, created_at),) = run_sql(
        url,
        "insert into app.users (auth_subject, provider, status, tier) "
        "values (gen_random_uuid(), 'google', :status, :tier) returning id, created_at",
        status=status,
        tier=tier,
    )
    assert isinstance(identifier, UUID)
    assert isinstance(created_at, datetime)
    return Account(identifier, None, None, "google", status, created_at)


def build_services(url: str, policies: dict[str, QuotaPolicy] | None = None) -> Services:
    database = Database(url)
    quota = QuotaService(
        database, policies or build_quota_policies(Settings(_env_file=None, env="test"))
    )
    return Services(
        url,
        database,
        quota,
        AnalysisService(database, quota, engine_version="test-1"),
        DeletionService(database),
    )


def finish_jobs(url: str, run_id: UUID, state: str = "completed") -> None:
    """Stand in for the worker that arrives in Phase 5: end a run's jobs."""
    run_sql(
        url,
        "update app.jobs set state = :state, finished_at = now() where run_id = :run",
        state=state,
        run=run_id,
    )


@pytest.fixture
def services(migrated_database: str) -> Iterator[Services]:
    built = build_services(migrated_database)
    yield built
    built.database.dispose()


# --- Phase 5: jobs, the lifecycle and Redis ------------------------------------------------------


def job_policy(**overrides: timedelta) -> JobPolicy:
    values = {
        "lease": timedelta(seconds=30),
        "heartbeat": timedelta(seconds=10),
        "max_runtime": timedelta(minutes=30),
        "retry_base": timedelta(seconds=10),
        "retry_max": timedelta(seconds=120),
        "redelivery_after": timedelta(minutes=5),
    }
    values.update(overrides)
    return JobPolicy(**values)


@pytest.fixture
def lifecycle(services: Services) -> JobLifecycle:
    # A seeded generator: the retry delays in a test are repeatable.
    return JobLifecycle(services.database, services.quota, job_policy(), rng=random.Random(7))  # noqa: S311


def queue_job(services: Services, account: Account, name: str = "widgets") -> tuple[UUID, UUID]:
    """Submit through the real use case. Returns (job id, run id)."""
    submission = services.analyses.submit(account, RepositoryRef("octo", name))
    assert submission.job_id is not None
    return submission.job_id, submission.run_id


def job_row(url: str, job_id: UUID) -> dict[str, object]:
    ((state, stage, error_code, not_before, version),) = run_sql(
        url,
        "select state, stage, error_code, not_before, state_version from app.jobs where id = :id",
        id=job_id,
    )
    return {
        "state": state,
        "stage": stage,
        "error_code": error_code,
        "not_before": not_before,
        "version": version,
    }


def run_status(url: str, run_id: UUID) -> str:
    ((status,),) = run_sql(
        url, "select core_status from app.analysis_runs where id = :id", id=run_id
    )
    return str(status)


def refunds(url: str, run_id: UUID) -> list[str]:
    rows = run_sql(
        url,
        "select reason from app.usage_events "
        "where run_id = :id and kind = 'refund' order by created_at",
        id=run_id,
    )
    return [str(reason) for (reason,) in rows]


def expire_lease(url: str, job_id: UUID) -> None:
    """Make the job's open attempt look like its worker went silent a minute ago."""
    run_sql(
        url,
        "update app.job_attempts set lease_expires_at = now() - interval '1 minute' "
        "where job_id = :id and finished_at is null",
        id=job_id,
    )


def make_due(url: str, job_id: UUID) -> None:
    run_sql(url, "update app.jobs set not_before = null where id = :id", id=job_id)


TEST_REDIS_VARIABLE = "CAE_TEST_REDIS_URL"


@pytest.fixture(scope="session")
def test_redis_url() -> str:
    raw = os.environ.get(TEST_REDIS_VARIABLE)
    if not raw:
        message = f"queue tests need {TEST_REDIS_VARIABLE} (docs/setup/PHASE_5_VERIFICATION.md)"
        if os.environ.get("CAE_REQUIRE_REDIS_TESTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    host = make_url(raw.replace("redis://", "postgresql://", 1)).host
    if host not in ("localhost", "127.0.0.1", "::1"):
        # The fixture below empties the whole Redis database it is given.
        pytest.fail(f"{TEST_REDIS_VARIABLE} must point at a local, disposable Redis")
    return raw


@pytest.fixture
def redis_connection(test_redis_url: str) -> Iterator[Redis]:
    connection = redis_queue.connect(test_redis_url)
    connection.flushdb()
    yield connection
    connection.flushdb()
    connection.close()


# --- Phase 8: the graph --------------------------------------------------------------------------

NEO4J_VARIABLE = "CAE_TEST_NEO4J_URI"


@pytest.fixture(scope="session")
def neo4j_store() -> Iterator[Neo4jGraphStore]:
    """A real Neo4j. Tests only ever touch runs with fresh random ids, and remove them."""
    uri = os.environ.get(NEO4J_VARIABLE)
    password = os.environ.get("CAE_TEST_NEO4J_PASSWORD")
    if not uri or not password:
        message = f"graph tests need {NEO4J_VARIABLE} and CAE_TEST_NEO4J_PASSWORD"
        if os.environ.get("CAE_REQUIRE_GRAPH_TESTS") == "1":
            pytest.fail(message)
        pytest.skip(message)
    if make_url(uri).host not in ("localhost", "127.0.0.1", "::1"):
        pytest.fail(f"{NEO4J_VARIABLE} must be a local database")
    store = Neo4jGraphStore(uri, "neo4j", password)
    store.ensure_schema()
    yield store
    store.close()


@pytest.fixture(params=["memory", "neo4j"])
def graph_store(request: pytest.FixtureRequest) -> Any:
    """Both implementations: the double everywhere, the real one where it is configured."""
    if request.param == "memory":
        from graph_support import MemoryGraphStore

        return MemoryGraphStore()
    return request.getfixturevalue("neo4j_store")
