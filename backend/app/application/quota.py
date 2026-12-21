"""The analysis quota (ADR-0005): an append-only ledger, spent under a per-account lock.

Spending is ``reserve`` inside the transaction that creates the run; returning a unit is a second
ledger entry. Nothing here updates or deletes a ledger row.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from enum import StrEnum
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.accounts import Account
from app.application.errors import InvalidRequestError, QuotaExceededError, ResourceNotFoundError
from app.application.store import store_errors
from app.persistence import ledger
from app.persistence.analyses import insert
from app.persistence.database import Database
from app.persistence.models import (
    DEFAULT_TIER,
    KIND_REFUND,
    KIND_RESERVATION,
    REFUND_REASONS,
    USER_CAUSED_REFUND_REASONS,
    UsageEvent,
    User,
)
from app.persistence.users import find_by_id, lock_by_id

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class QuotaPolicy:
    analyses: int
    window: timedelta
    user_refunds: int


@dataclass(frozen=True)
class QuotaStatus:
    limit: int
    used: int
    # When the next unit frees up, if none is free now.
    next_available_at: datetime | None

    @property
    def remaining(self) -> int:
        return max(self.limit - self.used, 0)


class RefundOutcome(StrEnum):
    REFUNDED = "refunded"
    ALREADY_REFUNDED = "already_refunded"
    CAP_REACHED = "cap_reached"  # the failure stays charged


class QuotaService:
    def __init__(self, database: Database, policies: Mapping[str, QuotaPolicy]) -> None:
        if DEFAULT_TIER not in policies:
            raise ValueError(f"a {DEFAULT_TIER!r} quota policy is required")
        self._database = database
        self._policies = dict(policies)

    def policy_for(self, tier: str) -> QuotaPolicy:
        policy = self._policies.get(tier)
        if policy is None:
            logger.warning("unknown quota tier, using the default", extra={"tier": tier})
            return self._policies[DEFAULT_TIER]
        return policy

    def status(self, account: Account) -> QuotaStatus:
        with store_errors(), self._database.transaction() as session:
            user = find_by_id(session, account.id)  # a read: nothing to serialise
            if user is None:
                raise ResourceNotFoundError
            return self._status(session, user, ledger.database_now(session))

    def _status(self, session: Session, user: User, now: datetime) -> QuotaStatus:
        policy = self.policy_for(user.tier)
        after = now - policy.window
        used = ledger.count_reservations(session, user.id, after=after)
        next_available_at = None
        if used >= policy.analyses and policy.analyses > 0:
            # More than one entry may need to expire if the limit was lowered.
            freeing = ledger.nth_reservation_time(
                session, user.id, after=after, position=used - policy.analyses
            )
            next_available_at = None if freeing is None else freeing + policy.window
        return QuotaStatus(policy.analyses, used, next_available_at)

    def reserve(
        self,
        session: Session,
        user: User,
        *,
        run_id: UUID,
        reason: str,
        idempotency_key: str | None,
        fingerprint: str,
    ) -> UsageEvent:
        """Spend one unit, or raise. ``user`` must have been locked in this transaction."""
        now = ledger.database_now(session)
        status = self._status(session, user, now)
        if status.remaining == 0:
            raise QuotaExceededError(limit=status.limit, retry_at=status.next_available_at)
        entry = UsageEvent(
            user_id=user.id,
            kind=KIND_RESERVATION,
            reason=reason,
            run_id=run_id,
            idempotency_key=idempotency_key,
            request_fingerprint=None if idempotency_key is None else fingerprint,
            tier=user.tier,
            limit_applied=status.limit,
            window_seconds=int(self.policy_for(user.tier).window.total_seconds()),
            created_at=now,
        )
        insert(session, entry)
        return entry

    def refund(self, run_id: UUID, reason: str) -> RefundOutcome:
        """Return the unit a run spent, in a transaction of its own. See ``refund_within``."""
        with store_errors(), self._database.transaction() as session:
            return self.refund_within(session, run_id, reason)

    def refund_within(self, session: Session, run_id: UUID, reason: str) -> RefundOutcome:
        """Return the unit a run spent, inside the caller's transaction.

        For the job system, never for a request: it takes no account, because the caller is the
        platform reporting what happened to a run. The job system calls it in the transaction that
        ends the job, so a run is never final without its refund decision (ADR-0014).

        Safe to call again. Platform failures are always refunded; refunds the user caused are
        capped per window.
        """
        if reason not in REFUND_REASONS:
            raise InvalidRequestError("unknown refund reason")
        reservation = ledger.find_reservation_for_run(session, run_id)
        if reservation is None:
            raise ResourceNotFoundError
        # The lock comes before the checks below, so two refunds cannot both pass them. The
        # account may be gone by now; its ledger entries are still settled.
        lock_by_id(session, reservation.user_id)
        if ledger.find_refund_of(session, reservation.id) is not None:
            return RefundOutcome.ALREADY_REFUNDED
        now = ledger.database_now(session)
        if reason in USER_CAUSED_REFUND_REASONS:
            policy = self.policy_for(reservation.tier)
            given = ledger.count_refunds(
                session,
                reservation.user_id,
                reasons=USER_CAUSED_REFUND_REASONS,
                after=now - policy.window,
            )
            if given >= policy.user_refunds:
                return RefundOutcome.CAP_REACHED
        insert(
            session,
            UsageEvent(
                user_id=reservation.user_id,
                kind=KIND_REFUND,
                reason=reason,
                run_id=run_id,
                refunds_id=reservation.id,
                tier=reservation.tier,
                limit_applied=reservation.limit_applied,
                window_seconds=reservation.window_seconds,
                created_at=now,
            ),
        )
        return RefundOutcome.REFUNDED
