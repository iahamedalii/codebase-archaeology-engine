import logging
from collections.abc import Iterator

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.config import Settings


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
