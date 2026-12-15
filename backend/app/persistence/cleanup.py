"""Deletion intents and their per-store steps (ADR-0006)."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.persistence.models import CleanupIntent, CleanupStep


def add_intent(
    session: Session,
    *,
    target_type: str,
    target_id: UUID,
    requested_by: UUID,
    steps: Sequence[tuple[str, UUID]],
) -> UUID:
    """Record what must be removed, store by store. Executed by a worker from Phase 5."""
    intent = CleanupIntent(target_type=target_type, target_id=target_id, requested_by=requested_by)
    session.add(intent)
    session.flush()
    session.add_all(
        CleanupStep(intent_id=intent.id, store=store, namespace_id=namespace)
        for store, namespace in steps
    )
    session.flush()
    return intent.id
