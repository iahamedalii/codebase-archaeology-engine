"""The graph worked out from stored rows: what becomes a node and an edge, and the limits."""

from uuid import uuid4

import pytest

from app.analysis.graph import (
    NODE_FILE,
    NODE_SYMBOL,
    REL_CONTAINS,
    REL_IMPORTS,
    GraphEdge,
    GraphTooLargeError,
    build_graph,
)

A, B, LEFT_OUT, IMPORTED_BUT_LEFT_OUT = (uuid4() for _ in range(4))
CLASS, METHOD = uuid4(), uuid4()


def _build(**limits: int):  # type: ignore[no-untyped-def]
    return build_graph(
        [(A, False), (B, False), (LEFT_OUT, True), (IMPORTED_BUT_LEFT_OUT, True)],
        [(CLASS, A, None, "class"), (METHOD, A, CLASS, "method")],
        [(A, B), (A, B), (B, IMPORTED_BUT_LEFT_OUT)],
        max_nodes=limits.get("max_nodes", 100),
        max_edges=limits.get("max_edges", 100),
    )


def test_files_and_declarations_become_nodes_and_a_left_out_file_only_if_imported() -> None:
    built = _build()

    files = {node.id for node in built.nodes_labelled(NODE_FILE)}
    assert files == {str(A), str(B), str(IMPORTED_BUT_LEFT_OUT)}
    assert [(n.id, n.kind) for n in built.nodes_labelled(NODE_SYMBOL)] == [
        (str(CLASS), "class"),
        (str(METHOD), "method"),
    ]


def test_containment_follows_the_parent_and_repeated_imports_are_one_counted_edge() -> None:
    built = _build()

    assert built.edges_of(REL_CONTAINS) == (
        GraphEdge(str(A), str(CLASS), REL_CONTAINS),
        GraphEdge(str(CLASS), str(METHOD), REL_CONTAINS),
    )
    assert set(built.edges_of(REL_IMPORTS)) == {
        GraphEdge(str(A), str(B), REL_IMPORTS, 2),
        GraphEdge(str(B), str(IMPORTED_BUT_LEFT_OUT), REL_IMPORTS, 1),
    }


@pytest.mark.parametrize("limits", [{"max_nodes": 4}, {"max_edges": 3}])
def test_a_graph_over_either_limit_is_refused(limits: dict[str, int]) -> None:
    with pytest.raises(GraphTooLargeError):
        _build(**limits)
