"""The Phase 8 gate (Doc 06 s11): projection validates, a retry does not duplicate, a graph
failure keeps the stored results, the graph can be rebuilt, and deleting a run removes it.

Real PostgreSQL and the real job machinery throughout. ``graph_store`` runs each test against the
in-memory double and, where configured, a real Neo4j.
"""

import random
from collections.abc import Iterator
from dataclasses import replace
from datetime import timedelta
from typing import Any
from uuid import UUID

import pytest

from app.application.accounts import Account
from app.application.admission import Admission, AdmissionPolicy
from app.application.analyses import AnalysisService, RepositoryRef
from app.application.cleanup_executor import CleanupExecutor
from app.application.graph_maintenance import (
    GraphRunCleaner,
    GraphSweeper,
    SkippedGraphCleaner,
    SweepPolicy,
)
from app.application.graph_projection import GraphProjectionHandler
from app.application.graph_store import remove_run
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import HandlerRegistry, JobRunner, RunOutcome
from app.application.jobs import JobService
from app.application.results import ResultService
from app.integrations.neo4j_graph import Neo4jGraphStore
from conftest import (
    Services,
    create_account,
    job_policy,
    job_row,
    queue_job,
    refunds,
    run_sql,
    run_status,
)
from graph_support import (
    EXPECTED_EDGES,
    EXPECTED_NODES,
    UNREACHABLE_NEO4J,
    complete_analysis,
    graph_jobs,
    holds_nothing,
    projection,
)


class _Failing:
    """A store that fails one operation a number of times, then behaves."""

    def __init__(self, inner: Any, operation: str, times: int = 1) -> None:
        self._inner = inner
        self._operation = operation
        self._times = times

    def __getattr__(self, name: str) -> Any:
        real = getattr(self._inner, name)
        if name != self._operation:
            return real

        def call(*args: Any, **kwargs: Any) -> Any:
            if self._times > 0:
                self._times -= 1
                from app.application.graph_store import GraphUnavailableError

                raise GraphUnavailableError
            return real(*args, **kwargs)

        return call


@pytest.fixture
def graphing(services: Services) -> JobLifecycle:
    """The lifecycle of a worker that has a graph database."""
    return JobLifecycle(
        services.database,
        services.quota,
        job_policy(),
        rng=random.Random(7),  # noqa: S311
        project_graphs=True,
    )


@pytest.fixture
def made(graph_store: Any) -> Iterator[list[UUID]]:
    """Run ids whose graphs are removed afterwards (the real database outlives the test)."""
    ids: list[UUID] = []
    yield ids
    for run_id in ids:
        remove_run(graph_store, run_id)


def _analysed(
    services: Services, lifecycle: JobLifecycle, made: list[UUID], name: str = "widgets"
) -> tuple[Account, UUID]:
    account = create_account(services.url)
    job_id, _ = queue_job(services, account, name)
    run_id = complete_analysis(lifecycle, job_id)
    made.append(run_id)
    return account, run_id


def _work(
    services: Services,
    lifecycle: JobLifecycle,
    store: Any,
    run_id: UUID,
    **limits: int,
) -> RunOutcome:
    """Run the run's newest graph job, without waiting out any retry delay."""
    job_id = graph_jobs(services.url, run_id)[-1][0]
    run_sql(services.url, "update app.jobs set not_before = null where id = :id", id=job_id)
    handler = GraphProjectionHandler(
        services.database,
        store,
        max_nodes=limits.get("max_nodes", 1_000),
        max_edges=limits.get("max_edges", 1_000),
        batch=2,  # several batches even for this small run
    )
    registry = HandlerRegistry({"graph_repair": handler})
    return JobRunner(lifecycle, registry, job_policy(), worker_id="w").run(job_id)


def _sweeper(services: Services, store: Any, **overrides: Any) -> GraphSweeper:
    policy = SweepPolicy(
        max_repairs=3,
        job_max_attempts=3,
        repair_cooldown=timedelta(0),
        recheck_after=timedelta(0),
        batch=20,
    )
    return GraphSweeper(services.database, store, replace(policy, **overrides))


def _executor(services: Services, graph_cleaner: Any) -> CleanupExecutor:
    return CleanupExecutor(services.database, {"neo4j": graph_cleaner})


def _graph_step(url: str) -> tuple[str, int, str | None]:
    ((status, attempts, code),) = run_sql(
        url,
        "select status, attempts, last_error_code from app.cleanup_steps where store = 'neo4j'",
    )
    return str(status), int(str(attempts)), None if code is None else str(code)


def test_a_finished_analysis_is_complete_at_once_and_queues_its_graph(
    services: Services, graphing: JobLifecycle, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, graphing, made)

    assert run_status(services.url, run_id) == "core_completed"
    assert [state for _, state in graph_jobs(services.url, run_id)] == ["queued"]
    assert projection(services.url, run_id)["status"] == "pending"


def test_without_a_graph_database_nothing_is_queued(
    services: Services, lifecycle: JobLifecycle, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, lifecycle, made)

    assert run_status(services.url, run_id) == "core_completed"
    assert graph_jobs(services.url, run_id) == []


def test_the_projection_validates_and_records_its_counts(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, graphing, made)

    assert _work(services, graphing, graph_store, run_id) is RunOutcome.COMPLETED

    assert projection(services.url, run_id) == {
        "status": "validated",
        "error": None,
        "nodes": EXPECTED_NODES,
        "edges": EXPECTED_EDGES,
        "repairs": 0,
    }
    assert graph_store.marked([run_id], version=1) == {run_id}


def test_building_again_and_retrying_a_half_written_graph_never_duplicate(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, graphing, made)
    failing = _Failing(graph_store, "write_edges")

    assert _work(services, graphing, failing, run_id) is RunOutcome.FAILED  # queued again
    half = projection(services.url, run_id)
    assert half["status"] == "pending" and half["error"] == "GRAPH_UNAVAILABLE"
    assert graph_store.marked([run_id], version=1) == set()  # not passed off as whole

    assert _work(services, graphing, failing, run_id) is RunOutcome.COMPLETED
    counts = graph_store.counts(run_id)
    assert sum(counts.nodes.values()) == EXPECTED_NODES
    assert sum(counts.edges.values()) == EXPECTED_EDGES


def test_an_unreachable_graph_leaves_the_results_and_the_quota_alone(
    services: Services, graphing: JobLifecycle, made: list[UUID]
) -> None:
    account, run_id = _analysed(services, graphing, made)
    store = Neo4jGraphStore(UNREACHABLE_NEO4J, "neo4j", "not-a-real-password")
    try:
        for _ in range(3):
            assert _work(services, graphing, store, run_id) is RunOutcome.FAILED
    finally:
        store.close()

    job_id = graph_jobs(services.url, run_id)[-1][0]
    assert job_row(services.url, job_id)["state"] == "failed"
    assert projection(services.url, run_id)["status"] == "failed"
    assert projection(services.url, run_id)["error"] == "GRAPH_UNAVAILABLE"
    assert run_status(services.url, run_id) == "core_completed"
    assert refunds(services.url, run_id) == []
    symbols = ResultService(services.database).list_symbols(account, run_id)
    assert len(symbols.items) == 3


def test_the_sweeper_rebuilds_a_failed_graph_from_postgres_a_limited_number_of_times(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, graphing, made)
    broken = _Failing(graph_store, "schema_ready", times=100)
    sweeper = _sweeper(services, graph_store, max_repairs=2)
    for _ in range(3):
        _work(services, graphing, broken, run_id)

    for repair in (1, 2):
        assert sweeper.sweep() == 1
        assert sweeper.sweep() == 0  # one at a time
        assert projection(services.url, run_id)["repairs"] == repair
        for _ in range(3):
            _work(services, graphing, broken, run_id)
    assert sweeper.sweep() == 0  # given up: a person can still retry

    run_sql(services.url, "update app.graph_projections set auto_repairs = 0")
    assert sweeper.sweep() == 1
    assert _work(services, graphing, graph_store, run_id) is RunOutcome.COMPLETED
    assert projection(services.url, run_id)["status"] == "validated"


def test_the_sweeper_waits_while_the_graph_does_not_answer_or_has_no_schema(
    services: Services, lifecycle: JobLifecycle, made: list[UUID]
) -> None:
    from graph_support import MemoryGraphStore

    _, run_id = _analysed(services, lifecycle, made)
    store = MemoryGraphStore()
    store.available = False
    assert _sweeper(services, store).sweep() == 0
    store.available, store.has_schema = True, False
    assert _sweeper(services, store).sweep() == 0
    assert graph_jobs(services.url, run_id) == []


def test_runs_finished_before_there_was_a_graph_are_projected(
    services: Services,
    lifecycle: JobLifecycle,
    graphing: JobLifecycle,
    graph_store: Any,
    made: list[UUID],
) -> None:
    _, run_id = _analysed(services, lifecycle, made)

    assert _sweeper(services, graph_store).sweep() == 1
    assert _work(services, graphing, graph_store, run_id) is RunOutcome.COMPLETED
    assert projection(services.url, run_id)["nodes"] == EXPECTED_NODES


def test_a_graph_that_disappeared_is_noticed_and_built_again(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, graphing, made)
    _work(services, graphing, graph_store, run_id)
    remove_run(graph_store, run_id)  # what a wiped volume looks like

    assert _sweeper(services, graph_store).sweep() == 1

    assert _work(services, graphing, graph_store, run_id) is RunOutcome.COMPLETED
    assert graph_store.marked([run_id], version=1) == {run_id}


def test_a_graph_over_the_limit_fails_for_good(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, graphing, made)

    assert _work(services, graphing, graph_store, run_id, max_nodes=3) is RunOutcome.FAILED

    assert projection(services.url, run_id)["error"] == "GRAPH_TOO_LARGE"
    assert len(graph_jobs(services.url, run_id)) == 1
    assert _sweeper(services, graph_store).sweep() == 0
    assert run_status(services.url, run_id) == "core_completed"


def test_a_cancelled_graph_job_is_not_queued_again_and_keeps_the_run(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    account, run_id = _analysed(services, graphing, made)
    job_id = graph_jobs(services.url, run_id)[0][0]

    JobService(services.database).request_cancel(account, job_id)
    graphing.settle_orphan_cancellations()

    assert job_row(services.url, job_id)["state"] == "cancelled"
    assert projection(services.url, run_id)["error"] == "GRAPH_CANCELLED"
    assert run_status(services.url, run_id) == "core_completed"
    assert refunds(services.url, run_id) == []
    assert _sweeper(services, graph_store).sweep() == 0


def test_a_graph_job_counts_against_no_limit_and_is_not_the_runs_job(
    services: Services, graphing: JobLifecycle, made: list[UUID]
) -> None:
    account, run_id = _analysed(services, graphing, made)
    limited = AnalysisService(
        services.database,
        services.quota,
        engine_version="test-1",
        admission=Admission(
            AdmissionPolicy(
                max_active_runs_per_user=1,
                max_backlog=1,
                submit_rate_limit=100,
                failure_limit=None,
                failure_window=timedelta(hours=1),
            ),
            None,
        ),
    )

    second = limited.submit(account, RepositoryRef("octo", "gadgets"))  # not refused

    assert second.job_id is not None
    summary = limited.get_run(account, run_id)
    assert summary.job_state == "completed"
    assert (summary.graph_status, summary.availability) == ("pending", "degraded")


def test_deleting_a_run_removes_its_graph(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    account, run_id = _analysed(services, graphing, made)
    _, other = _analysed(services, graphing, made, "gadgets")
    _work(services, graphing, graph_store, run_id)
    _work(services, graphing, graph_store, other)

    services.deletion.delete_run(account, run_id)
    _executor(services, GraphRunCleaner(graph_store)).run_due()

    assert holds_nothing(graph_store, run_id)
    assert graph_store.marked([other], version=1) == {other}
    assert _graph_step(services.url)[0] == "done"


def test_deleting_while_the_graph_job_runs_stops_it_and_waits_for_it(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    account, run_id = _analysed(services, graphing, made)
    job_id = graph_jobs(services.url, run_id)[0][0]
    claim = graphing.claim(job_id, "w")
    assert claim is not None

    services.deletion.delete_run(account, run_id)  # allowed: only analyses block deletion
    cleaners = _executor(services, GraphRunCleaner(graph_store))
    cleaners.run_due()

    assert job_row(services.url, job_id)["state"] == "cancel_requested"
    assert _graph_step(services.url) == ("pending", 0, None)  # it could still write
    assert graphing.heartbeat(claim) is True

    graphing.acknowledge_cancel(claim)
    run_sql(services.url, "update app.cleanup_steps set next_attempt_at = now()")
    cleaners.run_due()

    assert _graph_step(services.url)[0] == "done"
    ((left,),) = run_sql(
        services.url, "select count(*) from app.analysis_runs where id = :r", r=run_id
    )
    assert left == 0


def test_a_graph_job_for_a_run_deleted_meanwhile_ends_without_work(
    services: Services, graphing: JobLifecycle, made: list[UUID]
) -> None:
    _, run_id = _analysed(services, graphing, made)
    job_id = graph_jobs(services.url, run_id)[0][0]
    run_sql(services.url, "update app.analysis_runs set deleted_at = now() where id = :r", r=run_id)

    assert graphing.claim(job_id, "w") is None

    assert job_row(services.url, job_id)["state"] == "cancelled"


def test_an_unreachable_graph_makes_a_deletion_wait_without_using_up_attempts(
    services: Services, graphing: JobLifecycle, made: list[UUID]
) -> None:
    account, run_id = _analysed(services, graphing, made)
    services.deletion.delete_run(account, run_id)
    graphing.settle_orphan_cancellations()
    store = Neo4jGraphStore(UNREACHABLE_NEO4J, "neo4j", "not-a-real-password")
    try:
        _executor(services, GraphRunCleaner(store)).run_due()
    finally:
        store.close()

    assert _graph_step(services.url) == ("pending", 0, "STORE_UNREACHABLE")


def test_without_a_graph_database_deletion_completes_and_a_later_one_catches_up(
    services: Services, graphing: JobLifecycle, graph_store: Any, made: list[UUID]
) -> None:
    account, run_id = _analysed(services, graphing, made)
    _work(services, graphing, graph_store, run_id)  # written while it was configured
    services.deletion.delete_run(account, run_id)

    _executor(services, SkippedGraphCleaner()).run_due()

    status, _, code = _graph_step(services.url)
    assert (status, code) == ("done", "GRAPH_SKIPPED")
    ((open_intents,),) = run_sql(
        services.url, "select count(*) from app.cleanup_intents where completed_at is null"
    )
    assert open_intents == 1  # redis and workspace have no cleaner in this test
    assert not holds_nothing(graph_store, run_id)

    _sweeper(services, graph_store).sweep()

    assert holds_nothing(graph_store, run_id)
    assert _graph_step(services.url) == ("done", 1, None)
