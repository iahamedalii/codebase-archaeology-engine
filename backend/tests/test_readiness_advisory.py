"""An advisory dependency (the queue, a worker) degrades readiness without failing it."""

from flask import Flask
from flask.testing import FlaskClient

from app.api.context import get_readiness


def test_a_failing_advisory_check_is_reported_as_degraded_and_the_api_stays_ready(
    app: Flask, client: FlaskClient
) -> None:
    with app.app_context():
        registry = get_readiness()
        registry.register("database", lambda: True)
        registry.register("queue", lambda: False, critical=False)

    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ready",
        "checks": {"database": "ok", "queue": "degraded"},
    }


def test_a_failing_critical_check_still_fails_readiness_beside_an_advisory_one(
    app: Flask, client: FlaskClient
) -> None:
    with app.app_context():
        registry = get_readiness()
        registry.register("database", lambda: False)
        registry.register("queue", lambda: True, critical=False)

    response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.get_json()["checks"] == {"database": "fail", "queue": "ok"}
