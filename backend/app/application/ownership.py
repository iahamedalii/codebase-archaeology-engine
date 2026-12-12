"""The ownership rule every owned resource uses (Doc 04 s8), starting with analyses in Phase 4."""

from uuid import UUID

from app.application.accounts import Account
from app.application.errors import ResourceNotFoundError


def ensure_owner(account: Account, owner_id: UUID | None) -> None:
    """Raise "not found" unless this account owns the resource.

    "Not found" rather than "forbidden": confirming that another user's id exists is itself a leak.
    A resource without an owner is nobody's, so it is refused as well.
    """
    if owner_id is None or owner_id != account.id:
        raise ResourceNotFoundError
