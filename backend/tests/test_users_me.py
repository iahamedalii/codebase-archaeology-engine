"""``GET /api/v1/users/me``: the authentication boundary, then real accounts in PostgreSQL."""

import threading
import uuid
from collections.abc import Iterator
from typing import Any

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import DATABASE_KEY, create_app
from app.config import Settings
from conftest import run_sql
from identity_provider import LocalIdentityProvider

ME = "/api/v1/users/me"
# Nothing listens on port 1: a database that is configured but unreachable.
NO_DATABASE = "postgresql://cae:unused@127.0.0.1:1/cae"


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _code(response: Any) -> str:
    return str(response.get_json()["error"]["code"])


@pytest.fixture
def offline_app(idp: LocalIdentityProvider) -> Iterator[Flask]:
    app = create_app(
        Settings(_env_file=None, env="test", supabase_url=idp.url, database_url=NO_DATABASE)
    )
    yield app
    app.extensions[DATABASE_KEY].dispose()


# --- the boundary (no database needed) -----------------------------------------------------------


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Basic abc"}, {"Authorization": "Bearer "}, {"Authorization": "token"}],
)
def test_a_request_without_a_bearer_token_is_unauthenticated(
    offline_app: Flask, headers: dict[str, str]
) -> None:
    response = offline_app.test_client().get(ME, headers=headers)
    assert response.status_code == 401
    assert _code(response) == "UNAUTHENTICATED"
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_a_token_in_the_query_string_is_not_accepted(
    offline_app: Flask, idp: LocalIdentityProvider
) -> None:
    response = offline_app.test_client().get(f"{ME}?access_token={idp.token()}")
    assert response.status_code == 401


def test_an_invalid_token_is_refused_without_saying_why(
    offline_app: Flask, idp: LocalIdentityProvider
) -> None:
    response = offline_app.test_client().get(ME, headers=_bearer(idp.token(role="anon")))
    assert response.status_code == 401
    assert _code(response) == "INVALID_TOKEN"
    assert b"anon" not in response.data


def test_an_unconfigured_server_says_so(client: FlaskClient) -> None:
    response = client.get(ME, headers=_bearer("anything"))
    assert response.status_code == 503
    assert _code(response) == "AUTH_NOT_CONFIGURED"


def test_unobtainable_signing_keys_are_a_503_not_a_401(idp: LocalIdentityProvider) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            env="test",
            supabase_url="http://127.0.0.1:1",
            database_url=NO_DATABASE,
        )
    )
    response = app.test_client().get(ME, headers=_bearer(idp.token()))
    assert response.status_code == 503
    assert _code(response) == "AUTH_UNAVAILABLE"
    app.extensions[DATABASE_KEY].dispose()


def test_an_unreachable_database_is_a_safe_503(
    caplog: pytest.LogCaptureFixture, offline_app: Flask, idp: LocalIdentityProvider
) -> None:
    token = idp.token()
    response = offline_app.test_client().get(ME, headers=_bearer(token))
    assert response.status_code == 503
    assert _code(response) == "SERVICE_UNAVAILABLE"
    assert b"127.0.0.1" not in response.data
    ready = offline_app.test_client().get("/api/v1/ready")
    assert ready.get_json()["checks"] == {"auth_keys": "ok", "database": "fail"}
    assert "database unavailable" in caplog.text
    assert token not in caplog.text  # tokens never reach the logs


def test_a_browser_may_send_the_authorization_header_from_the_allowed_origin() -> None:
    app = create_app(
        Settings(_env_file=None, env="test", cors_allowed_origins="https://web.example")
    )
    response = app.test_client().options(
        ME,
        headers={
            "Origin": "https://web.example",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert response.status_code == 204
    assert "Authorization" in response.headers["Access-Control-Allow-Headers"]


# --- real accounts (PostgreSQL) ------------------------------------------------------------------


def _count(url: str) -> object:
    return run_sql(url, "select count(*) from app.users")[0][0]


def test_the_first_sign_in_creates_the_account_and_later_ones_reuse_it(
    account_app: Flask, idp: LocalIdentityProvider, migrated_database: str
) -> None:
    client = account_app.test_client()
    token = idp.token()
    first = client.get(ME, headers=_bearer(token))
    again = client.get(ME, headers=_bearer(token))
    assert first.status_code == again.status_code == 200
    assert first.headers["Cache-Control"] == "no-store"
    body = first.get_json()
    assert body == again.get_json()
    assert set(body) == {"id", "email", "display_name", "provider", "status", "created_at"}
    assert body["email"] == "person@example.test"
    assert _count(migrated_database) == 1


def test_each_user_sees_only_their_own_account(
    account_app: Flask, idp: LocalIdentityProvider
) -> None:
    client = account_app.test_client()
    alice, bob = str(uuid.uuid4()), str(uuid.uuid4())
    a = client.get(ME, headers=_bearer(idp.token(sub=alice, email="a@example.test"))).get_json()
    b = client.get(ME, headers=_bearer(idp.token(sub=bob, email="b@example.test"))).get_json()
    assert a["id"] != b["id"]
    # Nothing the caller sends besides the token can select an account.
    attempt = client.get(
        f"{ME}?id={b['id']}&sub={bob}&user_id={b['id']}",
        headers={**_bearer(idp.token(sub=alice, email="a@example.test")), "X-User-ID": b["id"]},
    ).get_json()
    assert attempt["id"] == a["id"]
    assert attempt["email"] == "a@example.test"


def test_rejected_requests_never_create_accounts(
    account_app: Flask, idp: LocalIdentityProvider, migrated_database: str
) -> None:
    client = account_app.test_client()
    client.get(ME)
    client.get(ME, headers=_bearer("garbage"))
    client.get(ME, headers=_bearer(idp.token(role="anon")))
    assert _count(migrated_database) == 0


def test_a_suspended_account_is_refused_while_its_token_is_still_valid(
    account_app: Flask, idp: LocalIdentityProvider, migrated_database: str
) -> None:
    client = account_app.test_client()
    token = idp.token()
    assert client.get(ME, headers=_bearer(token)).status_code == 200
    run_sql(migrated_database, "update app.users set status = 'suspended'")
    response = client.get(ME, headers=_bearer(token))
    assert response.status_code == 403
    assert _code(response) == "ACCOUNT_SUSPENDED"


def test_profile_changes_at_the_provider_are_picked_up(
    account_app: Flask, idp: LocalIdentityProvider
) -> None:
    client = account_app.test_client()
    subject = str(uuid.uuid4())
    before = client.get(ME, headers=_bearer(idp.token(sub=subject))).get_json()
    after = client.get(
        ME, headers=_bearer(idp.token(sub=subject, email="new@example.test"))
    ).get_json()
    assert after["id"] == before["id"]
    assert after["email"] == "new@example.test"


def test_simultaneous_first_requests_create_one_account(
    account_app: Flask, idp: LocalIdentityProvider, migrated_database: str
) -> None:
    token = idp.token()
    statuses: list[int] = []

    def call() -> None:
        response = account_app.test_client().get(ME, headers=_bearer(token))
        statuses.append(response.status_code)

    threads = [threading.Thread(target=call) for _ in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join(timeout=30)
    assert statuses == [200] * 5
    assert _count(migrated_database) == 1


def test_readiness_is_ok_with_keys_and_a_migrated_database(account_app: Flask) -> None:
    response = account_app.test_client().get("/api/v1/ready")
    assert response.get_json() == {
        "status": "ready",
        "checks": {"auth_keys": "ok", "database": "ok"},
    }
