"""Connecting a GitHub account, and what that connection may reach (ADR-0016).

The rule that keeps one person out of another's repositories: a connection is only ever an
installation **on the person's own GitHub account**, and both facts come from GitHub in answer to
that person's own authorisation. No identifier sent by a browser is believed.

Organisation installations are refused on purpose: GitHub lists an installation for anyone who can
reach *any* repository in it, which would expose the others.
"""

import hashlib
import logging
import secrets
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from app.application.accounts import Account
from app.application.errors import (
    GitHubConnectError,
    GitHubNotConfiguredError,
    GitHubNotConnectedError,
    GitHubUnavailableError,
    RateLimitedError,
    RepositoryRejectedError,
)
from app.application.github import (
    INSTALLATION_GONE,
    NOT_FOUND,
    RATE_LIMITED,
    UNAVAILABLE,
    GitHubError,
    GitHubGateway,
    GitHubRepository,
)
from app.application.store import store_errors
from app.persistence import github as rows
from app.persistence.database import Database

logger = logging.getLogger(__name__)

STATE_LIFETIME = timedelta(minutes=10)
MAX_OPEN_STATES = 10
_TEMPORARY = (UNAVAILABLE, RATE_LIMITED)


@dataclass(frozen=True)
class ConnectionStatus:
    configured: bool
    connected: bool
    account_login: str | None = None
    install_url: str | None = None


@dataclass(frozen=True)
class _Connection:
    installation_id: int
    account_login: str


class ConnectionService:
    def __init__(
        self,
        database: Database,
        gateway: GitHubGateway | None,
        *,
        max_repository_bytes: int,
        can_connect: bool = True,
    ) -> None:
        self._database = database
        self._gateway = gateway
        self._max_repository_bytes = max_repository_bytes
        # A worker has the key but not the client secret: it can read, not start connections.
        self._can_connect = can_connect and gateway is not None

    # --- the connection itself ---------------------------------------------------------------

    def status(self, account: Account) -> ConnectionStatus:
        connection = self._find(account.id)
        return ConnectionStatus(
            configured=self._can_connect,
            connected=connection is not None,
            account_login=None if connection is None else connection.account_login,
            install_url=self._connector().install_url() if self._can_connect else None,
        )

    def begin(self, account: Account) -> str:
        """The GitHub page that asks the person to authorise, carrying a single-use state."""
        gateway = self._connector()
        state = secrets.token_urlsafe(32)
        with store_errors(), self._database.transaction() as session:
            if rows.count_open_states(session, account.id) >= MAX_OPEN_STATES:
                raise RateLimitedError(retry_after=int(STATE_LIFETIME.total_seconds()))
            rows.add_state(session, account.id, _digest(state), lifetime=STATE_LIFETIME)
        return gateway.authorize_url(state)

    def complete(self, account: Account, *, code: str, state: str) -> ConnectionStatus:
        gateway = self._connector()
        with store_errors(), self._database.transaction() as session:
            if not rows.consume_state(session, account.id, _digest(state)):
                raise GitHubConnectError
        try:
            user, installations = gateway.identify(code)
        except GitHubError as error:
            if error.kind in _TEMPORARY:
                raise GitHubUnavailableError from error
            raise GitHubConnectError from error
        own = next(
            (
                item
                for item in installations
                if item.account_type == "User" and item.account_id == user.id
            ),
            None,
        )
        if own is None:
            # Authorised, but the App is not installed on this account yet.
            return ConnectionStatus(True, False, user.login, gateway.install_url())
        with store_errors(), self._database.transaction() as session:
            rows.save_connection(
                session,
                account.id,
                installation_id=own.id,
                account_id=own.account_id,
                account_login=own.account_login,
            )
        logger.info("github connected", extra={"account_id": str(account.id)})
        return ConnectionStatus(True, True, own.account_login, gateway.install_url())

    def disconnect(self, account: Account) -> None:
        """Stops future access. Saved results stay (ADR-0006)."""
        with store_errors(), self._database.transaction() as session:
            rows.disconnect(session, account.id)

    # --- what it reaches ---------------------------------------------------------------------

    def repositories(self, account: Account) -> Sequence[GitHubRepository]:
        gateway = self._connector()
        connection = self._find(account.id)
        if connection is None:
            raise GitHubNotConnectedError
        try:
            token = gateway.installation_token(connection.installation_id)
            found = gateway.installation_repositories(token)
        except GitHubError as error:
            if error.kind in (INSTALLATION_GONE, NOT_FOUND):
                self.disconnect(account)  # uninstalled on GitHub's side
                raise GitHubNotConnectedError from error
            raise GitHubUnavailableError from error
        own = connection.account_login.lower()
        return [item for item in found if item.owner.lower() == own]

    def repository(self, account: Account, repository_id: int) -> GitHubRepository:
        """One repository from the person's own installation, by GitHub's id."""
        for item in self.repositories(account):
            if item.id == repository_id:
                self._check_size(item)
                return item
        raise RepositoryRejectedError(
            "REPOSITORY_NOT_FOUND", "That repository is not part of your GitHub connection."
        )

    def preflight(self, account: Account, owner: str, name: str) -> GitHubRepository | None:
        """Refuse early what GitHub already says cannot work. None when it cannot say.

        The worker checks again: this only saves a queued run and some waiting.
        """
        if self._gateway is None:
            return None
        try:
            token = self._token(account.id, owner, name)
            found = self._gateway.repository(owner, name, token=token)
        except GitHubError as error:
            if error.kind == NOT_FOUND:
                raise RepositoryRejectedError(
                    "REPOSITORY_NOT_FOUND",
                    "GitHub has no repository there that we can read. If it is private, connect "
                    "your GitHub account and choose it from the list.",
                ) from error
            return None
        self._check_size(found)
        return found

    def access(
        self, user_id: UUID, owner: str, name: str
    ) -> tuple[str | None, GitHubRepository | None]:
        """For the worker: a token if the owner's connection covers the repository, and its facts.

        Without a token the repository is copied as anyone could copy it. Raises ``GitHubError``
        only when GitHub cannot be asked about a repository the connection covers.
        """
        if self._gateway is None:
            return None, None
        token = self._token(user_id, owner, name)
        try:
            return token, self._gateway.repository(owner, name, token=token)
        except GitHubError:
            if token is not None:
                raise
            return None, None  # git itself will say whether it can be read

    def _token(self, user_id: UUID, owner: str, name: str) -> str | None:
        connection = self._find(user_id)
        if self._gateway is None or connection is None:
            return None
        if connection.account_login.lower() != owner.lower():
            return None
        try:
            return self._gateway.installation_token(connection.installation_id, repository=name)
        except GitHubError as error:
            if error.kind in _TEMPORARY:
                raise
            return None  # not one of the installed repositories, or uninstalled

    def _find(self, user_id: UUID) -> _Connection | None:
        with store_errors(), self._database.transaction() as session:
            row = rows.find_active_connection(session, user_id)
            if row is None or row.installation_id is None or row.account_login is None:
                return None
            return _Connection(row.installation_id, row.account_login)

    def _check_size(self, repository: GitHubRepository) -> None:
        if repository.size_kb * 1024 > self._max_repository_bytes:
            limit = self._max_repository_bytes // (1024 * 1024)
            raise RepositoryRejectedError(
                "REPOSITORY_TOO_LARGE", f"The repository is larger than the {limit} MB limit."
            )

    def _connector(self) -> GitHubGateway:
        if not self._can_connect or self._gateway is None:
            raise GitHubNotConfiguredError
        return self._gateway


def _digest(state: str) -> str:
    return hashlib.sha256(state.encode()).hexdigest()
