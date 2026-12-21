"""Carrying out recorded deletions (ADR-0006, Doc 03 s17, Doc 04 s9.3).

Deleting something hides it at once and records one step per store that must forget it. This runs
those steps, each in its own transaction and each retried on its own, so a failure in one store
never undoes or blocks another. A store with no cleaner in this process is left alone, never
reported as done: nothing in this phase has put anything in Neo4j, but nothing here may claim it
has been cleaned either.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.orm import Session

from app.persistence.database import Database
from app.persistence.models import (
    TARGET_ACCOUNT,
    TARGET_RUN,
    TARGET_SOURCE,
    AnalysisRun,
    CleanupIntent,
    CleanupStep,
    Job,
    RepositorySource,
)

logger = logging.getLogger(__name__)

POSTGRES = "postgres"
MAX_STEP_ATTEMPTS = 10
MAX_RETRY_DELAY = timedelta(hours=1)
FAILED_CODE = "CLEANUP_FAILED"


class StoreCleaner(Protocol):
    def remove(self, namespace_id: UUID) -> None:
        """Remove everything the store holds for this run, source or account. Safe to repeat."""
        ...


@dataclass(frozen=True)
class _Due:
    step_id: UUID
    intent_id: UUID
    store: str
    namespace_id: UUID
    target_type: str
    attempts: int


class CleanupExecutor:
    def __init__(self, database: Database, cleaners: Mapping[str, StoreCleaner]) -> None:
        self._database = database
        self._cleaners = dict(cleaners)

    @property
    def handled_stores(self) -> tuple[str, ...]:
        return (POSTGRES, *self._cleaners)

    def run_due(self, *, limit: int = 20) -> int:
        """Run due steps. Returns how many finished."""
        with self._database.transaction() as session:
            due = self._due(session, limit)
        finished = 0
        for step in due:
            try:
                with self._database.transaction() as session:
                    claimed = self._lock_step(session, step.step_id)
                    if not claimed:
                        continue  # another worker has it, or it is already done
                    self._execute(session, step)
                    self._complete(session, step)
                finished += 1
            except Exception as error:
                logger.warning(
                    "cleanup step failed",
                    extra={
                        "store": step.store,
                        "step_id": str(step.step_id),
                        "error": type(error).__name__,
                    },
                )
                self._record_failure(step)
        return finished

    def _due(self, session: Session, limit: int) -> list[_Due]:
        rows = session.execute(
            select(
                CleanupStep.id,
                CleanupStep.intent_id,
                CleanupStep.store,
                CleanupStep.namespace_id,
                CleanupIntent.target_type,
                CleanupStep.attempts,
            )
            .join(CleanupIntent, CleanupIntent.id == CleanupStep.intent_id)
            .where(
                CleanupStep.status == "pending",
                CleanupStep.next_attempt_at <= func.now(),
                CleanupStep.store.in_(self.handled_stores),
                # Account deletion (D-046) is designed but not offered, so it is not run either.
                CleanupIntent.target_type != TARGET_ACCOUNT,
            )
            .order_by(CleanupStep.next_attempt_at)
            .limit(limit)
        ).all()
        return [_Due(*row) for row in rows]

    def _lock_step(self, session: Session, step_id: UUID) -> bool:
        found = session.scalar(
            select(CleanupStep.id)
            .where(CleanupStep.id == step_id, CleanupStep.status == "pending")
            .with_for_update(skip_locked=True)
        )
        return found is not None

    def _execute(self, session: Session, step: _Due) -> None:
        if step.store == POSTGRES:
            self._remove_rows(session, step)
            return
        # The store's own call happens inside this transaction: if it fails, the step stays pending.
        self._cleaners[step.store].remove(step.namespace_id)

    def _remove_rows(self, session: Session, step: _Due) -> None:
        """Delete a hidden run or source. Rows below it go with the foreign-key cascades."""
        if step.target_type == TARGET_RUN:
            busy = exists().where(
                Job.run_id == AnalysisRun.id,
                Job.state.in_(("queued", "running", "cancel_requested")),
            )
            session.execute(
                delete(AnalysisRun).where(
                    AnalysisRun.id == step.namespace_id,
                    AnalysisRun.deleted_at.is_not(None),
                    ~busy,
                )
            )
        elif step.target_type == TARGET_SOURCE:
            session.execute(
                delete(RepositorySource).where(
                    RepositorySource.id == step.namespace_id,
                    RepositorySource.deleted_at.is_not(None),
                )
            )
        else:  # pragma: no cover - excluded by the due query
            raise ValueError("unsupported cleanup target")

    def _complete(self, session: Session, step: _Due) -> None:
        session.execute(
            update(CleanupStep)
            .where(CleanupStep.id == step.step_id)
            .values(
                status="done",
                completed_at=func.now(),
                attempts=CleanupStep.attempts + 1,
                last_error_code=None,
            )
        )
        remaining = session.scalar(
            select(func.count())
            .select_from(CleanupStep)
            .where(CleanupStep.intent_id == step.intent_id, CleanupStep.status != "done")
        )
        if not remaining:
            session.execute(
                update(CleanupIntent)
                .where(CleanupIntent.id == step.intent_id)
                .values(completed_at=func.now())
            )

    def _record_failure(self, step: _Due) -> None:
        attempts = step.attempts + 1
        delay = min(timedelta(seconds=30 * 2 ** (attempts - 1)), MAX_RETRY_DELAY)
        try:
            with self._database.transaction() as session:
                session.execute(
                    update(CleanupStep)
                    .where(CleanupStep.id == step.step_id, CleanupStep.status == "pending")
                    .values(
                        attempts=attempts,
                        last_error_code=FAILED_CODE,
                        next_attempt_at=func.now() + delay,
                        # Out of attempts: stop retrying and leave it for a person to look at.
                        status="failed" if attempts >= MAX_STEP_ATTEMPTS else "pending",
                    )
                )
        except Exception:
            logger.exception("could not record a cleanup failure")
