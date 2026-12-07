from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.api.context import get_readiness
from app.config import Settings
from app.version import __version__


def test_health_is_alive_and_reports_service(client: FlaskClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "service": "cae-api",
        "version": __version__,
        "commit": None,
    }


def test_health_reports_the_build_commit_when_configured() -> None:
    app = create_app(Settings(_env_file=None, env="test", build_commit="0123456789abcdef"))
    body = app.test_client().get("/api/v1/health").get_json()
    assert body["commit"] == "0123456789abcdef"


def test_health_does_not_run_readiness_checks(app: Flask, client: FlaskClient) -> None:
    calls: list[str] = []

    def probe() -> bool:
        calls.append("ran")
        return True

    with app.app_context():
        get_readiness().register("probe", probe)
    assert client.get("/api/v1/health").status_code == 200
    assert calls == []


def test_ready_is_ok_when_no_checks_are_registered(client: FlaskClient) -> None:
    response = client.get("/api/v1/ready")
    assert response.status_code == 200
    assert response.get_json() == {"status": "ready", "checks": {}}


def test_ready_returns_503_when_a_check_fails(app: Flask, client: FlaskClient) -> None:
    with app.app_context():
        registry = get_readiness()
        registry.register("good", lambda: True)
        registry.register("bad", lambda: False)
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.get_json() == {"status": "not_ready", "checks": {"good": "ok", "bad": "fail"}}


def test_ready_treats_a_raising_check_as_failed_without_leaking_the_error(
    app: Flask, client: FlaskClient
) -> None:
    def explode() -> bool:
        raise RuntimeError("password=hunter2 host=db.internal")

    with app.app_context():
        get_readiness().register("db", explode)
    response = client.get("/api/v1/ready")
    assert response.status_code == 503
    assert response.get_json() == {"status": "not_ready", "checks": {"db": "fail"}}
    assert b"hunter2" not in response.data
