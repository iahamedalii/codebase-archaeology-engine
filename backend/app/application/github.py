"""What the application needs from GitHub. ``integrations.github_client`` implements it."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class GitHubRepository:
    id: int
    owner: str
    name: str
    private: bool
    default_branch: str
    size_kb: int


@dataclass(frozen=True)
class GitHubUser:
    id: int
    login: str


@dataclass(frozen=True)
class GitHubInstallation:
    id: int
    account_id: int
    account_login: str
    account_type: str  # "User" or "Organization"


# Why a call failed. Callers decide what each one means to a person.
NOT_FOUND = "not_found"
INSTALLATION_GONE = "installation_gone"
DENIED = "denied"
RATE_LIMITED = "rate_limited"
UNAVAILABLE = "unavailable"


class GitHubError(Exception):
    """Never carries a response body, header or token."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


class GitHubGateway(Protocol):
    def authorize_url(self, state: str) -> str: ...

    def install_url(self) -> str: ...

    def identify(self, code: str) -> tuple[GitHubUser, Sequence[GitHubInstallation]]:
        """Who authorised, and this App's installations GitHub says they can reach.

        The person's token is used here and dropped; it is never returned or stored.
        """
        ...

    def installation_token(self, installation_id: int, *, repository: str | None = None) -> str:
        """A short-lived, read-only token; for one repository when ``repository`` is given."""
        ...

    def installation_repositories(self, token: str) -> Sequence[GitHubRepository]: ...

    def repository(
        self, owner: str, name: str, *, token: str | None = None
    ) -> GitHubRepository: ...
