"""Queries for accounts. Parameterised by SQLAlchemy; no SQL is built from strings."""

from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.persistence.models import User


def find_by_subject(session: Session, subject: UUID) -> User | None:
    return session.scalars(select(User).where(User.auth_subject == subject)).one_or_none()


def find_by_id(session: Session, user_id: UUID) -> User | None:
    return session.get(User, user_id)


def create_if_absent(
    session: Session,
    *,
    subject: UUID,
    provider: str,
    email: str | None,
    display_name: str | None,
) -> User:
    """Insert unless another request already did (two tabs signing in at once), then read."""
    session.execute(
        insert(User)
        .values(auth_subject=subject, provider=provider, email=email, display_name=display_name)
        .on_conflict_do_nothing(index_elements=[User.auth_subject])
    )
    return session.scalars(select(User).where(User.auth_subject == subject)).one()


# How long a transaction that changes an account's work may wait or run before giving up.
LOCK_TIMEOUT = "3s"
STATEMENT_TIMEOUT = "10s"


def lock_by_id(session: Session, user_id: UUID) -> User | None:
    """Lock one account row until the transaction ends.

    Everything that spends or returns quota, creates a run or deletes one takes this lock first, so
    those operations happen one at a time per account. ``FOR NO KEY UPDATE`` still allows other
    transactions to insert rows that reference the account. The timeouts are transaction-local, so
    they also work through a connection pooler.
    """
    session.execute(
        select(
            func.set_config("lock_timeout", LOCK_TIMEOUT, True),
            func.set_config("statement_timeout", STATEMENT_TIMEOUT, True),
        )
    )
    return session.scalars(
        select(User).where(User.id == user_id).with_for_update(key_share=True)
    ).one_or_none()
