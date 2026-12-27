"""Neo4j behind ``application.graph_store.GraphStore`` (ADR-0019).

Every query is a fixed string: values travel as parameters, and the few things Cypher cannot
parameterise (labels and relationship types) pick one of the strings written here. Nothing from a
repository or a request is ever part of a query.
"""

import logging
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from typing import Any, LiteralString
from uuid import UUID

from neo4j import GraphDatabase, ManagedTransaction, Query, unit_of_work
from neo4j.exceptions import AuthError, DriverError, Neo4jError, TransientError

from app.analysis.graph import (
    NODE_FILE,
    NODE_SYMBOL,
    REL_CONTAINS,
    REL_IMPORTS,
    GraphEdge,
    GraphNode,
)
from app.application.graph_store import (
    DIRECTION_IN,
    DIRECTION_OUT,
    GraphCounts,
    GraphStoreError,
    GraphUnavailableError,
)

logger = logging.getLogger(__name__)

WRITE_TIMEOUT_SECONDS = 60.0

_CONSTRAINTS = ("cae_node_identity", "cae_projection_identity")

_SCHEMA: tuple[LiteralString, ...] = (
    "CREATE CONSTRAINT cae_node_identity IF NOT EXISTS "
    "FOR (n:CodeNode) REQUIRE (n.analysis_id, n.id) IS UNIQUE",
    "CREATE CONSTRAINT cae_projection_identity IF NOT EXISTS "
    "FOR (p:Projection) REQUIRE p.analysis_id IS UNIQUE",
    "CREATE INDEX cae_node_analysis IF NOT EXISTS FOR (n:CodeNode) ON (n.analysis_id)",
    "CREATE INDEX cae_file_analysis IF NOT EXISTS FOR (n:File) ON (n.analysis_id)",
    "CALL db.awaitIndexes(60)",
)
_SHOW_CONSTRAINTS: LiteralString = "SHOW CONSTRAINTS YIELD name RETURN name"

_REMOVE_MARKER: LiteralString = "MATCH (p:Projection {analysis_id: $analysis_id}) DELETE p"
_REMOVE_NODES: LiteralString = (
    "MATCH (n:CodeNode {analysis_id: $analysis_id}) WITH n LIMIT $limit "
    "DETACH DELETE n RETURN count(*) AS total"
)

_WRITE_NODES: dict[str, LiteralString] = {
    NODE_FILE: (
        "UNWIND $rows AS row "
        "MERGE (n:CodeNode {analysis_id: $analysis_id, id: row.id}) "
        "SET n:File, n.kind = row.kind"
    ),
    NODE_SYMBOL: (
        "UNWIND $rows AS row "
        "MERGE (n:CodeNode {analysis_id: $analysis_id, id: row.id}) "
        "SET n:Symbol, n.kind = row.kind"
    ),
}
_WRITE_EDGES: dict[str, LiteralString] = {
    REL_CONTAINS: (
        "UNWIND $rows AS row "
        "MATCH (a:CodeNode {analysis_id: $analysis_id, id: row.source}) "
        "MATCH (b:CodeNode {analysis_id: $analysis_id, id: row.target}) "
        "MERGE (a)-[r:CONTAINS]->(b) SET r.count = row.count"
    ),
    REL_IMPORTS: (
        "UNWIND $rows AS row "
        "MATCH (a:CodeNode {analysis_id: $analysis_id, id: row.source}) "
        "MATCH (b:CodeNode {analysis_id: $analysis_id, id: row.target}) "
        "MERGE (a)-[r:IMPORTS]->(b) SET r.count = row.count"
    ),
}

_COUNT_NODES: dict[str, LiteralString] = {
    NODE_FILE: "MATCH (n:File {analysis_id: $analysis_id}) RETURN count(n) AS total",
    NODE_SYMBOL: "MATCH (n:Symbol {analysis_id: $analysis_id}) RETURN count(n) AS total",
}
_COUNT_EDGES: dict[str, LiteralString] = {
    REL_CONTAINS: (
        "MATCH (:CodeNode {analysis_id: $analysis_id})-[r:CONTAINS]->() RETURN count(r) AS total"
    ),
    REL_IMPORTS: (
        "MATCH (:CodeNode {analysis_id: $analysis_id})-[r:IMPORTS]->() RETURN count(r) AS total"
    ),
}
_COUNT_CROSSING: LiteralString = (
    "MATCH (:CodeNode {analysis_id: $analysis_id})-[r]-(b) "
    "WHERE b.analysis_id IS NULL OR b.analysis_id <> $analysis_id RETURN count(r) AS total"
)
_MATCHING: LiteralString = (
    "UNWIND $rows AS row "
    "MATCH (a:CodeNode {analysis_id: $analysis_id, id: row.source})-[r]->"
    "(b:CodeNode {analysis_id: $analysis_id, id: row.target}) "
    "WHERE type(r) = row.type AND r.count = row.count RETURN count(r) AS total"
)

_WRITE_MARKER: LiteralString = (
    "MERGE (p:Projection {analysis_id: $analysis_id}) "
    "SET p.version = $version, p.nodes = $nodes, p.edges = $edges"
)
_MARKED: LiteralString = (
    "MATCH (p:Projection) WHERE p.analysis_id IN $ids AND p.version = $version "
    "RETURN p.analysis_id AS id"
)

# (direction, relationship types) to the query. Imports sort before containment so that a limit
# keeps the relationships between files rather than a file's own list of declarations.
_NEIGHBOURS: dict[tuple[str, tuple[str, ...]], LiteralString] = {
    (DIRECTION_OUT, (REL_CONTAINS,)): (
        "MATCH (a:CodeNode) WHERE a.analysis_id = $analysis_id AND a.id IN $ids "
        "MATCH (a)-[r:CONTAINS]->(b:CodeNode) WHERE b.analysis_id = $analysis_id "
        "RETURN a.id AS source, b.id AS target, type(r) AS type, r.count AS count "
        "ORDER BY type DESC, source, target LIMIT $limit"
    ),
    (DIRECTION_OUT, (REL_IMPORTS,)): (
        "MATCH (a:CodeNode) WHERE a.analysis_id = $analysis_id AND a.id IN $ids "
        "MATCH (a)-[r:IMPORTS]->(b:CodeNode) WHERE b.analysis_id = $analysis_id "
        "RETURN a.id AS source, b.id AS target, type(r) AS type, r.count AS count "
        "ORDER BY type DESC, source, target LIMIT $limit"
    ),
    (DIRECTION_OUT, (REL_CONTAINS, REL_IMPORTS)): (
        "MATCH (a:CodeNode) WHERE a.analysis_id = $analysis_id AND a.id IN $ids "
        "MATCH (a)-[r:CONTAINS|IMPORTS]->(b:CodeNode) WHERE b.analysis_id = $analysis_id "
        "RETURN a.id AS source, b.id AS target, type(r) AS type, r.count AS count "
        "ORDER BY type DESC, source, target LIMIT $limit"
    ),
    (DIRECTION_IN, (REL_CONTAINS,)): (
        "MATCH (a:CodeNode) WHERE a.analysis_id = $analysis_id AND a.id IN $ids "
        "MATCH (a)<-[r:CONTAINS]-(b:CodeNode) WHERE b.analysis_id = $analysis_id "
        "RETURN b.id AS source, a.id AS target, type(r) AS type, r.count AS count "
        "ORDER BY type DESC, source, target LIMIT $limit"
    ),
    (DIRECTION_IN, (REL_IMPORTS,)): (
        "MATCH (a:CodeNode) WHERE a.analysis_id = $analysis_id AND a.id IN $ids "
        "MATCH (a)<-[r:IMPORTS]-(b:CodeNode) WHERE b.analysis_id = $analysis_id "
        "RETURN b.id AS source, a.id AS target, type(r) AS type, r.count AS count "
        "ORDER BY type DESC, source, target LIMIT $limit"
    ),
    (DIRECTION_IN, (REL_CONTAINS, REL_IMPORTS)): (
        "MATCH (a:CodeNode) WHERE a.analysis_id = $analysis_id AND a.id IN $ids "
        "MATCH (a)<-[r:CONTAINS|IMPORTS]-(b:CodeNode) WHERE b.analysis_id = $analysis_id "
        "RETURN b.id AS source, a.id AS target, type(r) AS type, r.count AS count "
        "ORDER BY type DESC, source, target LIMIT $limit"
    ),
}
_MOST_CONNECTED: LiteralString = (
    "MATCH (f:File {analysis_id: $analysis_id}) "
    "OPTIONAL MATCH (f)-[r:IMPORTS]-() "
    "WITH f, count(r) AS degree "
    "RETURN f.id AS id, degree ORDER BY degree DESC, id LIMIT $limit"
)
_IMPORTS_BETWEEN: LiteralString = (
    "MATCH (a:CodeNode) WHERE a.analysis_id = $analysis_id AND a.id IN $ids "
    "MATCH (a)-[r:IMPORTS]->(b:CodeNode) WHERE b.analysis_id = $analysis_id AND b.id IN $ids "
    "RETURN a.id AS source, b.id AS target, type(r) AS type, r.count AS count "
    "ORDER BY source, target LIMIT $limit"
)


@contextmanager
def _translated() -> Iterator[None]:
    """The driver's failures, as ours. Only the class and Neo4j's code are logged: messages can
    name hosts."""
    try:
        yield
    except (DriverError, AuthError, TransientError) as error:
        logger.warning("graph database unavailable", extra={"error": type(error).__name__})
        raise GraphUnavailableError from error
    except Neo4jError as error:
        logger.error(
            "graph query failed", extra={"error": type(error).__name__, "neo4j_code": error.code}
        )
        raise GraphStoreError from error


class Neo4jGraphStore:
    def __init__(
        self, uri: str, user: str, password: str, *, query_timeout_seconds: float = 5.0
    ) -> None:
        self._timeout = query_timeout_seconds
        # Nothing connects here; the first use does.
        self._driver = GraphDatabase.driver(
            uri,
            auth=(user, password),
            connection_timeout=5.0,
            connection_acquisition_timeout=10.0,
            max_transaction_retry_time=5.0,
            notifications_min_severity="OFF",
        )

    def close(self) -> None:
        self._driver.close()

    def ping(self) -> None:
        with _translated():
            self._driver.verify_connectivity()

    def ensure_schema(self) -> None:
        with _translated(), self._driver.session() as session:
            for statement in _SCHEMA:
                session.run(statement).consume()

    def schema_ready(self) -> bool:
        names = {row["name"] for row in self._read(_SHOW_CONSTRAINTS)}
        return set(_CONSTRAINTS) <= names

    def remove_batch(self, run_id: UUID, limit: int) -> int:
        def work(tx: ManagedTransaction) -> int:
            tx.run(_REMOVE_MARKER, analysis_id=str(run_id)).consume()
            record = tx.run(_REMOVE_NODES, analysis_id=str(run_id), limit=limit).single()
            return 0 if record is None else int(record["total"])

        return self._write(work)

    def write_nodes(self, run_id: UUID, label: str, nodes: Sequence[GraphNode]) -> None:
        rows = [{"id": node.id, "kind": node.kind} for node in nodes]
        self._apply(_WRITE_NODES[label], analysis_id=str(run_id), rows=rows)

    def write_edges(self, run_id: UUID, relationship: str, edges: Sequence[GraphEdge]) -> None:
        rows = [{"source": e.source, "target": e.target, "count": e.count} for e in edges]
        self._apply(_WRITE_EDGES[relationship], analysis_id=str(run_id), rows=rows)

    def counts(self, run_id: UUID) -> GraphCounts:
        analysis_id = str(run_id)
        return GraphCounts(
            nodes={
                label: self._total(query, analysis_id=analysis_id)
                for label, query in _COUNT_NODES.items()
            },
            edges={
                kind: self._total(query, analysis_id=analysis_id)
                for kind, query in _COUNT_EDGES.items()
            },
            crossing=self._total(_COUNT_CROSSING, analysis_id=analysis_id),
        )

    def matching_edges(self, run_id: UUID, edges: Sequence[GraphEdge]) -> int:
        rows = [
            {"source": e.source, "target": e.target, "type": e.type, "count": e.count}
            for e in edges
        ]
        return self._total(_MATCHING, analysis_id=str(run_id), rows=rows)

    def write_marker(self, run_id: UUID, *, version: int, nodes: int, edges: int) -> None:
        self._apply(
            _WRITE_MARKER, analysis_id=str(run_id), version=version, nodes=nodes, edges=edges
        )

    def marked(self, run_ids: Sequence[UUID], *, version: int) -> set[UUID]:
        ids = [str(run_id) for run_id in run_ids]
        return {UUID(row["id"]) for row in self._read(_MARKED, ids=ids, version=version)}

    def neighbours(
        self,
        run_id: UUID,
        node_ids: Sequence[str],
        *,
        direction: str,
        types: Sequence[str],
        limit: int,
    ) -> list[GraphEdge]:
        query = _NEIGHBOURS[direction, tuple(sorted(set(types)))]
        rows = self._read(query, analysis_id=str(run_id), ids=list(node_ids), limit=limit)
        return [_edge(row) for row in rows]

    def most_connected_files(self, run_id: UUID, limit: int) -> list[tuple[str, int]]:
        rows = self._read(_MOST_CONNECTED, analysis_id=str(run_id), limit=limit)
        return [(row["id"], int(row["degree"])) for row in rows]

    def imports_between(self, run_id: UUID, node_ids: Sequence[str], limit: int) -> list[GraphEdge]:
        rows = self._read(
            _IMPORTS_BETWEEN, analysis_id=str(run_id), ids=list(node_ids), limit=limit
        )
        return [_edge(row) for row in rows]

    # --- the three ways a query runs -------------------------------------------------------

    def _read(self, query: LiteralString, **parameters: Any) -> list[dict[str, Any]]:
        """One attempt, with a server-side time limit: a reader is waiting."""
        with _translated(), self._driver.session() as session:
            result = session.run(Query(query, timeout=self._timeout), parameters)
            return [record.data() for record in result]

    def _total(self, query: LiteralString, **parameters: Any) -> int:
        def work(tx: ManagedTransaction) -> int:
            record = tx.run(query, parameters).single()
            return 0 if record is None else int(record["total"])

        with _translated(), self._driver.session() as session:
            return session.execute_read(unit_of_work(timeout=WRITE_TIMEOUT_SECONDS)(work))

    def _write(self, work: Callable[[ManagedTransaction], int]) -> int:
        with _translated(), self._driver.session() as session:
            return session.execute_write(unit_of_work(timeout=WRITE_TIMEOUT_SECONDS)(work))

    def _apply(self, query: LiteralString, **parameters: Any) -> None:
        def work(tx: ManagedTransaction) -> int:
            tx.run(query, parameters).consume()
            return 0

        self._write(work)


def _edge(row: dict[str, Any]) -> GraphEdge:
    return GraphEdge(row["source"], row["target"], row["type"], int(row["count"] or 1))
