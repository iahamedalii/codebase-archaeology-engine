"""The account boundary: a verified identity becomes a local account.

Accounts are created on first use. The account is looked up by the identity provider's subject only;
nothing in a request body, query string or user-editable claim can choose whose account is used.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from app.application.errors import AccountSuspendedError, StoreUnavailableError
from app.auth.identity import Identity
from app.persistence.database import Database
from app.persistence.models import STATUS_ACTIVE, User
from app.persistence.users import create_if_absent, find_by_subject

# Writing "last seen" on every request would turn each read into a write.
LAST_SEEN_RESOLUTION = timedelta(minutes=15)


@dataclass(frozen=True)
class Account:
    id: UUID
    email: str | None
    display_name: str | None
    provider: str
    status: str
    created_at: datetime


class AccountService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def resolve(self, identity: Identity) -> Account:
        try:
            with self._database.transaction() as session:
                user = find_by_subject(session, identity.subject)
                if user is None:
                    user = create_if_absent(
                        session,
                        subject=identity.subject,
                        provider=identity.provider,
                        email=identity.email,
                        display_name=identity.display_name,
                    )
                if user.status != STATUS_ACTIVE:
                    raise AccountSuspendedError
                _refresh(user, identity)
                return _to_account(user)
        except (OperationalError, InterfaceError, PoolTimeoutError) as error:
            raise StoreUnavailableError from error


def _refresh(user: User, identity: Identity) -> None:
    """Keep the profile current with the provider, writing only when something changed."""
    now = datetime.now(UTC)
    changed = False
    for attribute in ("email", "display_name", "provider"):
        value = getattr(identity, attribute)
        if getattr(user, attribute) != value:
            setattr(user, attribute, value)
            changed = True
    if changed:
        user.updated_at = now
    if now - user.last_seen_at >= LAST_SEEN_RESOLUTION:
        user.last_seen_at = now


def _to_account(user: User) -> Account:
    return Account(
        id=user.id,
        email=user.email,
        display_name=user.display_name,
        provider=user.provider,
        status=user.status,
        created_at=user.created_at,
    )
