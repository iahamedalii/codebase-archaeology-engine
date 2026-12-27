"""The graph job: build a run's graph in Neo4j from its stored rows, and check it (ADR-0019).

It reads PostgreSQL only, so it can be repeated at any time without the repository. It clears the
run's part of the graph first, writes in batches, compares what is there with what should be, and
only then writes the marker that says the graph is whole. A failure changes nothing about the run.
"""

import logging
from collections.abc import Sequence

from app.analysis.graph import (
    NODE_LABELS,
    PROJECTION_VERSION,
    RELATIONSHIP_TYPES,
    GraphEdge,
    GraphTooLargeError,
    RunGraph,
    build_graph,
)
from app.application.graph_store import GraphStore, GraphStoreError
from app.application.job_errors import PermanentJobError, TransientJobError
from app.application.job_runner import JobContext
from app.persistence import graph
from app.persistence.database import Database

logger = logging.getLogger(__name__)

STAGE_PROJECTION = "graph_projection"
ERROR_TOO_LARGE = "GRAPH_TOO_LARGE"
ERROR_INVALID = "GRAPH_VALIDATION_FAILED"
ERROR_SCHEMA = "GRAPH_SCHEMA_MISSING"
ERROR_NOT_CONFIGURED = "GRAPH_NOT_CONFIGURED"
BATCH = 1_000
SAMPLE_EDGES = 200


class GraphProjectionHandler:
    def __init__(
        self,
        database: Database,
        store: GraphStore,
        *,
        max_nodes: int,
        max_edges: int,
        batch: int = BATCH,
    ) -> None:
        self._database = database
        self._store = store
        self._max_nodes = max_nodes
        self._max_edges = max_edges
        self._batch = batch

    def __call__(self, context: JobContext) -> None:
        context.enter_stage(STAGE_PROJECTION)
        context.start_projection()
        built = self._build(context)
        try:
            if not self._store.schema_ready():
                raise TransientJobError(ERROR_SCHEMA)
            self._write(context, built)
            self._validate(context, built)
            self._store.write_marker(
                context.run_id,
                version=PROJECTION_VERSION,
                nodes=len(built.nodes),
                edges=len(built.edges),
            )
        except GraphStoreError as error:
            raise TransientJobError(error.code) from error
        context.finish_projection(len(built.nodes), len(built.edges))
        logger.info(
            "graph validated",
            extra={
                "run_id": str(context.run_id),
                "nodes": len(built.nodes),
                "edges": len(built.edges),
            },
        )

    def _build(self, context: JobContext) -> RunGraph:
        with self._database.transaction() as session:
            rows = graph.graph_rows(session, context.run_id)
        try:
            return build_graph(
                rows.files,
                rows.symbols,
                rows.imports,
                max_nodes=self._max_nodes,
                max_edges=self._max_edges,
            )
        except GraphTooLargeError as error:
            raise PermanentJobError(ERROR_TOO_LARGE, user_caused=False) from error

    def _write(self, context: JobContext, built: RunGraph) -> None:
        run_id = context.run_id
        while True:
            context.poll()
            if self._store.remove_batch(run_id, self._batch) < self._batch:
                break
        for label in NODE_LABELS:
            for nodes in _batches(built.nodes_labelled(label), self._batch):
                context.poll()
                self._store.write_nodes(run_id, label, nodes)
        for relationship in RELATIONSHIP_TYPES:
            for edges in _batches(built.edges_of(relationship), self._batch):
                context.poll()
                self._store.write_edges(run_id, relationship, edges)

    def _validate(self, context: JobContext, built: RunGraph) -> None:
        """Counts by type, nothing leaving the run, and a sample of edges followed."""
        context.poll()
        counts = self._store.counts(context.run_id)
        expected_nodes = {label: len(built.nodes_labelled(label)) for label in NODE_LABELS}
        expected_edges = {kind: len(built.edges_of(kind)) for kind in RELATIONSHIP_TYPES}
        sample = _sample(built.edges, SAMPLE_EDGES)
        if (
            counts.nodes != expected_nodes
            or counts.edges != expected_edges
            or counts.crossing != 0
            or (sample and self._store.matching_edges(context.run_id, sample) != len(sample))
        ):
            logger.error(
                "graph does not match the stored results",
                extra={
                    "run_id": str(context.run_id),
                    "expected": {**expected_nodes, **expected_edges},
                    "found": {**counts.nodes, **counts.edges, "crossing": counts.crossing},
                },
            )
            raise TransientJobError(ERROR_INVALID)


def unconfigured_graph_handler(_context: JobContext) -> None:
    """A graph job reaching a worker with no graph database: our fault, repaired once there is."""
    raise PermanentJobError(ERROR_NOT_CONFIGURED, user_caused=False)


def _batches[T](items: Sequence[T], size: int) -> list[Sequence[T]]:
    return [items[start : start + size] for start in range(0, len(items), size)]


def _sample(edges: Sequence[GraphEdge], size: int) -> list[GraphEdge]:
    """Edges spread evenly over the whole list: the same ones every time."""
    if len(edges) <= size:
        return list(edges)
    return [edges[index * len(edges) // size] for index in range(size)]
