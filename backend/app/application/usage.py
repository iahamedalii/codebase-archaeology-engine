"""What an account has used: the quota status and its own ledger entries (ADR-0005 clause 9)."""

from dataclasses import dataclass
from datetime import datetime
from uuid import UUID

from app.application.accounts import Account
from app.application.errors import ResourceNotFoundError
from app.application.quota import QuotaService, QuotaStatus
from app.application.store import store_errors
from app.persistence import ledger
from app.persistence.database import Database
from app.persistence.users import find_by_id

MAX_ENTRIES = 50


@dataclass(frozen=True)
class UsageEntry:
    id: UUID
    kind: str
    reason: str
    analysis_id: UUID
    created_at: datetime


@dataclass(frozen=True)
class UsageOverview:
    quota: QuotaStatus
    window_hours: int
    entries: list[UsageEntry]


class UsageService:
    def __init__(self, database: Database, quota: QuotaService) -> None:
        self._database = database
        self._quota = quota

    def overview(self, account: Account) -> UsageOverview:
        status = self._quota.status(account)
        with store_errors(), self._database.transaction() as session:
            user = find_by_id(session, account.id)
            if user is None:
                raise ResourceNotFoundError
            rows = ledger.list_entries(session, account.id, limit=MAX_ENTRIES)
            entries = [UsageEntry(r.id, r.kind, r.reason, r.run_id, r.created_at) for r in rows]
            tier = user.tier
        window_hours = int(self._quota.policy_for(tier).window.total_seconds() // 3600)
        return UsageOverview(status, window_hours, entries)
