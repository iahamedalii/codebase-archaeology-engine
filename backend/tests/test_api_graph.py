"""The graph endpoints through HTTP: bounds, ownership, honest unavailability and retry."""

import random
import uuid
from collections.abc import Callable, Iterator
from typing import Any
from uuid import UUID

import pytest
from flask import Flask
from flask.testing import FlaskClient

import app as app_package
from app import DATABASE_KEY, REDIS_KEY, create_app
from app.application.admission import RateDecision
from app.application.graph_projection import GraphProjectionHandler
from app.application.graph_store import remove_run
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import HandlerRegistry, JobRunner
from app.application.quota import QuotaService
from app.composition import build_quota_policies
from app.config import Settings
from app.integrations.redis_queue import RedisRateLimiter
from app.persistence import Database
from conftest import job_policy
from graph_support import EXPECTED_EDGES, EXPECTED_NODES, complete_analysis, graph_jobs
from identity_provider import LocalIdentityProvider

Headers = Callable[..., dict[str, str]]
OWNER, OTHER = str(uuid.uuid4()), str(uuid.uuid4())


@pytest.fixture
def made(graph_store: Any) -> Iterator[list[UUID]]:
    ids: list[UUID] = []
    yield ids
    for run_id in ids:
        remove_run(graph_store, run_id)


@pytest.fixture
def build(
    idp: LocalIdentityProvider, migrated_database: str, monkeypatch: pytest.MonkeyPatch
) -> Iterator[Callable[[Any], Flask]]:
    """An application whose graph database is the given store, or none."""
    monkeypatch.setattr(
        RedisRateLimiter, "hit", lambda self, key, *, limit, window_seconds: RateDecision(True, 0)
    )
    built: list[Flask] = []

    def make(store: Any) -> Flask:
        monkeypatch.setattr(app_package, "build_graph_store", lambda settings: store)
        application = create_app(
            Settings(
                _env_file=None,
                env="test",
                supabase_url=idp.url,
                database_url=migrated_database,
                redis_url="redis://127.0.0.1:1/0",
                analysis_submission_enabled=True,
            )
        )
        built.append(application)
        return application

    yield make
    for application in built:
        application.extensions[DATABASE_KEY].dispose()
        application.extensions[REDIS_KEY].close()


@pytest.fixture
def headers(idp: LocalIdentityProvider) -> Headers:
    def make(subject: str = OWNER) -> dict[str, str]:
        return {"Authorization": f"Bearer {idp.token(sub=subject)}"}

    return make


class _Run:
    def __init__(self, url: str, client: FlaskClient, headers: dict[str, str], store: Any) -> None:
        self.url, self.client, self.headers, self.store = url, client, headers, store
        self.database = Database(url)
        quota = QuotaService(
            self.database, build_quota_policies(Settings(_env_file=None, env="test"))
        )
        self.lifecycle = JobLifecycle(
            self.database,
            quota,
            job_policy(),
            rng=random.Random(7),  # noqa: S311
            project_graphs=True,
        )
        response = client.post(
            "/api/v1/analyses", json={"repository": {"url": "octo/widgets"}}, headers=headers
        )
        assert response.status_code == 202, response.get_json()
        self.id = complete_analysis(self.lifecycle, UUID(response.get_json()["job_id"]))
        self.base = f"/api/v1/analyses/{self.id}"

    def project(self) -> None:
        handler = GraphProjectionHandler(self.database, self.store, max_nodes=100, max_edges=100)
        runner = JobRunner(
            self.lifecycle,
            HandlerRegistry({"graph_repair": handler}),
            job_policy(),
            worker_id="w",
        )
        runner.run(graph_jobs(self.url, self.id)[-1][0])

    def get(self, path: str = "/graph", headers: dict[str, str] | None = None) -> Any:
        return self.client.get(self.base + path, headers=headers or self.headers)

    def retry(self) -> Any:
        return self.client.post(self.base + "/graph/retry", headers=self.headers)


@pytest.fixture
def run(
    build: Callable[[Any], Flask],
    headers: Headers,
    graph_store: Any,
    migrated_database: str,
    made: list[UUID],
) -> Iterator[_Run]:
    client = build(graph_store).test_client()
    created = _Run(migrated_database, client, headers(), graph_store)
    made.append(created.id)
    yield created
    created.database.dispose()


def _paths(body: dict[str, Any]) -> dict[str, str]:
    return {node["id"]: node["name"] for node in body["nodes"]}


def _links(body: dict[str, Any]) -> set[tuple[str, str, str, int]]:
    names = _paths(body)
    return {(names[e["source"]], names[e["target"]], e["type"], e["count"]) for e in body["edges"]}


def _id_of(run: _Run, name: str) -> str:
    return next(i for i, n in _paths(run.get().get_json()).items() if n == name)


def test_the_overview_names_the_most_connected_files_and_says_what_has_no_edge(
    run: _Run,
) -> None:
    run.project()

    body = run.get().get_json()

    assert {n["path"] for n in body["nodes"]} == {"src/app.py", "src/db.py", "src/util.py"}
    assert _links(body) == {
        ("app.py", "util.py", "IMPORTS", 2),
        ("app.py", "db.py", "IMPORTS", 1),
        ("util.py", "db.py", "IMPORTS", 1),
    }
    assert body["imports_without_edge"] == {"external": 1, "unresolved": 1}
    assert (body["total_nodes"], body["total_edges"]) == (EXPECTED_NODES, EXPECTED_EDGES)
    assert body["truncated"] is False
    assert run.get("/graph?limit=2").get_json()["truncated"] is True


def test_expansion_follows_direction_type_and_depth(run: _Run) -> None:
    run.project()
    app_id, db_id = _id_of(run, "app.py"), _id_of(run, "db.py")

    near = run.get(f"/graph/expand?node_id={app_id}").get_json()
    assert set(_paths(near).values()) == {"app.py", "util.py", "db.py", "App"}
    assert near["truncated"] is False

    reverse = run.get(f"/graph/expand?node_id={db_id}&direction=in&types=IMPORTS").get_json()
    assert set(_paths(reverse).values()) == {"db.py", "app.py", "util.py"}
    assert run.get(f"/graph/expand?node_id={db_id}&direction=out").get_json()["edges"] == []

    deep = run.get(f"/graph/expand?node_id={app_id}&direction=out&depth=2").get_json()
    assert set(_paths(deep).values()) == {"app.py", "util.py", "db.py", "App", "run", "helper"}
    method = next(n for n in deep["nodes"] if n["name"] == "run")
    assert (method["type"], method["kind"], method["qualified_name"]) == (
        "symbol",
        "method",
        "App.run",
    )

    small = run.get(f"/graph/expand?node_id={app_id}&limit=2").get_json()
    assert len(small["nodes"]) == 2 and small["truncated"] is True


@pytest.mark.parametrize(
    "query",
    [
        "?node_id=nonsense",
        "",
        "?node_id={id}&depth=4",
        "?node_id={id}&depth=0",
        "?node_id={id}&limit=301",
        "?node_id={id}&direction=sideways",
        "?node_id={id}&types=CALLS",
        "?node_id={id}&types=IMPORTS%5D-%28x%29",
    ],
)
def test_a_request_outside_the_bounds_is_refused(run: _Run, query: str) -> None:
    run.project()

    response = run.get("/graph/expand" + query.format(id=_id_of(run, "app.py")))

    assert response.status_code == 400
    assert response.get_json()["error"]["code"] == "INVALID_REQUEST"


def test_a_node_that_is_not_in_the_run_is_not_found(run: _Run) -> None:
    run.project()

    assert run.get(f"/graph/expand?node_id={uuid.uuid4()}").status_code == 404
    assert run.get("/graph?limit=201").status_code == 400


def test_another_persons_graph_does_not_exist(run: _Run, headers: Headers) -> None:
    run.project()
    node = _id_of(run, "app.py")

    other = headers(OTHER)
    assert run.get("/graph", other).status_code == 404
    assert run.get(f"/graph/expand?node_id={node}", other).status_code == 404
    assert run.client.post(run.base + "/graph/retry", headers=other).status_code == 404
    assert run.client.get(run.base + "/graph").status_code == 401


def test_an_unbuilt_graph_is_reported_and_the_results_stay_readable(run: _Run) -> None:
    response = run.get()

    assert response.status_code == 503
    error = response.get_json()["error"]
    assert error["code"] == "GRAPH_UNAVAILABLE"
    assert error["details"] == {"reason": "pending", "graph_status": "pending"}
    summary = run.get("").get_json()
    assert (summary["status"], summary["graph_status"], summary["availability"]) == (
        "core_completed",
        "pending",
        "degraded",
    )
    assert run.get("/symbols").status_code == 200

    run.project()
    summary = run.get("").get_json()
    assert (summary["graph_status"], summary["availability"]) == ("validated", "complete")


def test_an_unreachable_or_lost_graph_is_never_served(run: _Run) -> None:
    run.project()

    remove_run(run.store, run.id)
    lost = run.get()
    assert (lost.status_code, lost.get_json()["error"]["details"]["reason"]) == (503, "lost")
    again = run.retry()  # validated on record, but gone: a rebuild is allowed
    assert (again.status_code, again.get_json()["accepted"]) == (202, True)


def test_retry_queues_one_job_and_refuses_a_graph_that_is_already_there(run: _Run) -> None:
    waiting = run.retry()
    assert (waiting.status_code, waiting.get_json()["accepted"]) == (202, False)

    run.project()
    built = run.retry()
    assert (built.status_code, built.get_json()["error"]["code"]) == (409, "GRAPH_ALREADY_BUILT")


def test_a_server_without_a_graph_database_says_so(
    build: Callable[[Any], Flask], headers: Headers, migrated_database: str
) -> None:
    client = build(None).test_client()
    run = _Run(migrated_database, client, headers(), None)
    try:
        for response in (run.get(), run.retry()):
            assert response.status_code == 503
            assert response.get_json()["error"]["details"]["reason"] == "not_configured"
        assert "graph" not in client.get("/api/v1/ready").get_json()["checks"]
    finally:
        run.database.dispose()


def test_the_graph_is_an_advisory_readiness_check(build: Callable[[Any], Flask]) -> None:
    from graph_support import MemoryGraphStore

    store = MemoryGraphStore()
    store.available = False
    body = build(store).test_client().get("/api/v1/ready").get_json()

    assert body["checks"]["graph"] == "degraded"
