"""What a person is told about a run's graph (ADR-0004, ADR-0019).

The stored record says what the last graph job achieved; an active job says more is coming. From
both comes one ``graph_status``, and with the run's own status one ``availability``.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.orm import Session

from app.analysis.graph import PROJECTION_VERSION
from app.persistence import graph
from app.persistence.models import CORE_COMPLETED, CORE_FAILED, AnalysisRun, GraphProjection

STATUS_NONE = "none"  # nothing has been projected or queued
STATUS_PENDING = graph.PENDING
STATUS_WRITING = graph.WRITING
STATUS_VALIDATED = graph.VALIDATED
STATUS_FAILED = graph.FAILED

COMPLETE = "complete"
DEGRADED = "degraded"
UNAVAILABLE = "failed"


@dataclass(frozen=True)
class GraphState:
    status: str
    error_code: str | None = None
    nodes: int | None = None
    edges: int | None = None


def state_of(record: GraphProjection | None, active_job: bool) -> GraphState:
    if active_job:
        writing = record is not None and record.status == graph.WRITING
        return GraphState(STATUS_WRITING if writing else STATUS_PENDING)
    if record is None:
        return GraphState(STATUS_NONE)
    if record.status == graph.VALIDATED:
        return GraphState(STATUS_VALIDATED, nodes=record.node_count, edges=record.edge_count)
    if record.status == graph.FAILED:
        return GraphState(STATUS_FAILED, error_code=record.error_code)
    return GraphState(STATUS_PENDING)


def availability(core_status: str, state: GraphState) -> str | None:
    """None while the run is not finished, and for a cancelled one."""
    if core_status == CORE_COMPLETED:
        return COMPLETE if state.status == STATUS_VALIDATED else DEGRADED
    if core_status == CORE_FAILED:
        return UNAVAILABLE
    return None


def states_of(session: Session, runs: Sequence[AnalysisRun]) -> dict[UUID, GraphState]:
    ids = [run.id for run in runs]
    records = graph.projections_by_run(session, ids, PROJECTION_VERSION)
    active = graph.runs_with_active_graph_job(session, ids)
    return {run_id: state_of(records.get(run_id), run_id in active) for run_id in ids}
