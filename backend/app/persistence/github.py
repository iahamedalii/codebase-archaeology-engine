"""Queries for GitHub App connections and connect states (ADR-0016). No rules live here."""

from datetime import timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.persistence.models import (
    CONNECTION_ACTIVE,
    CONNECTION_DISCONNECTED,
    GitHubConnection,
    GitHubConnectState,
)


def find_active_connection(session: Session, user_id: UUID) -> GitHubConnection | None:
    return session.scalar(
        select(GitHubConnection).where(
            GitHubConnection.user_id == user_id, GitHubConnection.status == CONNECTION_ACTIVE
        )
    )


def save_connection(
    session: Session, user_id: UUID, *, installation_id: int, account_id: int, account_login: str
) -> None:
    """Create or replace the person's one connection."""
    values = {
        "status": CONNECTION_ACTIVE,
        "installation_id": installation_id,
        "account_id": account_id,
        "account_login": account_login,
    }
    row = session.scalar(select(GitHubConnection).where(GitHubConnection.user_id == user_id))
    if row is None:
        session.add(GitHubConnection(user_id=user_id, **values))
        session.flush()
        return
    session.execute(
        update(GitHubConnection)
        .where(GitHubConnection.id == row.id)
        .values(**values, updated_at=func.now())
        .execution_options(synchronize_session=False)
    )


def disconnect(session: Session, user_id: UUID) -> None:
    session.execute(
        update(GitHubConnection)
        .where(GitHubConnection.user_id == user_id)
        .values(
            status=CONNECTION_DISCONNECTED,
            installation_id=None,
            account_id=None,
            account_login=None,
            updated_at=func.now(),
        )
        .execution_options(synchronize_session=False)
    )


def count_open_states(session: Session, user_id: UUID) -> int:
    return (
        session.scalar(
            select(func.count())
            .select_from(GitHubConnectState)
            .where(
                GitHubConnectState.user_id == user_id,
                GitHubConnectState.consumed_at.is_(None),
                GitHubConnectState.expires_at > func.now(),
            )
        )
        or 0
    )


def add_state(session: Session, user_id: UUID, digest: str, *, lifetime: timedelta) -> None:
    session.add(
        GitHubConnectState(user_id=user_id, state_sha256=digest, expires_at=func.now() + lifetime)
    )
    session.flush()


def consume_state(session: Session, user_id: UUID, digest: str) -> bool:
    """Spend a state, once. False if it is unknown, expired, used or someone else's."""
    spent = session.scalar(
        update(GitHubConnectState)
        .where(
            GitHubConnectState.user_id == user_id,
            GitHubConnectState.state_sha256 == digest,
            GitHubConnectState.consumed_at.is_(None),
            GitHubConnectState.expires_at > func.now(),
        )
        .values(consumed_at=func.now())
        .returning(GitHubConnectState.id)
        .execution_options(synchronize_session=False)
    )
    return spent is not None
