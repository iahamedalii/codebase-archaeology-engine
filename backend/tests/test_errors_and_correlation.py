import re

from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.api.errors import ApiError
from app.config import Settings


def _assert_envelope(body: dict[str, object] | None, code: str) -> dict[str, object]:
    assert body is not None
    assert set(body) == {"error"}
    error = body["error"]
    assert isinstance(error, dict)
    assert set(error) == {"code", "message", "details", "correlation_id"}
    assert error["code"] == code
    assert isinstance(error["message"], str)
    return error


def test_unknown_url_returns_the_error_envelope(client: FlaskClient) -> None:
    response = client.get("/api/v1/does-not-exist")
    assert response.status_code == 404
    error = _assert_envelope(response.get_json(), "NOT_FOUND")
    assert error["correlation_id"] == response.headers["X-Correlation-ID"]


def test_unknown_url_outside_the_api_prefix_also_uses_the_envelope(client: FlaskClient) -> None:
    response = client.get("/nothing-here")
    assert response.status_code == 404
    _assert_envelope(response.get_json(), "NOT_FOUND")


def test_wrong_method_returns_405_with_allow_header(client: FlaskClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    _assert_envelope(response.get_json(), "METHOD_NOT_ALLOWED")
    assert "GET" in response.headers["Allow"]


def test_unexpected_exception_is_sanitised(app: Flask) -> None:
    @app.get("/boom")
    def boom() -> str:
        raise RuntimeError("secret-token-abc123 at /srv/app/internal.py")

    response = app.test_client().get("/boom")
    assert response.status_code == 500
    error = _assert_envelope(response.get_json(), "INTERNAL_ERROR")
    assert error["message"] == "An unexpected error occurred."
    assert b"secret-token-abc123" not in response.data
    assert b"Traceback" not in response.data


def test_api_error_is_rendered_with_its_code_status_and_details(app: Flask) -> None:
    @app.get("/teapot")
    def teapot() -> str:
        raise ApiError("EXAMPLE_CODE", "A safe message.", 418, {"field": "x"})

    response = app.test_client().get("/teapot")
    assert response.status_code == 418
    error = _assert_envelope(response.get_json(), "EXAMPLE_CODE")
    assert error["details"] == {"field": "x"}


def test_oversized_body_is_rejected_with_413(settings: Settings) -> None:
    small = settings.model_copy(update={"max_request_bytes": 1024})
    app = create_app(small)

    @app.post("/echo")
    def echo() -> str:
        from flask import request

        return str(len(request.get_data()))

    response = app.test_client().post("/echo", data=b"x" * 4096)
    assert response.status_code == 413
    _assert_envelope(response.get_json(), "PAYLOAD_TOO_LARGE")


def test_valid_client_correlation_id_is_echoed(client: FlaskClient) -> None:
    response = client.get("/api/v1/health", headers={"X-Correlation-ID": "client-supplied-123"})
    assert response.headers["X-Correlation-ID"] == "client-supplied-123"


def test_unsafe_client_correlation_id_is_replaced(client: FlaskClient) -> None:
    for bad in ("short", "has spaces in it ok", "x" * 200, "semi;colon-injection"):
        response = client.get("/api/v1/health", headers={"X-Correlation-ID": bad})
        cid = response.headers["X-Correlation-ID"]
        assert cid != bad
        assert re.fullmatch(r"[0-9a-f]{32}", cid)


def test_each_request_without_a_header_gets_a_distinct_id(client: FlaskClient) -> None:
    first = client.get("/api/v1/health").headers["X-Correlation-ID"]
    second = client.get("/api/v1/health").headers["X-Correlation-ID"]
    assert first != second


def test_responses_carry_nosniff(client: FlaskClient) -> None:
    assert client.get("/api/v1/health").headers["X-Content-Type-Options"] == "nosniff"
