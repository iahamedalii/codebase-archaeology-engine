"""GitHub's REST API, for one GitHub App (ADR-0016). Standard library HTTP, fixed hosts.

Tokens are short-lived and stay in memory. Nothing from a response body or header is ever logged;
failures become a ``GitHubError`` kind.
"""

import json
import logging
import time
import urllib.error
import urllib.request
from collections.abc import Mapping, Sequence
from typing import Any, Protocol
from urllib.parse import quote, urlencode

import jwt

from app.application.github import (
    DENIED,
    INSTALLATION_GONE,
    NOT_FOUND,
    RATE_LIMITED,
    UNAVAILABLE,
    GitHubError,
    GitHubInstallation,
    GitHubRepository,
    GitHubUser,
)

logger = logging.getLogger(__name__)

API = "https://api.github.com"
WEB = "https://github.com"
_API_VERSION = "2022-11-28"
_USER_AGENT = "codeatlas-server"
_TIMEOUT_SECONDS = 10
_MAX_BYTES = 5 * 1024 * 1024
_PAGE_SIZE = 100
_MAX_PAGES = 10
_PERMISSIONS = {"contents": "read", "metadata": "read"}


class Transport(Protocol):
    def __call__(
        self, method: str, url: str, headers: Mapping[str, str], body: bytes | None
    ) -> tuple[int, Mapping[str, str], bytes]:
        """(status, headers with lower-case names, body). Raises ``OSError`` when unreachable."""
        ...


class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_args: Any, **_kwargs: Any) -> None:
        return None  # a redirect is answered as the status it is


def _send(
    method: str, url: str, headers: Mapping[str, str], body: bytes | None
) -> tuple[int, Mapping[str, str], bytes]:
    opener = urllib.request.build_opener(_NoRedirects)
    request = urllib.request.Request(  # noqa: S310 - fixed https hosts only
        url, data=body, headers=dict(headers), method=method
    )
    try:
        with opener.open(request, timeout=_TIMEOUT_SECONDS) as response:
            payload = response.read(_MAX_BYTES + 1)
            found = {name.lower(): value for name, value in response.headers.items()}
            return response.status, found, payload
    except urllib.error.HTTPError as error:
        with error:
            found = {name.lower(): value for name, value in error.headers.items()}
            return error.code, found, b""


class GitHubClient:
    def __init__(
        self,
        client_id: str,
        private_key: str,
        *,
        client_secret: str | None = None,
        slug: str | None = None,
        callback_url: str | None = None,
        transport: Transport = _send,
    ) -> None:
        self._client_id = client_id
        self._private_key = private_key
        self._client_secret = client_secret
        self._slug = slug
        self._callback_url = callback_url
        self._transport = transport

    def authorize_url(self, state: str) -> str:
        query = {"client_id": self._client_id, "state": state, "allow_signup": "false"}
        if self._callback_url is not None:
            query["redirect_uri"] = self._callback_url
        return f"{WEB}/login/oauth/authorize?{urlencode(query)}"

    def install_url(self) -> str:
        return f"{WEB}/apps/{quote(self._slug or '', safe='')}/installations/new"

    def identify(self, code: str) -> tuple[GitHubUser, Sequence[GitHubInstallation]]:
        token = self._exchange(code)
        data = self._call("GET", f"{API}/user", token=token)
        try:
            user = GitHubUser(int(data["id"]), str(data["login"]))
            installations = [
                GitHubInstallation(
                    int(item["id"]),
                    int(item["account"]["id"]),
                    str(item["account"]["login"]),
                    str(item["account"]["type"]),
                )
                for item in self._pages(f"{API}/user/installations", "installations", token)
            ]
        except (KeyError, TypeError, ValueError) as error:
            raise GitHubError(UNAVAILABLE) from error
        return user, installations

    def installation_token(self, installation_id: int, *, repository: str | None = None) -> str:
        body: dict[str, Any] = {"permissions": _PERMISSIONS}
        if repository is not None:
            body["repositories"] = [repository]
        url = f"{API}/app/installations/{int(installation_id)}/access_tokens"
        try:
            data = self._call("POST", url, token=self._app_token(), body=body)
        except GitHubError as error:
            # Without a repository, "not found" can only mean the installation itself.
            if error.kind == NOT_FOUND and repository is None:
                raise GitHubError(INSTALLATION_GONE) from error
            raise
        token = data.get("token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise GitHubError(UNAVAILABLE)
        return token

    def installation_repositories(self, token: str) -> Sequence[GitHubRepository]:
        url = f"{API}/installation/repositories"
        return [_repository(item) for item in self._pages(url, "repositories", token)]

    def repository(self, owner: str, name: str, *, token: str | None = None) -> GitHubRepository:
        url = f"{API}/repos/{quote(owner, safe='')}/{quote(name, safe='')}"
        return _repository(self._call("GET", url, token=token))

    # --- plumbing ----------------------------------------------------------------------------

    def _app_token(self) -> str:
        now = int(time.time())
        claims = {"iat": now - 60, "exp": now + 540, "iss": self._client_id}
        return jwt.encode(claims, self._private_key, algorithm="RS256")

    def _exchange(self, code: str) -> str:
        if self._client_secret is None:
            raise GitHubError(DENIED)
        body = {
            "client_id": self._client_id,
            "client_secret": self._client_secret,
            "code": code,
        }
        data = self._call("POST", f"{WEB}/login/oauth/access_token", body=body)
        token = data.get("access_token") if isinstance(data, dict) else None
        if not isinstance(token, str) or not token:
            raise GitHubError(DENIED)  # GitHub answers 200 with an error field for a bad code
        return token

    def _pages(self, url: str, field: str, token: str) -> list[Any]:
        items: list[Any] = []
        for page in range(1, _MAX_PAGES + 1):
            data = self._call("GET", f"{url}?per_page={_PAGE_SIZE}&page={page}", token=token)
            found = data.get(field) if isinstance(data, dict) else None
            if not isinstance(found, list):
                raise GitHubError(UNAVAILABLE)
            items.extend(found)
            if len(found) < _PAGE_SIZE:
                break
        return items

    def _call(
        self,
        method: str,
        url: str,
        *,
        token: str | None = None,
        body: Mapping[str, Any] | None = None,
    ) -> Any:
        headers = {
            "Accept": "application/vnd.github+json" if url.startswith(API) else "application/json",
            "User-Agent": _USER_AGENT,
            "X-GitHub-Api-Version": _API_VERSION,
        }
        if token is not None:
            headers["Authorization"] = f"Bearer {token}"
        payload = None
        if body is not None:
            headers["Content-Type"] = "application/json"
            payload = json.dumps(body).encode()
        try:
            status, found, raw = self._transport(method, url, headers, payload)
        except (OSError, ValueError) as error:
            raise GitHubError(UNAVAILABLE) from error
        if status >= 300:
            kind = _kind(status, found)
            logger.info("github call failed", extra={"status": status, "kind": kind})
            raise GitHubError(kind)
        if len(raw) > _MAX_BYTES:
            raise GitHubError(UNAVAILABLE)
        try:
            return json.loads(raw)
        except ValueError as error:
            raise GitHubError(UNAVAILABLE) from error


def _kind(status: int, headers: Mapping[str, str]) -> str:
    limited = headers.get("x-ratelimit-remaining") == "0" or "retry-after" in headers
    if status == 429 or (status == 403 and limited):
        return RATE_LIMITED
    if status in (401, 403):
        return DENIED
    # 422 is how GitHub says a repository is not part of an installation.
    if status in (404, 422, 301, 302, 307):
        return NOT_FOUND
    return UNAVAILABLE


def _repository(data: Any) -> GitHubRepository:
    try:
        return GitHubRepository(
            id=int(data["id"]),
            owner=str(data["owner"]["login"]),
            name=str(data["name"]),
            private=bool(data["private"]),
            default_branch=str(data.get("default_branch") or ""),
            size_kb=int(data.get("size") or 0),
        )
    except (KeyError, TypeError, ValueError) as error:
        raise GitHubError(UNAVAILABLE) from error
