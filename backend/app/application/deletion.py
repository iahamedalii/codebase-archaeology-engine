"""Requesting deletion (ADR-0006): hide at once, and record what each store still has to remove.

The rows themselves are removed by a worker (Phase 5 onwards), which needs a database privilege the
API does not have. Deletion never refunds quota. Account deletion (D-046) is designed in the data
model but not offered yet. A running analysis blocks deletion; a graph job does not, it is told to
stop and the cleanup waits for it (ADR-0019).
"""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.accounts import Account
from app.application.errors import ResourceBusyError, ResourceNotFoundError
from app.application.ownership import ensure_owner
from app.application.store import store_errors
from app.persistence import analyses, cleanup, graph
from app.persistence.database import Database
from app.persistence.models import TARGET_RUN, TARGET_SOURCE
from app.persistence.users import lock_by_id

# Stores keyed by a run, cleaned independently of the PostgreSQL rows.
RUN_STORES = ("neo4j", "redis", "workspace")


class DeletionService:
    def __init__(self, database: Database) -> None:
        self._database = database

    def delete_run(self, account: Account, run_id: UUID) -> UUID:
        """Hide one analysis and return the id of the recorded cleanup."""
        with store_errors(), self._database.transaction() as session:
            _lock(session, account)
            run = analyses.find_run(session, run_id)
            if run is None:
                raise ResourceNotFoundError
            ensure_owner(account, run.owner_id)
            _refuse_if_busy(session, [run.id])
            graph.request_cancel_of_graph_jobs(session, [run.id])
            analyses.hide_runs(session, [run.id])
            return cleanup.add_intent(
                session,
                target_type=TARGET_RUN,
                target_id=run.id,
                requested_by=account.id,
                steps=[("postgres", run.id), *((store, run.id) for store in RUN_STORES)],
            )

    def delete_source(self, account: Account, source_id: UUID) -> UUID:
        """Hide a repository with all of its analyses."""
        with store_errors(), self._database.transaction() as session:
            _lock(session, account)
            source = analyses.find_source(session, source_id)
            if source is None:
                raise ResourceNotFoundError
            ensure_owner(account, source.owner_id)
            run_ids = analyses.run_ids_of_source(session, source.id)
            _refuse_if_busy(session, run_ids)
            graph.request_cancel_of_graph_jobs(session, run_ids)
            analyses.hide_runs(session, run_ids)
            analyses.hide_source(session, source.id)
            steps = [("postgres", source.id)]
            steps += [(store, run_id) for run_id in run_ids for store in RUN_STORES]
            return cleanup.add_intent(
                session,
                target_type=TARGET_SOURCE,
                target_id=source.id,
                requested_by=account.id,
                steps=steps,
            )


def _lock(session: Session, account: Account) -> None:
    # The same lock a submission takes, so no job can appear between the check and the delete.
    if lock_by_id(session, account.id) is None:
        raise ResourceNotFoundError


def _refuse_if_busy(session: Session, run_ids: Sequence[UUID]) -> None:
    if analyses.has_active_job(session, run_ids, analysis_only=True):
        raise ResourceBusyError
