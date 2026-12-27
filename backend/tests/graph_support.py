"""Graph test doubles and a completed run to project.

``MemoryGraphStore`` behaves like the Neo4j adapter and is held to it by
``test_graph_store_contract.py``, which runs the same checks against both. It lets the job,
sweeper, deletion and API tests run where there is no Neo4j; where ``CAE_TEST_NEO4J_URI`` is set
they run against the real one as well.
"""

from collections.abc import Sequence
from typing import Any
from uuid import UUID, uuid5

from app.analysis.graph import NODE_LABELS, RELATIONSHIP_TYPES, GraphEdge, GraphNode
from app.application.graph_store import GraphCounts, GraphUnavailableError
from app.application.job_lifecycle import JobLifecycle
from app.application.parsing import AnalysisRows
from conftest import run_sql

# Nothing listens on port 1: a graph database that is configured but unreachable.
UNREACHABLE_NEO4J = "bolt://127.0.0.1:1"


class MemoryGraphStore:
    def __init__(self) -> None:
        self.nodes: dict[UUID, dict[str, GraphNode]] = {}
        self.edges: dict[UUID, dict[tuple[str, str, str], int]] = {}
        self.markers: dict[UUID, int] = {}
        self.available = True
        self.has_schema = True

    def _check(self) -> None:
        if not self.available:
            raise GraphUnavailableError

    def ping(self) -> None:
        self._check()

    def schema_ready(self) -> bool:
        self._check()
        return self.has_schema

    def ensure_schema(self) -> None:
        self._check()
        self.has_schema = True

    def close(self) -> None:
        pass

    def remove_batch(self, run_id: UUID, limit: int) -> int:
        self._check()
        self.markers.pop(run_id, None)
        nodes = self.nodes.get(run_id, {})
        gone = set(list(nodes)[:limit])
        for identifier in gone:
            del nodes[identifier]
        edges = self.edges.get(run_id, {})
        for key in [k for k in edges if k[0] in gone or k[1] in gone]:
            del edges[key]
        return len(gone)

    def write_nodes(self, run_id: UUID, label: str, nodes: Sequence[GraphNode]) -> None:
        self._check()
        assert label in NODE_LABELS
        self.nodes.setdefault(run_id, {}).update({node.id: node for node in nodes})

    def write_edges(self, run_id: UUID, relationship: str, edges: Sequence[GraphEdge]) -> None:
        self._check()
        assert relationship in RELATIONSHIP_TYPES
        nodes = self.nodes.get(run_id, {})
        for edge in edges:
            if edge.source in nodes and edge.target in nodes:  # MATCH both, as Cypher does
                key = (edge.source, edge.target, relationship)
                self.edges.setdefault(run_id, {})[key] = edge.count

    def counts(self, run_id: UUID) -> GraphCounts:
        self._check()
        nodes = self.nodes.get(run_id, {}).values()
        edges = self.edges.get(run_id, {})
        return GraphCounts(
            nodes={label: sum(n.label == label for n in nodes) for label in NODE_LABELS},
            edges={kind: sum(k[2] == kind for k in edges) for kind in RELATIONSHIP_TYPES},
            crossing=0,
        )

    def matching_edges(self, run_id: UUID, edges: Sequence[GraphEdge]) -> int:
        self._check()
        stored = self.edges.get(run_id, {})
        return sum(stored.get((e.source, e.target, e.type)) == e.count for e in edges)

    def write_marker(self, run_id: UUID, *, version: int, nodes: int, edges: int) -> None:
        self._check()
        self.markers[run_id] = version

    def marked(self, run_ids: Sequence[UUID], *, version: int) -> set[UUID]:
        self._check()
        return {run_id for run_id in run_ids if self.markers.get(run_id) == version}

    def neighbours(
        self,
        run_id: UUID,
        node_ids: Sequence[str],
        *,
        direction: str,
        types: Sequence[str],
        limit: int,
    ) -> list[GraphEdge]:
        self._check()
        end = 0 if direction == "out" else 1
        wanted = set(node_ids)
        found = [
            GraphEdge(source, target, kind, count)
            for (source, target, kind), count in self.edges.get(run_id, {}).items()
            if kind in types and (source, target)[end] in wanted
        ]
        found.sort(key=lambda e: (e.type != "IMPORTS", e.source, e.target))
        return found[:limit]

    def most_connected_files(self, run_id: UUID, limit: int) -> list[tuple[str, int]]:
        self._check()
        imports = [k for k in self.edges.get(run_id, {}) if k[2] == "IMPORTS"]
        ranked = [
            (node.id, sum(node.id in (source, target) for source, target, _ in imports))
            for node in self.nodes.get(run_id, {}).values()
            if node.label == "File"
        ]
        ranked.sort(key=lambda item: (-item[1], item[0]))
        return ranked[:limit]

    def imports_between(self, run_id: UUID, node_ids: Sequence[str], limit: int) -> list[GraphEdge]:
        self._check()
        wanted = set(node_ids)
        found = [
            GraphEdge(source, target, kind, count)
            for (source, target, kind), count in self.edges.get(run_id, {}).items()
            if kind == "IMPORTS" and source in wanted and target in wanted
        ]
        found.sort(key=lambda e: (e.source, e.target))
        return found[:limit]

    def is_empty(self, run_id: UUID) -> bool:
        return not self.nodes.get(run_id) and run_id not in self.markers


def holds_nothing(store: Any, run_id: UUID) -> bool:
    """Works for both stores: no node and no marker of the run is left."""
    counts = store.counts(run_id)
    present = any(store.marked([run_id], version=1))
    return not any(counts.nodes.values()) and not any(counts.edges.values()) and not present


# --- a completed run with something in it ---------------------------------------------------------

FILES = ("src/app.py", "src/db.py", "src/util.py", "docs/vendor.min.js")
# (from, to, resolution): app imports util twice; two imports name no file of the run.
IMPORTS: tuple[tuple[str, str | None, str], ...] = (
    ("src/app.py", "src/util.py", "internal"),
    ("src/app.py", "src/util.py", "internal"),
    ("src/app.py", "src/db.py", "internal"),
    ("src/util.py", "src/db.py", "internal"),
    ("src/app.py", None, "external"),
    ("src/db.py", None, "unresolved"),
)
# (name, file, kind, parent)
SYMBOLS: tuple[tuple[str, str, str, str | None], ...] = (
    ("App", "src/app.py", "class", None),
    ("run", "src/app.py", "method", "App"),
    ("helper", "src/util.py", "function", None),
)
# 3 analysed files (the excluded one is imported by nothing) and 3 symbols.
EXPECTED_NODES = 6
# 3 CONTAINS and 3 IMPORTS (app->util once).
EXPECTED_EDGES = 6
SUCCESS_COMMIT = "a" * 40


def rows(run_id: UUID) -> tuple[list[dict[str, Any]], AnalysisRows]:
    files = [
        {
            "path": path,
            "kind": "file",
            "size_bytes": 10,
            "language": "python" if path.endswith(".py") else "javascript",
            "exclusion_reason": "minified" if path.endswith(".min.js") else None,
        }
        for path in FILES
    ]
    ids = {name: uuid5(run_id, f"symbol {name}") for name, *_ in SYMBOLS}
    symbols: list[dict[str, Any]] = [
        {
            "id": ids[name],
            "path": path,
            "parent_id": None if parent is None else ids[parent],
            "ordinal": ordinal,
            "kind": kind,
            "name": name,
            "qualified_name": name if parent is None else f"{parent}.{name}",
            "signature": name,
            "bases": [],
            "annotations": [],
            "start_line": ordinal + 1,
            "end_line": ordinal + 1,
        }
        for ordinal, (name, path, kind, parent) in enumerate(SYMBOLS)
    ]
    imports: list[dict[str, Any]] = [
        {
            "id": uuid5(run_id, f"import {ordinal}"),
            "path": source,
            "ordinal": ordinal,
            "line": ordinal + 1,
            "kind": "import",
            "specifier": target or "something",
            "names": [],
            "resolution": resolution,
            "target_path": target,
        }
        for ordinal, (source, target, resolution) in enumerate(IMPORTS)
    ]
    analysis = AnalysisRows(
        files={},
        symbols=symbols,
        imports=imports,
        snippets=[],
        coverage={},
        max_user_snippet_bytes=1_000_000,
    )
    return files, analysis


def complete_analysis(lifecycle: JobLifecycle, job_id: UUID) -> UUID:
    """Do what the analysis job does, without a repository. Returns the run id."""
    claim = lifecycle.claim(job_id, "test-worker")
    assert claim is not None
    lifecycle.record_commit(claim, SUCCESS_COMMIT)
    files, analysis = rows(claim.run_id)
    lifecycle.record_inventory(claim, files, {}, analysis=analysis)
    lifecycle.succeed(claim)
    return claim.run_id


def graph_jobs(url: str, run_id: UUID) -> list[tuple[UUID, str]]:
    found = run_sql(
        url,
        "select id, state from app.jobs where run_id = :run and kind = 'graph_repair' "
        "order by created_at",
        run=run_id,
    )
    return [(row[0], str(row[1])) for row in found]  # type: ignore[misc]


def projection(url: str, run_id: UUID) -> dict[str, object]:
    ((status, error, nodes, edges, repairs),) = run_sql(
        url,
        "select status, error_code, node_count, edge_count, auto_repairs "
        "from app.graph_projections where run_id = :run",
        run=run_id,
    )
    return {"status": status, "error": error, "nodes": nodes, "edges": edges, "repairs": repairs}
