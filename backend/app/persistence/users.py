"""Queries for accounts. Parameterised by SQLAlchemy; no SQL is built from strings."""

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.persistence.models import User


def find_by_subject(session: Session, subject: UUID) -> User | None:
    return session.scalars(select(User).where(User.auth_subject == subject)).one_or_none()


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
