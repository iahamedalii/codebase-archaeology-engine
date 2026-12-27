"""What the application needs from a graph database (ADR-0019). ``integrations`` implements it.

Every operation is scoped to one run: there is no query that can reach across runs. Callers check
ownership in PostgreSQL before asking; the graph knows nothing about accounts.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from app.analysis.graph import GraphEdge, GraphNode

DIRECTION_OUT = "out"
DIRECTION_IN = "in"


class GraphStoreError(Exception):
    """The graph database did not do what was asked. ``code`` is safe to store and to show."""

    code = "GRAPH_ERROR"


class GraphUnavailableError(GraphStoreError):
    """It could not be reached, or would not let us in."""

    code = "GRAPH_UNAVAILABLE"


@dataclass(frozen=True)
class GraphCounts:
    nodes: dict[str, int]  # by label
    edges: dict[str, int]  # by relationship type
    crossing: int  # relationships that leave the run: must always be 0


class GraphStore(Protocol):
    def ping(self) -> None: ...

    def schema_ready(self) -> bool:
        """True when the uniqueness constraints that make writes repeatable exist."""
        ...

    def ensure_schema(self) -> None: ...

    def remove_batch(self, run_id: UUID, limit: int) -> int:
        """Remove the run's marker and up to ``limit`` of its nodes; returns how many nodes."""
        ...

    def write_nodes(self, run_id: UUID, label: str, nodes: Sequence[GraphNode]) -> None: ...

    def write_edges(self, run_id: UUID, relationship: str, edges: Sequence[GraphEdge]) -> None: ...

    def counts(self, run_id: UUID) -> GraphCounts: ...

    def matching_edges(self, run_id: UUID, edges: Sequence[GraphEdge]) -> int:
        """How many of these edges exist."""
        ...

    def write_marker(self, run_id: UUID, *, version: int, nodes: int, edges: int) -> None:
        """Written last: a run without a marker is not completely there."""
        ...

    def marked(self, run_ids: Sequence[UUID], *, version: int) -> set[UUID]: ...

    def neighbours(
        self,
        run_id: UUID,
        node_ids: Sequence[str],
        *,
        direction: str,
        types: Sequence[str],
        limit: int,
    ) -> list[GraphEdge]:
        """Edges leaving (``out``) or arriving at (``in``) the nodes, imports first."""
        ...

    def most_connected_files(self, run_id: UUID, limit: int) -> list[tuple[str, int]]:
        """(file id, imports in and out), most connected first."""
        ...

    def imports_between(
        self, run_id: UUID, node_ids: Sequence[str], limit: int
    ) -> list[GraphEdge]: ...

    def close(self) -> None: ...


def remove_run(store: GraphStore, run_id: UUID, *, batch: int = 5_000) -> None:
    """Remove everything of a run, in bounded transactions. Safe to repeat."""
    while store.remove_batch(run_id, batch) >= batch:
        pass
