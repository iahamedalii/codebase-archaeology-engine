"""Keeping the graph true to PostgreSQL: the sweeper and the deletion cleaners (ADR-0019).

The sweeper runs in the worker's supervisor. It only queues work while the graph database answers,
so an outage costs nothing but time. It:

* projects completed runs that have no graph yet (including those from before Phase 8);
* queues another attempt for graphs that failed or were left unfinished, a limited number of times;
* notices a validated graph that is no longer there (a wiped volume) and queues it again;
* removes graphs of runs deleted while no graph database was configured.
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import timedelta
from uuid import UUID

from app.analysis.graph import PROJECTION_VERSION
from app.application.cleanup_executor import StoreUnreachableError
from app.application.graph_projection import ERROR_TOO_LARGE
from app.application.graph_store import GraphStore, GraphStoreError, remove_run
from app.application.job_lifecycle import GRAPH_CANCELLED
from app.persistence import graph
from app.persistence.database import Database
from app.persistence.users import lock_by_id

logger = logging.getLogger(__name__)

ERROR_LOST = "GRAPH_LOST"
# Recorded on a deletion step when there was no graph database to remove anything from.
SKIPPED = "GRAPH_SKIPPED"
# Failures another attempt cannot change, or that a person chose.
NEVER_RETRY = (ERROR_TOO_LARGE, GRAPH_CANCELLED)


class GraphRunCleaner:
    """Removes a deleted run's graph."""

    def __init__(self, store: GraphStore) -> None:
        self._store = store

    def remove(self, namespace_id: UUID) -> None:
        try:
            remove_run(self._store, namespace_id)
        except GraphStoreError as error:
            # Waits without using up the step's attempts: an outage is not a failed deletion.
            raise StoreUnreachableError from error


class SkippedGraphCleaner:
    """For a worker with no graph database: the step completes, and records that it was skipped,
    so a worker that does have one removes anything an earlier configuration wrote.
    """

    def remove(self, namespace_id: UUID) -> str:
        del namespace_id
        return SKIPPED


@dataclass(frozen=True)
class SweepPolicy:
    max_repairs: int
    job_max_attempts: int
    repair_cooldown: timedelta = timedelta(minutes=1)
    recheck_after: timedelta = timedelta(minutes=5)
    batch: int = 10


class GraphSweeper:
    def __init__(self, database: Database, store: GraphStore, policy: SweepPolicy) -> None:
        self._database = database
        self._store = store
        self._policy = policy

    def sweep(self) -> int:
        """Returns how many graph jobs it queued. Does nothing while the graph does not answer."""
        try:
            self._store.ping()
            if not self._store.schema_ready():
                logger.warning("graph schema missing: run `python scripts/dev.py graph`")
                return 0
            self._find_lost()
            self._remove_skipped()
        except GraphStoreError:
            return 0
        policy = self._policy
        with self._database.transaction() as session:
            fresh = graph.unprojected_runs(session, PROJECTION_VERSION, limit=policy.batch)
            broken = graph.repairable_runs(
                session,
                PROJECTION_VERSION,
                max_repairs=policy.max_repairs,
                cooldown=policy.repair_cooldown,
                never_retry=NEVER_RETRY,
                limit=policy.batch,
            )
        queued = self._queue(fresh, repair=False)
        return queued + self._queue(broken, repair=True)

    def _queue(self, runs: Sequence[tuple[UUID, UUID]], *, repair: bool) -> int:
        queued = 0
        for run_id, owner_id in runs:
            try:
                with self._database.transaction() as session:
                    # The lock a deletion takes: a run cannot be hidden between check and insert.
                    lock_by_id(session, owner_id)
                    if graph.projectable_owner(session, run_id) is None:
                        continue
                    if graph.active_graph_job(session, run_id) is not None:
                        continue
                    record = graph.find_projection(session, run_id, PROJECTION_VERSION)
                    graph.set_projection(
                        session,
                        run_id,
                        PROJECTION_VERSION,
                        status=graph.PENDING,
                        # Kept so that a failed repair still says what it was repairing.
                        error_code=None if record is None else record.error_code,
                        count_repair=repair,
                    )
                    graph.add_graph_job(
                        session,
                        run_id,
                        max_attempts=self._policy.job_max_attempts,
                        correlation_id=None,
                    )
                queued += 1
            except Exception:
                logger.exception("could not queue a graph job", extra={"run_id": str(run_id)})
        return queued

    def _find_lost(self) -> None:
        with self._database.transaction() as session:
            due = graph.validated_runs_to_check(
                session,
                PROJECTION_VERSION,
                older_than=self._policy.recheck_after,
                limit=self._policy.batch * 5,
            )
        if not due:
            return
        present = self._store.marked(due, version=PROJECTION_VERSION)
        with self._database.transaction() as session:
            graph.mark_checked(session, present, PROJECTION_VERSION)
            for run_id in set(due) - present:
                logger.warning("a validated graph is missing", extra={"run_id": str(run_id)})
                graph.mark_lost(session, run_id, PROJECTION_VERSION, ERROR_LOST)

    def _remove_skipped(self) -> None:
        with self._database.transaction() as session:
            skipped = graph.skipped_graph_removals(session, SKIPPED, limit=self._policy.batch)
        for step_id, run_id in skipped:
            remove_run(self._store, run_id)
            with self._database.transaction() as session:
                graph.clear_skipped_removal(session, step_id)
