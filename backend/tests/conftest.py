import logging
import os
import re
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from app import DATABASE_KEY, create_app
from app.config import Settings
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
