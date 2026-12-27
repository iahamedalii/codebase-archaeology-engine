"""The graph of one run, worked out from its stored rows (ADR-0019, Doc 04 s4).

Pure: no database and no driver. The graph holds identifiers and kinds only. Names, paths and
source stay in PostgreSQL, which also means the graph can always be rebuilt from it.

Two relationships exist, because they are the two the engine actually extracts:

* ``CONTAINS``: a file to its top-level declarations, and a declaration to those inside it.
* ``IMPORTS``: a file to a file of the same run, once per pair, with the number of statements.

There are no calls (KI-48), and imports that name no file of the run (external, unresolved,
package wildcards) have no edge: the API reports how many were left out.
"""

from collections.abc import Iterable
from dataclasses import dataclass
from uuid import UUID

# Bumped when the graph's shape changes, so that runs projected with an older one are redone.
PROJECTION_VERSION = 1

NODE_FILE = "File"
NODE_SYMBOL = "Symbol"
NODE_LABELS = (NODE_FILE, NODE_SYMBOL)
KIND_FILE = "file"

REL_CONTAINS = "CONTAINS"
REL_IMPORTS = "IMPORTS"
RELATIONSHIP_TYPES = (REL_CONTAINS, REL_IMPORTS)


@dataclass(frozen=True)
class GraphNode:
    id: str
    label: str
    kind: str


@dataclass(frozen=True)
class GraphEdge:
    source: str
    target: str
    type: str
    count: int = 1


@dataclass(frozen=True)
class RunGraph:
    nodes: tuple[GraphNode, ...]
    edges: tuple[GraphEdge, ...]

    def nodes_labelled(self, label: str) -> tuple[GraphNode, ...]:
        return tuple(node for node in self.nodes if node.label == label)

    def edges_of(self, relationship: str) -> tuple[GraphEdge, ...]:
        return tuple(edge for edge in self.edges if edge.type == relationship)


class GraphTooLargeError(Exception):
    """The run has more nodes or relationships than one projection may hold."""


def build_graph(
    files: Iterable[tuple[UUID, bool]],
    symbols: Iterable[tuple[UUID, UUID, UUID | None, str]],
    imports: Iterable[tuple[UUID, UUID]],
    *,
    max_nodes: int,
    max_edges: int,
) -> RunGraph:
    """``files`` are (id, left out of analysis), ``symbols`` (id, file, parent, kind) and
    ``imports`` (from file, to file). A file that was left out is a node only if something imports
    it, so that no edge is silently dropped.
    """
    imported: dict[tuple[str, str], int] = {}
    for source, target in imports:
        pair = (str(source), str(target))
        imported[pair] = imported.get(pair, 0) + 1
    wanted = {identifier for pair in imported for identifier in pair}

    nodes: list[GraphNode] = [
        GraphNode(str(file_id), NODE_FILE, KIND_FILE)
        for file_id, left_out in files
        if not left_out or str(file_id) in wanted
    ]
    known = {node.id for node in nodes}

    symbol_rows = list(symbols)
    for symbol_id, _file_id, _parent_id, kind in symbol_rows:
        nodes.append(GraphNode(str(symbol_id), NODE_SYMBOL, kind))
        known.add(str(symbol_id))
    if len(nodes) > max_nodes:
        raise GraphTooLargeError

    edges: list[GraphEdge] = []
    for symbol_id, file_id, parent_id, _kind in symbol_rows:
        holder = str(parent_id if parent_id is not None else file_id)
        if holder in known:
            edges.append(GraphEdge(holder, str(symbol_id), REL_CONTAINS))
    edges.extend(
        GraphEdge(source, target, REL_IMPORTS, count)
        for (source, target), count in sorted(imported.items())
        if source in known and target in known
    )
    if len(edges) > max_edges:
        raise GraphTooLargeError
    return RunGraph(tuple(nodes), tuple(edges))
