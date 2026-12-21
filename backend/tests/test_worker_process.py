"""A real worker process (``python -m app.workers``) against a real database and Redis.

These are the Phase 5 gate scenarios that need an actual process: it takes a job and finishes it,
it is killed in the middle of a job and the job is recovered, and it is asked to stop and hands
its job back. ``--simple`` keeps jobs in the worker process (the way it runs on Windows); the stop
test also runs the default forking worker on systems that have one.
"""

import os
import signal
import subprocess
import sys
import time
from collections.abc import Callable, Iterator
from datetime import timedelta
from uuid import UUID

import pytest
from redis import Redis

from app.application.analyses import AnalysisService, RepositoryRef
from app.application.dispatch import Dispatcher
from app.application.job_lifecycle import JobLifecycle
from app.integrations import redis_queue
from app.persistence import jobs
from conftest import (
    BACKEND,
    Services,
    create_account,
    expire_lease,
    job_policy,
    job_row,
    run_sql,
)

NAMESPACE = "cae:development"  # the worker below runs with CAE_ENV=development


def _rehearsal_job(services: Services, redis: Redis, **config: object) -> UUID:
    """Submit a rehearsal run through the real use case and publish it to the real queue."""
    service = AnalysisService(
        services.database,
        services.quota,
        engine_version="test-1",
        run_config={"rehearsal": True, **config},
    )
    submission = service.submit(create_account(services.url), RepositoryRef("octo", "widgets"))
    assert submission.job_id is not None
    queue = redis_queue.queue_for(redis, NAMESPACE, "analysis")
    Dispatcher(
        services.database,
        redis_queue.RqPublisher(queue, job_timeout=600),
        redelivery_after=timedelta(minutes=5),
    ).publish_due()
    return submission.job_id


def _environment(database_url: str, redis_url: str) -> dict[str, str]:
    environment = dict(os.environ)
    environment.update(
        {
            "CAE_ENV": "development",
            "CAE_LOG_FORMAT": "console",
            "CAE_DATABASE_URL": database_url,
            "CAE_REDIS_URL": redis_url,
            "CAE_JOB_HEARTBEAT_SECONDS": "2",
            "CAE_JOB_LEASE_SECONDS": "10",
            "CAE_DISPATCH_POLL_SECONDS": "0.5",
        }
    )
    return environment


def _start(database_url: str, redis_url: str, *args: str) -> subprocess.Popen[str]:
    return subprocess.Popen(  # noqa: S603 - our own module, with arguments written in this file
        [sys.executable, "-m", "app.workers", *args],
        cwd=BACKEND,
        env=_environment(database_url, redis_url),
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )


def _wait_for(condition: Callable[[], bool], what: str, seconds: float = 40.0) -> None:
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        if condition():
            return
        time.sleep(0.2)
    raise AssertionError(f"timed out waiting for {what}")


@pytest.fixture
def worker_processes() -> Iterator[list[subprocess.Popen[str]]]:
    started: list[subprocess.Popen[str]] = []
    yield started
    for process in started:
        if process.poll() is None:
            process.kill()
        process.communicate(timeout=20)


def _attempt_rows(url: str, job_id: UUID) -> list[tuple[object, ...]]:
    return run_sql(
        url,
        "select attempt_number, outcome, error_code from app.job_attempts "
        "where job_id = :j order by attempt_number",
        j=job_id,
    )


def test_a_worker_process_takes_a_queued_job_and_completes_it(
    services: Services,
    redis_connection: Redis,
    test_redis_url: str,
    worker_processes: list[subprocess.Popen[str]],
) -> None:
    job_id = _rehearsal_job(services, redis_connection, stage_seconds=0.1)
    process = _start(services.url, test_redis_url, "--burst", "--simple", "--no-supervisor")
    worker_processes.append(process)

    output, _ = process.communicate(timeout=60)

    assert process.returncode == 0, output
    assert job_row(services.url, job_id)["state"] == "completed"
    assert run_sql(services.url, "select resolved_commit from app.analysis_runs") == [("0" * 40,)]


def test_a_killed_worker_loses_its_job_and_the_job_is_recovered(
    services: Services,
    redis_connection: Redis,
    test_redis_url: str,
    worker_processes: list[subprocess.Popen[str]],
) -> None:
    job_id = _rehearsal_job(services, redis_connection, outcome="hang", stage_seconds=0.1)
    process = _start(services.url, test_redis_url, "--simple", "--no-supervisor")
    worker_processes.append(process)
    _wait_for(lambda: job_row(services.url, job_id)["stage"] == "analysis", "the job to be running")

    process.kill()  # no chance to say goodbye: the attempt is left open
    process.communicate(timeout=20)
    assert job_row(services.url, job_id)["state"] == "running"  # PostgreSQL still believes it
    expire_lease(services.url, job_id)  # the worker would have renewed it; time passes
    lifecycle = JobLifecycle(services.database, services.quota, job_policy())

    assert lifecycle.recover_lost_attempts() == 1

    assert job_row(services.url, job_id)["state"] == "queued"
    assert _attempt_rows(services.url, job_id) == [(1, "abandoned", "WORKER_LOST")]


@pytest.mark.skipif(sys.platform == "win32", reason="needs POSIX signals; run in Docker or CI")
@pytest.mark.parametrize("mode", ["--simple", "--fork"])
def test_a_worker_asked_to_stop_hands_its_job_back_and_exits(
    services: Services,
    redis_connection: Redis,
    test_redis_url: str,
    worker_processes: list[subprocess.Popen[str]],
    mode: str,
) -> None:
    job_id = _rehearsal_job(services, redis_connection, outcome="hang", stage_seconds=0.1)
    arguments = ["--no-supervisor"] + (["--simple"] if mode == "--simple" else [])
    process = _start(services.url, test_redis_url, *arguments)
    worker_processes.append(process)
    _wait_for(lambda: job_row(services.url, job_id)["stage"] == "analysis", "the job to be running")

    process.send_signal(signal.SIGTERM)
    process.communicate(timeout=60)

    assert process.returncode == 0
    assert job_row(services.url, job_id)["state"] == "queued"
    assert _attempt_rows(services.url, job_id) == [(1, "abandoned", "WORKER_SHUTDOWN")]
    with services.database.transaction() as session:
        assert jobs.attempts_used(session, job_id) == 0  # stopping on purpose is free


def test_the_supervisor_publishes_and_settles_without_any_help(
    services: Services,
    redis_connection: Redis,
    test_redis_url: str,
    worker_processes: list[subprocess.Popen[str]],
) -> None:
    """A running worker (not burst) publishes the dispatch record itself and finishes the job."""
    service = AnalysisService(
        services.database,
        services.quota,
        engine_version="test-1",
        run_config={"rehearsal": True, "stage_seconds": 0.1},
    )
    submission = service.submit(create_account(services.url), RepositoryRef("octo", "widgets"))
    assert submission.job_id is not None
    process = _start(services.url, test_redis_url, "--simple")  # supervisor on
    worker_processes.append(process)

    _wait_for(
        lambda: job_row(services.url, submission.job_id or UUID(int=0))["state"] == "completed",
        "the job to complete",
    )
    # The fixture stops the worker.
