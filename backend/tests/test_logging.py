import json
import logging

import pytest

from app import create_app
from app.config import Settings


def _json_lines(text: str) -> list[dict[str, object]]:
    return [json.loads(line) for line in text.splitlines() if line.startswith("{")]


def test_access_log_is_one_json_object_with_the_correlation_id(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    app = create_app(settings)
    response = app.test_client().get(
        "/api/v1/health?token=should-not-be-logged",
        headers={
            "Authorization": "Bearer should-not-be-logged",
            "X-Correlation-ID": "trace-abcdef12",
        },
    )
    out = capsys.readouterr().out
    records = [r for r in _json_lines(out) if r.get("logger") == "app.access"]
    assert len(records) == 1
    record = records[0]
    assert record["correlation_id"] == "trace-abcdef12"
    assert record["http_method"] == "GET"
    assert record["http_path"] == "/api/v1/health"
    assert record["http_status"] == 200
    assert record["service"] == "cae-api"
    assert "should-not-be-logged" not in out
    assert response.status_code == 200


def test_unhandled_exception_traceback_goes_to_the_log_not_the_response(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    app = create_app(settings)

    @app.get("/boom")
    def boom() -> str:
        raise RuntimeError("kaboom")

    response = app.test_client().get("/boom")
    out = capsys.readouterr().out
    error_records = [r for r in _json_lines(out) if r.get("level") == "ERROR"]
    assert len(error_records) == 1
    assert "RuntimeError: kaboom" in str(error_records[0]["exception"])
    assert error_records[0]["correlation_id"] == response.headers["X-Correlation-ID"]
    assert b"kaboom" not in response.data


def test_console_format_is_human_readable(
    settings: Settings, capsys: pytest.CaptureFixture[str]
) -> None:
    console = settings.model_copy(update={"log_format": "console"})
    app = create_app(console)
    app.test_client().get("/api/v1/health")
    out = capsys.readouterr().out
    assert "request completed" in out
    assert not out.lstrip().startswith("{")


def test_configure_logging_is_idempotent(settings: Settings) -> None:
    create_app(settings)
    create_app(settings)
    ours = [h for h in logging.getLogger().handlers if h.get_name() == "cae-stream"]
    assert len(ours) == 1
