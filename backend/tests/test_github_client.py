"""The GitHub adapter against a recording stand-in for the network (Doc 08 s4.3)."""

import json
from collections.abc import Mapping
from typing import Any

import jwt
import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

from app.application.github import GitHubError
from app.integrations.github_client import GitHubClient

_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PEM = _KEY.private_bytes(
    serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.NoEncryption(),
).decode()


class Network:
    def __init__(self, *replies: tuple[int, Any] | tuple[int, Any, dict[str, str]]) -> None:
        self.replies = list(replies)
        self.sent: list[tuple[str, str, dict[str, str], Any]] = []

    def __call__(
        self, method: str, url: str, headers: Mapping[str, str], body: bytes | None
    ) -> tuple[int, Mapping[str, str], bytes]:
        self.sent.append((method, url, dict(headers), None if body is None else json.loads(body)))
        status, payload, *extra = self.replies.pop(0)
        return status, extra[0] if extra else {}, json.dumps(payload).encode()


def _client(network: Network) -> GitHubClient:
    return GitHubClient(
        "Iv1.clientid",
        PEM,
        client_secret="shh",  # noqa: S106
        slug="codeatlas",
        callback_url="https://web.example/github/callback",
        transport=network,
    )


def test_a_repository_token_is_read_only_and_limited_to_that_repository() -> None:
    network = Network((201, {"token": "ghs_x"}))

    assert _client(network).installation_token(7, repository="demo") == "ghs_x"

    method, url, headers, body = network.sent[0]
    assert (method, url) == ("POST", "https://api.github.com/app/installations/7/access_tokens")
    assert body == {
        "permissions": {"contents": "read", "metadata": "read"},
        "repositories": ["demo"],
    }
    claims = jwt.decode(
        headers["Authorization"].removeprefix("Bearer "), _KEY.public_key(), algorithms=["RS256"]
    )
    assert claims["iss"] == "Iv1.clientid"
    assert claims["exp"] - claims["iat"] <= 600


def test_identify_exchanges_the_code_and_lists_installations() -> None:
    network = Network(
        (200, {"access_token": "ghu_x"}),
        (200, {"id": 5, "login": "octo"}),
        (
            200,
            {"installations": [{"id": 7, "account": {"id": 5, "login": "octo", "type": "User"}}]},
        ),
    )

    user, installations = _client(network).identify("code")

    assert (user.id, installations[0].id, installations[0].account_type) == (5, 7, "User")
    assert network.sent[0][3]["client_secret"] == "shh"  # noqa: S105
    assert network.sent[1][2]["Authorization"] == "Bearer ghu_x"


def test_a_bad_code_is_denied_although_github_answers_200() -> None:
    with pytest.raises(GitHubError, match="denied"):
        _client(Network((200, {"error": "bad_verification_code"}))).identify("x")


@pytest.mark.parametrize(
    ("status", "headers", "kind"),
    [
        (404, {}, "not_found"),
        (422, {}, "not_found"),
        (301, {}, "not_found"),
        (401, {}, "denied"),
        (403, {"x-ratelimit-remaining": "0"}, "rate_limited"),
        (429, {}, "rate_limited"),
        (502, {}, "unavailable"),
    ],
)
def test_failures_become_kinds(status: int, headers: dict[str, str], kind: str) -> None:
    with pytest.raises(GitHubError) as failure:
        _client(Network((status, {}, headers))).repository("o", "n")
    assert failure.value.kind == kind


def test_a_missing_installation_is_reported_as_gone() -> None:
    with pytest.raises(GitHubError, match="installation_gone"):
        _client(Network((404, {}))).installation_token(7)


def test_links_carry_the_state_and_the_callback() -> None:
    client = _client(Network())

    url = client.authorize_url("st")

    assert url.startswith(
        "https://github.com/login/oauth/authorize?client_id=Iv1.clientid&state=st"
    )
    assert "redirect_uri=https%3A%2F%2Fweb.example%2Fgithub%2Fcallback" in url
    assert client.install_url() == "https://github.com/apps/codeatlas/installations/new"
