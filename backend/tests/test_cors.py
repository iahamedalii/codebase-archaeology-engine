"""CORS policy (ADR-0011). CORS is browser-side visibility, not access control (last test)."""

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.config import Settings

WEB = "https://cae-web.example.workers.dev"
OTHER = "https://evil.example"


def _client(*origins: str) -> FlaskClient:
    app = create_app(Settings(_env_file=None, env="test", cors_allowed_origins=origins))
    return app.test_client()


def _preflight(client: FlaskClient, origin: str, method: str = "GET") -> object:
    return client.options(
        "/api/v1/health",
        headers={"Origin": origin, "Access-Control-Request-Method": method},
    )


def test_cors_is_off_by_default(client: FlaskClient) -> None:
    response = client.get("/api/v1/health", headers={"Origin": WEB})
    assert "Access-Control-Allow-Origin" not in response.headers
    assert "Origin" not in response.vary


def test_allowed_origin_is_echoed_exactly_and_vary_origin_is_set() -> None:
    response = _client(WEB).get("/api/v1/health", headers={"Origin": WEB})
    assert response.headers["Access-Control-Allow-Origin"] == WEB
    assert response.headers["Access-Control-Expose-Headers"] == "X-Correlation-ID"
    assert "Origin" in response.vary


def test_credentials_are_never_allowed() -> None:
    client = _client(WEB)
    get = client.get("/api/v1/health", headers={"Origin": WEB})
    pre = _preflight(client, WEB)
    assert "Access-Control-Allow-Credentials" not in get.headers
    assert "Access-Control-Allow-Credentials" not in pre.headers  # type: ignore[attr-defined]


@pytest.mark.parametrize(
    "origin",
    [
        OTHER,
        "null",
        "http://cae-web.example.workers.dev",  # same host, different scheme
        "https://cae-web.example.workers.dev:8443",  # same host, different port
        "https://sub.cae-web.example.workers.dev",  # a subdomain is not the same origin
        "https://CAE-WEB.example.workers.dev",  # browsers send lowercase; no fuzzy matching
    ],
)
def test_other_origins_get_no_cors_headers_but_a_vary_header(origin: str) -> None:
    response = _client(WEB).get("/api/v1/health", headers={"Origin": origin})
    assert "Access-Control-Allow-Origin" not in response.headers
    assert "Origin" in response.vary


def test_requests_without_an_origin_header_are_unaffected() -> None:
    response = _client(WEB).get("/api/v1/health")
    assert response.status_code == 200
    assert "Access-Control-Allow-Origin" not in response.headers


def test_preflight_from_an_allowed_origin_is_answered_without_running_the_route() -> None:
    client = _client(WEB)
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": WEB,
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert response.status_code == 204
    assert response.data == b""
    assert response.headers["Access-Control-Allow-Origin"] == WEB
    assert response.headers["Access-Control-Allow-Methods"] == "GET, HEAD, POST, DELETE, OPTIONS"
    assert "Authorization" in response.headers["Access-Control-Allow-Headers"]
    assert response.headers["Access-Control-Max-Age"] == "600"
    assert "Origin" in response.vary


def test_preflight_from_a_disallowed_origin_is_rejected_with_the_error_envelope() -> None:
    response = _preflight(_client(WEB), OTHER)
    assert response.status_code == 403  # type: ignore[attr-defined]
    body = response.get_json()  # type: ignore[attr-defined]
    assert body["error"]["code"] == "CORS_ORIGIN_NOT_ALLOWED"
    assert "Access-Control-Allow-Origin" not in response.headers  # type: ignore[attr-defined]


def test_an_options_request_that_is_not_a_preflight_is_left_to_flask() -> None:
    response = _client(WEB).options("/api/v1/health", headers={"Origin": WEB})
    assert response.status_code == 200
    assert "GET" in response.headers["Allow"]


def test_error_responses_also_carry_cors_headers_so_the_browser_can_read_them() -> None:
    response = _client(WEB).get("/api/v1/nope", headers={"Origin": WEB})
    assert response.status_code == 404
    assert response.headers["Access-Control-Allow-Origin"] == WEB
    assert response.get_json()["error"]["code"] == "NOT_FOUND"


def test_several_origins_are_each_matched_exactly() -> None:
    client = _client(WEB, "https://second.example")
    for origin in (WEB, "https://second.example"):
        response = client.get("/api/v1/health", headers={"Origin": origin})
        assert response.headers["Access-Control-Allow-Origin"] == origin


def test_cors_is_not_access_control_a_disallowed_origin_is_still_served(app: Flask) -> None:
    # The browser would hide this response from page JavaScript; the server still produced it.
    # Anything that must be protected therefore needs authentication/authorization, not CORS.
    response = _client(WEB).get("/api/v1/health", headers={"Origin": OTHER})
    assert response.status_code == 200
    assert response.get_json()["status"] == "ok"
