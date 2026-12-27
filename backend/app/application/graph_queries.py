"""Reading a run's graph, for its owner only, within fixed bounds (ADR-0019, Doc 04 s7).

Ownership is decided in PostgreSQL before the graph is asked anything. The graph answers with
identifiers; names and paths are filled in from PostgreSQL. A graph that is not validated, or is no
longer there, is never served: the caller is told why instead.
"""

from collections.abc import Sequence
from dataclasses import dataclass, field
from uuid import UUID

from sqlalchemy.orm import Session

from app.analysis.graph import PROJECTION_VERSION, RELATIONSHIP_TYPES, GraphEdge
from app.application.accounts import Account
from app.application.admission import Admission
from app.application.errors import (
    AccountSuspendedError,
    GraphAlreadyBuiltError,
    GraphNotAvailableError,
    InvalidRequestError,
    ResourceNotFoundError,
)
from app.application.graph_status import STATUS_VALIDATED, GraphState, states_of
from app.application.graph_store import (
    DIRECTION_IN,
    DIRECTION_OUT,
    GraphStore,
    GraphStoreError,
)
from app.application.ownership import ensure_owner
from app.application.store import store_errors
from app.observability.context import correlation_id_var
from app.persistence import analyses, graph
from app.persistence.database import Database
from app.persistence.models import CORE_COMPLETED, STATUS_ACTIVE, AnalysisRun
from app.persistence.users import lock_by_id

DIRECTION_BOTH = "both"
DIRECTIONS = (DIRECTION_OUT, DIRECTION_IN, DIRECTION_BOTH)
DEFAULT_OVERVIEW_FILES = 100
MAX_OVERVIEW_FILES = 200
MAX_OVERVIEW_EDGES = 500
DEFAULT_EXPAND_NODES = 100
MAX_EXPAND_NODES = 300
MAX_EXPAND_EDGES = 1_000
MAX_DEPTH = 3


@dataclass(frozen=True)
class GraphNodeView:
    id: UUID
    type: str  # "file" or "symbol"
    kind: str
    name: str
    qualified_name: str | None
    path: str
    language: str | None
    line: int | None
    imports: int | None = None  # in the overview: imports in and out


@dataclass(frozen=True)
class GraphEdgeView:
    source: str
    target: str
    type: str
    count: int


@dataclass(frozen=True)
class GraphView:
    nodes: list[GraphNodeView]
    edges: list[GraphEdgeView]
    truncated: bool  # a limit was reached: there is more than is shown
    total_nodes: int
    total_edges: int
    # Imports of the whole run that name no file of it, by why: they have no edge.
    imports_without_edge: dict[str, int] = field(default_factory=dict)


@dataclass(frozen=True)
class GraphRetry:
    job_id: UUID
    accepted: bool  # False when a graph job was already waiting or running


class GraphService:
    def __init__(
        self,
        database: Database,
        store: GraphStore | None,
        *,
        admission: Admission | None = None,
        job_max_attempts: int | None = None,
    ) -> None:
        self._database = database
        self._store = store
        self._admission = admission
        self._job_max_attempts = job_max_attempts

    def overview(
        self, account: Account, run_id: UUID, *, limit: int = DEFAULT_OVERVIEW_FILES
    ) -> GraphView:
        """The files with the most imports in and out, and the imports between them."""
        limit = _bounded(limit, "limit", MAX_OVERVIEW_FILES)
        state = self._readable(account, run_id)
        store = self._present(run_id, state)
        try:
            ranked = store.most_connected_files(run_id, limit + 1)
            truncated = len(ranked) > limit
            degrees = dict(ranked[:limit])
            edges = store.imports_between(run_id, list(degrees), MAX_OVERVIEW_EDGES + 1)
        except GraphStoreError as error:
            raise GraphNotAvailableError("unreachable", state.status) from error
        truncated = truncated or len(edges) > MAX_OVERVIEW_EDGES
        return self._view(
            run_id, state, list(degrees), edges[:MAX_OVERVIEW_EDGES], truncated, degrees
        )

    def expand(
        self,
        account: Account,
        run_id: UUID,
        node_id: UUID,
        *,
        direction: str = DIRECTION_BOTH,
        types: Sequence[str] | None = None,
        depth: int = 1,
        limit: int = DEFAULT_EXPAND_NODES,
    ) -> GraphView:
        """The neighbourhood of one node, breadth first, up to ``depth`` hops."""
        if direction not in DIRECTIONS:
            raise InvalidRequestError("direction is out, in or both")
        wanted = tuple(sorted(set(types or RELATIONSHIP_TYPES)))
        if not wanted or any(kind not in RELATIONSHIP_TYPES for kind in wanted):
            raise InvalidRequestError("types are IMPORTS and CONTAINS")
        depth = _bounded(depth, "depth", MAX_DEPTH)
        limit = _bounded(limit, "limit", MAX_EXPAND_NODES)
        state = self._readable(account, run_id)
        with store_errors(), self._database.transaction() as session:
            if node_id not in graph.node_facts(session, run_id, [node_id]):
                raise ResourceNotFoundError
        store = self._present(run_id, state)
        both = (DIRECTION_OUT, DIRECTION_IN)
        directions = both if direction == DIRECTION_BOTH else (direction,)
        start = str(node_id)
        nodes: dict[str, None] = {start: None}  # an ordered set
        edges: dict[tuple[str, str, str], GraphEdge] = {}
        frontier = [start]
        truncated = False
        for _hop in range(depth):
            if not frontier:
                break
            found: list[GraphEdge] = []
            try:
                for way in directions:
                    hop = store.neighbours(
                        run_id,
                        frontier,
                        direction=way,
                        types=wanted,
                        limit=MAX_EXPAND_EDGES + 1,
                    )
                    truncated = truncated or len(hop) > MAX_EXPAND_EDGES
                    found.extend(hop[:MAX_EXPAND_EDGES])
            except GraphStoreError as error:
                raise GraphNotAvailableError("unreachable", state.status) from error
            frontier = []
            # Imports first, then a fixed order: the same request always gives the same answer.
            for edge in sorted(found, key=lambda e: (e.type != "IMPORTS", e.source, e.target)):
                key = (edge.source, edge.target, edge.type)
                if key in edges:
                    continue
                new = [n for n in dict.fromkeys((edge.source, edge.target)) if n not in nodes]
                if len(nodes) + len(new) > limit or len(edges) >= MAX_EXPAND_EDGES:
                    truncated = True
                    continue
                nodes.update(dict.fromkeys(new))
                frontier.extend(new)
                edges[key] = edge
        return self._view(run_id, state, list(nodes), list(edges.values()), truncated, {})

    def retry(self, account: Account, run_id: UUID) -> GraphRetry:
        """Queue a rebuild. Free: the graph is the platform's copy. One at a time per run."""
        if self._admission is not None:
            self._admission.limit_rate(account.id, bucket="graph-retry")
        state = self._readable(account, run_id)
        if self._store is None:
            raise GraphNotAvailableError("not_configured", state.status)
        if state.status == STATUS_VALIDATED:
            try:
                if run_id in self._store.marked([run_id], version=PROJECTION_VERSION):
                    raise GraphAlreadyBuiltError
            except GraphStoreError as error:
                raise GraphNotAvailableError("unreachable", state.status) from error
        with store_errors(), self._database.transaction() as session:
            user = lock_by_id(session, account.id)
            if user is None:
                raise ResourceNotFoundError
            if user.status != STATUS_ACTIVE:
                raise AccountSuspendedError
            _owned(session, account, run_id)
            active = graph.active_graph_job(session, run_id)
            if active is not None:
                return GraphRetry(active.id, accepted=False)
            job_id = graph.add_graph_job(
                session,
                run_id,
                max_attempts=self._job_max_attempts,
                correlation_id=correlation_id_var.get(),
            )
        return GraphRetry(job_id, accepted=True)

    # --- shared --------------------------------------------------------------------------------

    def _readable(self, account: Account, run_id: UUID) -> GraphState:
        """The caller's own completed run, and where its graph stands."""
        with store_errors(), self._database.transaction() as session:
            run = _owned(session, account, run_id)
            state = states_of(session, [run])[run.id]
            if run.core_status != CORE_COMPLETED:
                raise GraphNotAvailableError("not_ready", state.status)
        return state

    def _present(self, run_id: UUID, state: GraphState) -> GraphStore:
        """The store, once the run's graph is known to be validated and still there."""
        if self._store is None:
            raise GraphNotAvailableError("not_configured", state.status)
        if state.status != STATUS_VALIDATED:
            raise GraphNotAvailableError(state.status, state.status)
        try:
            marked = self._store.marked([run_id], version=PROJECTION_VERSION)
        except GraphStoreError as error:
            raise GraphNotAvailableError("unreachable", state.status) from error
        if run_id not in marked:
            raise GraphNotAvailableError("lost", state.status)
        return self._store

    def _view(
        self,
        run_id: UUID,
        state: GraphState,
        node_ids: Sequence[str],
        edges: Sequence[GraphEdge],
        truncated: bool,
        degrees: dict[str, int],
    ) -> GraphView:
        with store_errors(), self._database.transaction() as session:
            facts = graph.node_facts(session, run_id, [UUID(value) for value in node_ids])
            omitted = graph.imports_without_edge(session, run_id)
        nodes = []
        for value in node_ids:
            fact = facts.get(UUID(value))
            if fact is None:
                continue
            nodes.append(
                GraphNodeView(
                    fact.id,
                    fact.label,
                    fact.kind,
                    fact.name,
                    fact.qualified_name,
                    fact.path,
                    fact.language,
                    fact.line,
                    degrees.get(value),
                )
            )
        shown = {str(node.id) for node in nodes}
        return GraphView(
            nodes=nodes,
            edges=[
                GraphEdgeView(e.source, e.target, e.type, e.count)
                for e in edges
                if e.source in shown and e.target in shown
            ],
            truncated=truncated,
            total_nodes=state.nodes or 0,
            total_edges=state.edges or 0,
            imports_without_edge=omitted,
        )


def _owned(session: Session, account: Account, run_id: UUID) -> AnalysisRun:
    run = analyses.find_run(session, run_id)
    if run is None:
        raise ResourceNotFoundError
    ensure_owner(account, run.owner_id)
    return run


def _bounded(value: int, name: str, maximum: int) -> int:
    if not 1 <= value <= maximum:
        raise InvalidRequestError(f"{name} is a number from 1 to {maximum}")
    return value
