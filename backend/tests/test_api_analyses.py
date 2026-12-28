"""The analyses, jobs and usage endpoints, through HTTP, with real tokens and a real database."""

import uuid
from collections.abc import Callable, Iterator
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import DATABASE_KEY, REDIS_KEY, create_app
from app.application.admission import RateDecision
from app.config import Settings
from app.integrations.redis_queue import RedisRateLimiter
from conftest import run_sql
from identity_provider import LocalIdentityProvider

# Nothing listens on port 1: a Redis that is configured but unreachable.
NO_REDIS = "redis://127.0.0.1:1/0"
BODY = {"repository": {"url": "https://github.com/octo/widgets"}}
Headers = Callable[..., dict[str, str]]


def _code(response: Any) -> str:
    return str(response.get_json()["error"]["code"])


MakeApp = Callable[..., Flask]


@pytest.fixture
def make_app(idp: LocalIdentityProvider, migrated_database: str) -> Iterator[MakeApp]:
    """Builds apps against the test database and closes every one of them afterwards.

    (A generator that was already exhausted would close its pool before the test used the app,
    and the pool would then reopen connections nobody closes.)
    """
    built: list[Flask] = []

    def build(**overrides: Any) -> Flask:
        app = create_app(
            Settings(
                _env_file=None,
                env="test",
                supabase_url=idp.url,
                database_url=migrated_database,
                redis_url=NO_REDIS,
                **overrides,
            )
        )
        built.append(app)
        return app

    yield build
    for app in built:
        app.extensions[DATABASE_KEY].dispose()
        app.extensions[REDIS_KEY].close()


@pytest.fixture
def app(make_app: MakeApp, monkeypatch: pytest.MonkeyPatch) -> Flask:
    # The rate limiter would talk to Redis; these tests are about the endpoints, so let it pass.
    monkeypatch.setattr(
        RedisRateLimiter, "hit", lambda self, key, *, limit, window_seconds: RateDecision(True, 0)
    )
    return make_app(analysis_submission_enabled=True)


@pytest.fixture
def client(app: Flask) -> FlaskClient:
    return app.test_client()


@pytest.fixture
def headers(idp: LocalIdentityProvider) -> Headers:
    def make(subject: str | None = None, **extra: str) -> dict[str, str]:
        token = idp.token(sub=subject) if subject else idp.token()
        return {"Authorization": f"Bearer {token}", **extra}

    return make


def _submit(client: FlaskClient, headers: dict[str, str], name: str = "widgets") -> Any:
    return client.post(
        "/api/v1/analyses",
        json={"repository": {"url": f"octo/{name}"}},
        headers=headers,
    )


# --- who may call --------------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("post", "/api/v1/analyses"),
        ("get", "/api/v1/analyses"),
        ("get", f"/api/v1/analyses/{uuid.uuid4()}"),
        ("post", f"/api/v1/analyses/{uuid.uuid4()}/retry"),
        ("delete", f"/api/v1/analyses/{uuid.uuid4()}"),
        ("get", f"/api/v1/jobs/{uuid.uuid4()}"),
        ("post", f"/api/v1/jobs/{uuid.uuid4()}/cancel"),
        ("get", "/api/v1/usage"),
    ],
)
def test_every_new_endpoint_requires_a_signed_in_caller(
    client: FlaskClient, method: str, path: str
) -> None:
    response = getattr(client, method)(path)

    assert response.status_code == 401
    assert _code(response) == "UNAUTHENTICATED"


# --- submitting ----------------------------------------------------------------------------------


def test_submission_is_refused_while_it_is_switched_off(
    make_app: MakeApp, migrated_database: str, headers: Headers
) -> None:
    client = make_app().test_client()  # analysis_submission_enabled defaults to false

    response = _submit(client, headers())

    assert response.status_code == 503
    assert _code(response) == "SUBMISSION_UNAVAILABLE"
    assert run_sql(migrated_database, "select count(*) from app.analysis_runs") == [(0,)]


def test_a_submission_is_accepted_and_its_job_can_be_followed(
    client: FlaskClient, headers: Headers
) -> None:
    caller = headers()

    accepted = _submit(client, caller)

    assert accepted.status_code == 202
    body = accepted.get_json()
    assert body["outcome"] == "created"
    assert body["status_url"] == f"/api/v1/jobs/{body['job_id']}"
    job = client.get(body["status_url"], headers=caller)
    assert job.status_code == 200
    assert job.headers["Cache-Control"] == "no-store"
    status = job.get_json()
    assert (status["state"], status["stage"], status["progress"]) == ("queued", "queued", None)
    assert status["analysis_id"] == body["analysis_id"] and status["failure"] is None
    analysis = client.get(body["analysis_url"], headers=caller).get_json()
    assert analysis["job_id"] == body["job_id"] and analysis["job_state"] == "queued"
    assert analysis["resolved_commit"] is None  # nothing has resolved a commit yet
    listed = client.get("/api/v1/analyses", headers=caller).get_json()["items"]
    assert [item["id"] for item in listed] == [body["analysis_id"]]


def test_repeating_a_submission_with_the_same_key_returns_the_first_outcome(
    client: FlaskClient, headers: Headers, migrated_database: str
) -> None:
    caller = headers(**{"Idempotency-Key": "key-0123456789"})

    first = _submit(client, caller).get_json()
    again = _submit(client, caller).get_json()

    assert again["outcome"] == "replayed"
    assert (again["analysis_id"], again["job_id"]) == (first["analysis_id"], first["job_id"])
    assert run_sql(migrated_database, "select count(*) from app.analysis_runs") == [(1,)]


def test_the_same_key_for_a_different_request_is_a_conflict(
    client: FlaskClient, headers: Headers
) -> None:
    caller = headers(**{"Idempotency-Key": "key-0123456789"})
    assert _submit(client, caller, "one").status_code == 202

    response = _submit(client, caller, "two")

    assert response.status_code == 409
    assert _code(response) == "IDEMPOTENCY_KEY_REUSED"


@pytest.mark.parametrize(
    "payload",
    [
        {},
        {"repository": {}},
        {"repository": {"url": "octo/w", "github_repository_id": 1}},
        {"repository": {"url": "octo/w"}, "unexpected": True},
        {"repository": {"url": "octo/w"}, "revision": {"type": "tag"}},
        {"repository": {"url": "https://example.com/octo/w"}},
        {"repository": {"owner": "octo", "name": "w"}},
        {"repository": {"github_repository_id": "5"}},
    ],
)
def test_an_invalid_submission_is_a_400_that_does_not_echo_the_input(
    client: FlaskClient, headers: Headers, payload: dict[str, Any]
) -> None:
    response = client.post("/api/v1/analyses", json=payload, headers=headers())

    assert response.status_code == 400
    assert _code(response) == "INVALID_REQUEST"
    assert "oct/o" not in response.get_data(as_text=True)


def test_a_body_that_is_not_json_is_a_400(client: FlaskClient, headers: Headers) -> None:
    response = client.post("/api/v1/analyses", data="not json", headers=headers())

    assert response.status_code == 400


def test_a_second_analysis_while_one_is_active_is_refused_with_the_limit(
    client: FlaskClient, headers: Headers
) -> None:
    caller = headers()
    assert _submit(client, caller, "one").status_code == 202

    response = _submit(client, caller, "two")

    assert response.status_code == 429
    assert _code(response) == "ACTIVE_RUN_LIMIT"
    assert response.get_json()["error"]["details"] == {"limit": 1}


def test_an_exhausted_allowance_is_a_429_that_says_when_to_come_back(
    make_app: MakeApp,
    migrated_database: str,
    headers: Headers,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        RedisRateLimiter, "hit", lambda self, key, *, limit, window_seconds: RateDecision(True, 0)
    )
    tiers = {"free": {"analyses": 1, "window_hours": 24, "user_refunds": 1}}
    client = make_app(analysis_submission_enabled=True, quota_tiers=tiers).test_client()
    caller = headers()
    first = _submit(client, caller, "one").get_json()
    run_sql(migrated_database, "update app.jobs set state = 'completed', finished_at = now()")
    assert first["outcome"] == "created"

    response = _submit(client, caller, "two")

    assert response.status_code == 429
    assert _code(response) == "QUOTA_EXCEEDED"
    assert response.get_json()["error"]["details"]["limit"] == 1
    assert int(response.headers["Retry-After"]) > 0


def test_when_the_rate_limiters_store_is_down_a_submission_is_refused(
    make_app: MakeApp, migrated_database: str, headers: Headers
) -> None:
    unlimited = make_app(analysis_submission_enabled=True)  # real limiter, nothing listening

    response = _submit(unlimited.test_client(), headers())

    assert response.status_code == 503
    assert _code(response) == "SERVICE_UNAVAILABLE"
    assert run_sql(migrated_database, "select count(*) from app.analysis_runs") == [(0,)]


# --- other accounts ------------------------------------------------------------------------------


def test_another_accounts_analyses_and_jobs_look_like_they_do_not_exist(
    client: FlaskClient, headers: Headers
) -> None:
    owner, stranger = headers(), headers(str(uuid.uuid4()))
    body = _submit(client, owner).get_json()

    for method, path in (
        ("get", f"/api/v1/analyses/{body['analysis_id']}"),
        ("get", f"/api/v1/jobs/{body['job_id']}"),
        ("post", f"/api/v1/jobs/{body['job_id']}/cancel"),
        ("delete", f"/api/v1/analyses/{body['analysis_id']}"),
    ):
        response = getattr(client, method)(path, headers=stranger)
        assert response.status_code == 404 and _code(response) == "NOT_FOUND"
    assert client.get("/api/v1/analyses", headers=stranger).get_json() == {
        "items": [],
        "next_cursor": None,
    }
    assert client.get("/api/v1/usage", headers=stranger).get_json()["entries"] == []


def test_an_id_that_is_not_a_uuid_is_simply_not_found(
    client: FlaskClient, headers: Headers
) -> None:
    assert client.get("/api/v1/jobs/not-a-uuid", headers=headers()).status_code == 404
    assert client.get(f"/api/v1/jobs/{uuid.uuid4()}", headers=headers()).status_code == 404


# --- cancelling ----------------------------------------------------------------------------------


def test_cancelling_asks_and_can_be_repeated(client: FlaskClient, headers: Headers) -> None:
    caller = headers()
    job_id = _submit(client, caller).get_json()["job_id"]

    first = client.post(f"/api/v1/jobs/{job_id}/cancel", headers=caller)
    second = client.post(f"/api/v1/jobs/{job_id}/cancel", headers=caller)

    assert (first.status_code, second.status_code) == (202, 200)
    for response in (first, second):
        body = response.get_json()
        assert body["state"] == "cancel_requested" and body["cancel_requested"] is True
    # Asked, not done: the worker ends a job, so the allowance is untouched until it does.
    assert client.get("/api/v1/usage", headers=caller).get_json()["analyses"]["used"] == 1


# --- deleting ------------------------------------------------------------------------------------


def test_an_analysis_that_is_still_active_cannot_be_deleted_and_a_finished_one_can(
    client: FlaskClient, headers: Headers, migrated_database: str
) -> None:
    caller = headers()
    body = _submit(client, caller).get_json()
    url = body["analysis_url"]

    busy = client.delete(url, headers=caller)
    assert (busy.status_code, _code(busy)) == (409, "RESOURCE_BUSY")

    run_sql(migrated_database, "update app.jobs set state = 'completed', finished_at = now()")
    done = client.delete(url, headers=caller)

    assert done.status_code == 202 and "cleanup_id" in done.get_json()
    assert client.get(url, headers=caller).status_code == 404  # hidden at once
    assert client.get("/api/v1/analyses", headers=caller).get_json() == {
        "items": [],
        "next_cursor": None,
    }


# --- retrying ------------------------------------------------------------------------------------


def test_retrying_an_analysis_that_is_still_active_returns_that_analysis(
    client: FlaskClient, headers: Headers
) -> None:
    caller = headers()
    body = _submit(client, caller).get_json()

    response = client.post(f"{body['analysis_url']}/retry", headers=caller)

    assert response.status_code == 202
    again = response.get_json()
    assert again["outcome"] == "already_active" and again["analysis_id"] == body["analysis_id"]


def test_only_an_analysis_that_failed_on_our_side_can_be_retried(
    client: FlaskClient, headers: Headers, migrated_database: str
) -> None:
    caller = headers()
    url = _submit(client, caller).get_json()["analysis_url"]
    # The run has finished successfully: nothing failed, so there is nothing to retry.
    run_sql(migrated_database, "update app.jobs set state = 'completed', finished_at = now()")
    run_sql(
        migrated_database,
        "update app.analysis_runs set core_status = 'core_completed', completed_at = now(), "
        "resolved_commit = repeat('a', 40)",
    )

    response = client.post(f"{url}/retry", headers=caller)

    assert response.status_code == 409
    assert _code(response) == "RETRY_NOT_ALLOWED"


# --- usage ---------------------------------------------------------------------------------------


def test_usage_shows_the_allowance_and_the_callers_own_ledger(
    client: FlaskClient, headers: Headers
) -> None:
    caller = headers()
    run_id = _submit(client, caller).get_json()["analysis_id"]

    usage = client.get("/api/v1/usage", headers=caller).get_json()

    assert usage["analyses"]["used"] == 1
    assert usage["analyses"]["remaining"] == usage["analyses"]["limit"] - 1
    assert usage["analyses"]["window_hours"] == 24
    assert [(e["kind"], e["reason"], e["analysis_id"]) for e in usage["entries"]] == [
        ("reservation", "new_analysis", run_id)
    ]


# --- readiness -----------------------------------------------------------------------------------


def test_an_unreachable_queue_degrades_readiness_but_does_not_fail_it(
    client: FlaskClient,
) -> None:
    response = client.get("/api/v1/ready")

    assert response.status_code == 200
    body = response.get_json()
    assert body["status"] == "ready"
    assert body["checks"]["queue"] == "degraded" and body["checks"]["worker"] == "degraded"
    assert body["checks"]["database"] == "ok"
