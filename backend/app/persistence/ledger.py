"""Queries on the append-only quota ledger (ADR-0005)."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import ColumnElement, exists, func, select
from sqlalchemy.orm import Session, aliased

from app.persistence.models import (
    KIND_REFUND,
    KIND_RESERVATION,
    REASON_PLATFORM_FAILURE,
    UsageEvent,
)


def database_now(session: Session) -> datetime:
    """The database's clock at this instant.

    Not ``now()``, which is when the transaction began: a transaction that waited for a lock would
    otherwise work with a time from before the holder's entries were written.
    """
    moment: datetime = session.execute(select(func.clock_timestamp())).scalar_one()
    return moment


def _counted(user_id: UUID, after: datetime) -> tuple[ColumnElement[bool], ...]:
    """Reservations that still count: newer than ``after`` and never refunded."""
    refund = aliased(UsageEvent)
    return (
        UsageEvent.user_id == user_id,
        UsageEvent.kind == KIND_RESERVATION,
        UsageEvent.created_at > after,
        ~exists().where(refund.refunds_id == UsageEvent.id),
    )


def count_reservations(session: Session, user_id: UUID, *, after: datetime) -> int:
    query = select(func.count()).select_from(UsageEvent).where(*_counted(user_id, after))
    return session.scalar(query) or 0


def nth_reservation_time(
    session: Session, user_id: UUID, *, after: datetime, position: int
) -> datetime | None:
    """When the ``position``-th oldest counted reservation (from 0) was made."""
    query = (
        select(UsageEvent.created_at)
        .where(*_counted(user_id, after))
        .order_by(UsageEvent.created_at, UsageEvent.id)
        .offset(position)
        .limit(1)
    )
    return session.scalar(query)


def count_refunds(
    session: Session, user_id: UUID, *, reasons: Sequence[str], after: datetime
) -> int:
    query = (
        select(func.count())
        .select_from(UsageEvent)
        .where(
            UsageEvent.user_id == user_id,
            UsageEvent.kind == KIND_REFUND,
            UsageEvent.reason.in_(reasons),
            UsageEvent.created_at > after,
        )
    )
    return session.scalar(query) or 0


def find_reservation_for_run(session: Session, run_id: UUID) -> UsageEvent | None:
    query = select(UsageEvent).where(
        UsageEvent.run_id == run_id, UsageEvent.kind == KIND_RESERVATION
    )
    return session.scalars(query).one_or_none()


def find_reservation_by_key(session: Session, user_id: UUID, key: str) -> UsageEvent | None:
    query = select(UsageEvent).where(
        UsageEvent.user_id == user_id, UsageEvent.idempotency_key == key
    )
    return session.scalars(query).one_or_none()


def platform_refunded_runs(session: Session, run_ids: Sequence[UUID]) -> set[UUID]:
    """The runs whose reservation was given back because the platform failed them."""
    refund = aliased(UsageEvent)
    query = (
        select(UsageEvent.run_id)
        .join(refund, refund.refunds_id == UsageEvent.id)
        .where(UsageEvent.run_id.in_(run_ids), refund.reason == REASON_PLATFORM_FAILURE)
    )
    return {run_id for run_id in session.scalars(query) if run_id is not None}


def find_refund_of(session: Session, reservation_id: UUID) -> UsageEvent | None:
    query = select(UsageEvent).where(UsageEvent.refunds_id == reservation_id)
    return session.scalars(query).one_or_none()


def list_entries(session: Session, user_id: UUID, *, limit: int) -> Sequence[UsageEvent]:
    """The account's own ledger, newest first (ADR-0005 clause 9)."""
    return session.scalars(
        select(UsageEvent)
        .where(UsageEvent.user_id == user_id)
        .order_by(UsageEvent.created_at.desc(), UsageEvent.id)
        .limit(limit)
    ).all()
