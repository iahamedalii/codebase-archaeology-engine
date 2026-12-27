"""Carrying out recorded deletions (ADR-0006, Doc 03 s17, Doc 04 s9.3).

Deleting something hides it at once and records one step per store that must forget it. This runs
those steps, each in its own transaction and each retried on its own, so a failure in one store
never undoes or blocks another. A store with no cleaner in this process is left alone, never
reported as done.

Two things make a step wait without using up an attempt: a job of the run that has not ended yet
(it could still write), and a store that cannot be reached.
"""

import logging
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.orm import Session

from app.persistence.database import Database
from app.persistence.models import (
    ACTIVE_JOB_STATES,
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
BUSY_DELAY = timedelta(seconds=30)
UNREACHABLE_DELAY = timedelta(seconds=60)
UNREACHABLE_CODE = "STORE_UNREACHABLE"


class StoreUnreachableError(Exception):
    """The store cannot be asked at the moment. Not a failure of this deletion."""


class _JobStillActive(Exception):
    pass


class StoreCleaner(Protocol):
    def remove(self, namespace_id: UUID) -> str | None:
        """Remove everything the store holds for this run, source or account. Safe to repeat.

        May return a short code to record with the completed step.
        """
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
                    note = self._execute(session, step)
                    self._complete(session, step, note)
                finished += 1
            except _JobStillActive:
                self._defer(step, BUSY_DELAY, None)
            except StoreUnreachableError:
                logger.warning("cleanup store unreachable", extra={"store": step.store})
                self._defer(step, UNREACHABLE_DELAY, UNREACHABLE_CODE)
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

    def _execute(self, session: Session, step: _Due) -> str | None:
        if self._has_active_job(session, step):
            raise _JobStillActive
        if step.store == POSTGRES:
            self._remove_rows(session, step)
            return None
        # The store's own call happens inside this transaction: if it fails, the step stays pending.
        return self._cleaners[step.store].remove(step.namespace_id)

    def _has_active_job(self, session: Session, step: _Due) -> bool:
        query = select(Job.id).where(Job.state.in_(ACTIVE_JOB_STATES))
        if step.store == POSTGRES and step.target_type == TARGET_SOURCE:
            query = query.join(AnalysisRun, AnalysisRun.id == Job.run_id).where(
                AnalysisRun.source_id == step.namespace_id
            )
        else:
            query = query.where(Job.run_id == step.namespace_id)
        return session.scalar(query.limit(1)) is not None

    def _remove_rows(self, session: Session, step: _Due) -> None:
        """Delete a hidden run or source. Rows below it go with the foreign-key cascades."""
        if step.target_type == TARGET_RUN:
            session.execute(
                delete(AnalysisRun).where(
                    AnalysisRun.id == step.namespace_id, AnalysisRun.deleted_at.is_not(None)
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

    def _complete(self, session: Session, step: _Due, note: str | None) -> None:
        session.execute(
            update(CleanupStep)
            .where(CleanupStep.id == step.step_id)
            .values(
                status="done",
                completed_at=func.now(),
                attempts=CleanupStep.attempts + 1,
                last_error_code=note,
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

    def _defer(self, step: _Due, delay: timedelta, code: str | None) -> None:
        try:
            with self._database.transaction() as session:
                session.execute(
                    update(CleanupStep)
                    .where(CleanupStep.id == step.step_id, CleanupStep.status == "pending")
                    .values(next_attempt_at=func.now() + delay, last_error_code=code)
                )
        except Exception:
            logger.exception("could not postpone a cleanup step")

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
