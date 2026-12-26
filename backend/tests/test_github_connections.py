"""Connecting GitHub over HTTP: who can link what, and the ways it must refuse (ADR-0016)."""

import base64
from collections.abc import Iterator, Sequence
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from flask import Flask
from pydantic import ValidationError

from app import DATABASE_KEY, REDIS_KEY, create_app
from app.application.admission import RateDecision
from app.application.github import (
    GitHubError,
    GitHubInstallation,
    GitHubRepository,
    GitHubUser,
)
from app.config import Settings
from app.integrations.redis_queue import RedisRateLimiter
from conftest import run_sql
from identity_provider import LocalIdentityProvider

USER = GitHubUser(5, "octo")
OWN = GitHubInstallation(7, 5, "octo", "User")
ORG = GitHubInstallation(8, 900, "big-org", "Organization")
SOMEONE_ELSE = GitHubInstallation(9, 6, "friend", "User")  # reachable as a collaborator
REPOSITORY = GitHubRepository(42, "octo", "secret", True, "main", 10)


class FakeGitHub:
    """Stands in for GitHub. ``reachable`` is what GitHub would list for the authorising person."""

    def __init__(self) -> None:
        self.reachable: list[GitHubInstallation] = [ORG, SOMEONE_ELSE, OWN]
        self.uninstalled = False

    def authorize_url(self, state: str) -> str:
        return f"https://github.com/login/oauth/authorize?state={state}"

    def install_url(self) -> str:
        return "https://github.com/apps/codeatlas/installations/new"

    def identify(self, code: str) -> tuple[GitHubUser, Sequence[GitHubInstallation]]:
        if code != "good":
            raise GitHubError("denied")
        return USER, self.reachable

    def installation_token(self, installation_id: int, *, repository: str | None = None) -> str:
        assert installation_id == OWN.id
        if self.uninstalled:
            raise GitHubError("installation_gone")
        return "token"

    def installation_repositories(self, token: str) -> Sequence[GitHubRepository]:
        return [REPOSITORY]

    def repository(self, owner: str, name: str, *, token: str | None = None) -> GitHubRepository:
        if token is None:
            raise GitHubError("not_found")
        return REPOSITORY


@pytest.fixture
def github(monkeypatch: pytest.MonkeyPatch) -> FakeGitHub:
    fake = FakeGitHub()
    monkeypatch.setattr("app.composition.build_github", lambda _settings: fake)
    return fake


def _key() -> str:
    # Shaped like a PEM key and nothing more; split so that no secret scan mistakes it for one.
    label = "PRIVATE " + "KEY"
    return base64.b64encode(
        f"-----BEGIN {label}-----\nx\n-----END {label}-----\n".encode()
    ).decode()


APP: dict[str, Any] = {
    "github_app_client_id": "Iv1.clientid",
    "github_app_client_secret": "secret",
    "github_app_private_key_base64": _key(),
    "github_app_slug": "codeatlas",
    "github_app_callback_url": "http://127.0.0.1:5173/github/callback",
}


@pytest.fixture
def web(
    idp: LocalIdentityProvider,
    migrated_database: str,
    github: FakeGitHub,
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Flask]:
    # Submission needs a Redis address; nothing listens there, so let the rate limiter pass.
    monkeypatch.setattr(
        RedisRateLimiter, "hit", lambda self, key, *, limit, window_seconds: RateDecision(True, 0)
    )
    settings: dict[str, Any] = {
        **APP,
        "env": "test",
        "supabase_url": idp.url,
        "database_url": migrated_database,
        "redis_url": "redis://127.0.0.1:1/0",
        "analysis_submission_enabled": True,
    }
    app = create_app(Settings(_env_file=None, **settings))
    yield app
    app.extensions[DATABASE_KEY].dispose()
    app.extensions[REDIS_KEY].close()


class Person:
    def __init__(self, app: Flask, idp: LocalIdentityProvider, subject: str | None = None) -> None:
        self.client = app.test_client()
        token = idp.token(sub=subject) if subject else idp.token()
        self.headers = {"Authorization": f"Bearer {token}"}

    def get(self, path: str) -> Any:
        return self.client.get(f"/api/v1{path}", headers=self.headers)

    def post(self, path: str, body: object | None = None) -> Any:
        return self.client.post(f"/api/v1{path}", json=body, headers=self.headers)

    def state(self) -> str:
        url = self.post("/github/connect").get_json()["authorize_url"]
        return str(parse_qs(urlsplit(url).query)["state"][0])

    def finish(self, state: str, code: str = "good") -> Any:
        return self.post("/github/connect/complete", {"code": code, "state": state})


def _error(response: Any) -> str:
    return str(response.get_json()["error"]["code"])


def test_only_the_persons_own_installation_is_linked(
    web: Flask, idp: LocalIdentityProvider, migrated_database: str
) -> None:
    person = Person(web, idp)

    body = person.finish(person.state()).get_json()

    assert (body["connected"], body["account_login"]) == (True, "octo")
    assert run_sql(migrated_database, "select installation_id from app.github_connections") == [
        (OWN.id,)
    ]
    assert person.get("/github/repositories").get_json()["items"][0]["full_name"] == "octo/secret"


def test_an_organisation_or_a_friends_installation_is_never_linked(
    web: Flask, idp: LocalIdentityProvider, github: FakeGitHub
) -> None:
    github.reachable = [ORG, SOMEONE_ELSE]
    person = Person(web, idp)

    body = person.finish(person.state()).get_json()

    assert body["connected"] is False
    assert body["install_url"].endswith("/installations/new")
    assert _error(person.get("/github/repositories")) == "GITHUB_NOT_CONNECTED"


def test_a_state_works_once_and_only_for_the_person_who_asked(
    web: Flask, idp: LocalIdentityProvider
) -> None:
    owner, other = Person(web, idp), Person(web, idp, "11111111-1111-1111-1111-111111111111")
    state = owner.state()

    assert _error(other.finish(state)) == "GITHUB_CONNECT_FAILED"
    assert owner.finish(state).status_code == 200
    assert _error(owner.finish(state)) == "GITHUB_CONNECT_FAILED"
    assert _error(owner.finish("x" * 43)) == "GITHUB_CONNECT_FAILED"
    assert _error(owner.finish(owner.state(), code="bad")) == "GITHUB_CONNECT_FAILED"


def test_the_picker_reaches_only_the_callers_own_repositories(
    web: Flask, idp: LocalIdentityProvider, migrated_database: str
) -> None:
    person = Person(web, idp)
    person.finish(person.state())

    wrong = person.post("/analyses", {"repository": {"github_repository_id": 43}})
    accepted = person.post("/analyses", {"repository": {"github_repository_id": 42}})
    missing = Person(web, idp, "22222222-2222-2222-2222-222222222222").post(
        "/analyses", {"repository": {"url": "octo/secret"}}
    )

    assert _error(wrong) == "REPOSITORY_NOT_FOUND"
    assert accepted.status_code == 202
    assert _error(missing) == "REPOSITORY_NOT_FOUND"  # someone without the connection
    assert run_sql(migrated_database, "select visibility from app.repository_sources") == [
        ("private",)
    ]


def test_disconnecting_and_uninstalling_end_access(
    web: Flask, idp: LocalIdentityProvider, github: FakeGitHub, migrated_database: str
) -> None:
    person = Person(web, idp)
    person.finish(person.state())

    person.client.delete("/api/v1/github/connection", headers=person.headers)

    assert run_sql(
        migrated_database,
        "select status, installation_id, account_login from app.github_connections",
    ) == [("disconnected", None, None)]
    person.finish(person.state())
    github.uninstalled = True
    assert _error(person.get("/github/repositories")) == "GITHUB_NOT_CONNECTED"
    assert person.get("/github/connection").get_json()["connected"] is False


def test_without_an_app_nothing_can_be_connected(
    idp: LocalIdentityProvider, migrated_database: str
) -> None:
    app = create_app(
        Settings(_env_file=None, env="test", supabase_url=idp.url, database_url=migrated_database)
    )
    person = Person(app, idp)

    assert person.get("/github/connection").get_json()["configured"] is False
    assert _error(person.post("/github/connect")) == "GITHUB_NOT_CONFIGURED"
    app.extensions[DATABASE_KEY].dispose()


@pytest.mark.parametrize(
    "overrides",
    [
        {"github_app_client_id": "Iv1.clientid"},
        {**APP, "github_app_private_key_base64": "not base64"},
        {**APP, "github_app_slug": None},
        {**APP, "github_app_callback_url": "https://web.example/elsewhere"},
    ],
)
def test_a_half_configured_app_is_refused_at_start(overrides: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, env="test", **overrides)


def test_production_refuses_to_open_submission_until_a_worker_is_hosted() -> None:
    with pytest.raises(ValidationError, match="until a worker is hosted"):
        Settings(
            _env_file=None, env="production", supabase_url="https://p.supabase.co",
            database_url="postgresql://u:p@db.example.test:5432/app",
            redis_url="rediss://:p@cache.example.test:6379/0", analysis_submission_enabled=True,
        )  # fmt: skip
