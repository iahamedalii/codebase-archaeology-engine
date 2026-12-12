import uuid
from datetime import UTC, datetime

import pytest

from app.application.accounts import Account
from app.application.errors import ResourceNotFoundError
from app.application.ownership import ensure_owner


def _account() -> Account:
    return Account(uuid.uuid4(), None, None, "google", "active", datetime.now(UTC))


def test_the_owner_passes() -> None:
    account = _account()
    ensure_owner(account, account.id)


@pytest.mark.parametrize("owner", [None, uuid.uuid4()], ids=["unowned", "someone-else"])
def test_anyone_else_gets_not_found(owner: uuid.UUID | None) -> None:
    with pytest.raises(ResourceNotFoundError):
        ensure_owner(_account(), owner)
