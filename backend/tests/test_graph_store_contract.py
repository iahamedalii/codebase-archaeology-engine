"""What every graph store must do, checked against the double and against a real Neo4j.

The second half of each parametrised test is skipped without ``CAE_TEST_NEO4J_URI``.
"""

from collections.abc import Iterator
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.analysis.graph import GraphEdge, GraphNode
from app.application.graph_store import GraphUnavailableError, remove_run
from app.integrations.neo4j_graph import Neo4jGraphStore
from graph_support import UNREACHABLE_NEO4J, holds_nothing

FILE_A, FILE_B, FILE_C, SYMBOL = "a", "b", "c", "s"


def _fill(store: Any, run_id: UUID) -> None:
    files = [GraphNode(n, "File", "file") for n in (FILE_A, FILE_B, FILE_C)]
    store.write_nodes(run_id, "File", files)
    store.write_nodes(run_id, "Symbol", [GraphNode(SYMBOL, "Symbol", "class")])
    store.write_edges(run_id, "CONTAINS", [GraphEdge(FILE_A, SYMBOL, "CONTAINS")])
    store.write_edges(
        run_id,
        "IMPORTS",
        [GraphEdge(FILE_A, FILE_B, "IMPORTS", 2), GraphEdge(FILE_C, FILE_B, "IMPORTS", 1)],
    )
    store.write_marker(run_id, version=1, nodes=4, edges=3)


@pytest.fixture
def runs(graph_store: Any) -> Iterator[tuple[UUID, UUID]]:
    first, second = uuid4(), uuid4()
    yield first, second
    for run_id in (first, second):
        remove_run(graph_store, run_id)


def test_writing_twice_does_not_duplicate_anything(
    graph_store: Any, runs: tuple[UUID, UUID]
) -> None:
    run_id, _ = runs
    _fill(graph_store, run_id)
    _fill(graph_store, run_id)

    counts = graph_store.counts(run_id)
    assert counts.nodes == {"File": 3, "Symbol": 1}
    assert counts.edges == {"CONTAINS": 1, "IMPORTS": 2}
    assert counts.crossing == 0


def test_the_marker_and_matching_edges(graph_store: Any, runs: tuple[UUID, UUID]) -> None:
    run_id, other = runs
    _fill(graph_store, run_id)

    assert graph_store.marked([run_id, other], version=1) == {run_id}
    assert graph_store.marked([run_id], version=2) == set()
    present = [GraphEdge(FILE_A, FILE_B, "IMPORTS", 2), GraphEdge(FILE_A, SYMBOL, "CONTAINS")]
    assert graph_store.matching_edges(run_id, present) == 2
    wrong = [GraphEdge(FILE_B, FILE_A, "IMPORTS", 2), GraphEdge(FILE_A, FILE_B, "IMPORTS", 1)]
    assert graph_store.matching_edges(run_id, wrong) == 0


def test_neighbours_by_direction_and_type_with_imports_first(
    graph_store: Any, runs: tuple[UUID, UUID]
) -> None:
    run_id, _ = runs
    _fill(graph_store, run_id)

    def ask(node: str, direction: str, types: tuple[str, ...], limit: int = 10) -> Any:
        found = graph_store.neighbours(
            run_id, [node], direction=direction, types=types, limit=limit
        )
        return [(e.source, e.target, e.type, e.count) for e in found]

    both = ("CONTAINS", "IMPORTS")
    assert ask(FILE_A, "out", both) == [
        (FILE_A, FILE_B, "IMPORTS", 2),
        (FILE_A, SYMBOL, "CONTAINS", 1),
    ]
    assert ask(FILE_A, "out", both, limit=1) == [(FILE_A, FILE_B, "IMPORTS", 2)]
    assert ask(FILE_B, "in", ("IMPORTS",)) == [
        (FILE_A, FILE_B, "IMPORTS", 2),
        (FILE_C, FILE_B, "IMPORTS", 1),
    ]
    assert ask(SYMBOL, "in", ("CONTAINS",)) == [(FILE_A, SYMBOL, "CONTAINS", 1)]
    assert ask(FILE_B, "out", both) == []


def test_the_most_connected_files_and_the_imports_between_some(
    graph_store: Any, runs: tuple[UUID, UUID]
) -> None:
    run_id, _ = runs
    _fill(graph_store, run_id)

    assert graph_store.most_connected_files(run_id, 2) == [(FILE_B, 2), (FILE_A, 1)]
    between = graph_store.imports_between(run_id, [FILE_A, FILE_B], 10)
    assert [(e.source, e.target) for e in between] == [(FILE_A, FILE_B)]


def test_runs_with_the_same_ids_stay_apart_and_removal_takes_only_one(
    graph_store: Any, runs: tuple[UUID, UUID]
) -> None:
    first, second = runs
    _fill(graph_store, first)
    _fill(graph_store, second)

    remove_run(graph_store, first, batch=1)  # several bounded transactions
    remove_run(graph_store, first)  # and again: nothing left, no error

    assert holds_nothing(graph_store, first)
    assert graph_store.counts(second).nodes == {"File": 3, "Symbol": 1}
    assert graph_store.marked([second], version=1) == {second}
    assert graph_store.counts(second).edges == {"CONTAINS": 1, "IMPORTS": 2}


def test_the_real_schema_is_present_once_set_up(neo4j_store: Neo4jGraphStore) -> None:
    neo4j_store.ensure_schema()  # safe to repeat

    assert neo4j_store.schema_ready()


def test_an_unreachable_database_is_reported_as_unavailable() -> None:
    """The real adapter, against a port nothing listens on: no server needed."""
    store = Neo4jGraphStore(UNREACHABLE_NEO4J, "neo4j", "not-a-real-password")
    try:
        for call in (
            store.ping,
            store.schema_ready,
            lambda: store.counts(uuid4()),
            lambda: store.remove_batch(uuid4(), 10),
            lambda: store.marked([uuid4()], version=1),
        ):
            with pytest.raises(GraphUnavailableError):
                call()
    finally:
        store.close()
