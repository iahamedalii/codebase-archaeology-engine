"""The queue against a real Redis (CAE_TEST_REDIS_URL): messages, limits, cleanup and delivery.

The end-to-end tests put a job through the real path: submission, dispatch record, RQ message,
a worker that takes it, and the database ending. They use RQ's ``SimpleWorker`` so they run the same
on Windows, where the forking worker does not exist.
"""

from datetime import timedelta
from types import SimpleNamespace
from typing import cast
from uuid import UUID, uuid4

import pytest
from redis import Redis
from rq import Queue, SimpleWorker
from rq.job import Job
from rq.serializers import JSONSerializer

from app.application.dispatch import Dispatcher, QueueUnavailableError
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import HandlerRegistry, JobContext, JobRunner
from app.integrations import redis_queue
from app.integrations.redis_queue import (
    TASK,
    RedisRateLimiter,
    RedisRunCleaner,
    RqPublisher,
    WorkerPresence,
    any_worker_alive,
)
from app.persistence import jobs
from app.workers import tasks
from app.workers.runtime import WorkerRuntime
from conftest import Services, create_account, job_policy, job_row, queue_job, run_sql

NAMESPACE = "cae:test"
COMMIT = "c" * 40


def _queue(connection: Redis) -> Queue:
    return redis_queue.queue_for(connection, NAMESPACE, "analysis")


def _publisher(connection: Redis) -> RqPublisher:
    return RqPublisher(_queue(connection), job_timeout=600)


# --- messages ------------------------------------------------------------------------------------


def test_a_message_names_the_job_and_nothing_else(redis_connection: Redis) -> None:
    job_id, outbox_id = uuid4(), uuid4()

    _publisher(redis_connection).publish(
        job_id=job_id, outbox_id=outbox_id, correlation_id="corr-1234"
    )

    queue = _queue(redis_connection)
    assert len(queue) == 1
    message = Job.fetch(str(outbox_id), connection=redis_connection, serializer=JSONSerializer)
    assert message.func_name == TASK
    assert list(message.args) == [
        str(job_id),
        "corr-1234",
    ]  # identifiers only: no source, no secret
    assert message.kwargs == {}


def test_an_unreachable_queue_is_reported_as_unavailable_not_as_a_crash() -> None:
    dead = redis_queue.connect("redis://127.0.0.1:1/0")
    publisher = _publisher(dead)

    with pytest.raises(QueueUnavailableError):
        publisher.publish(job_id=uuid4(), outbox_id=uuid4(), correlation_id=None)


# --- rate limiter --------------------------------------------------------------------------------


def test_the_rate_limiter_allows_up_to_the_limit_then_says_how_long_to_wait(
    redis_connection: Redis,
) -> None:
    limiter = RedisRateLimiter(redis_connection, NAMESPACE)

    decisions = [limiter.hit("submit:a", limit=3, window_seconds=60) for _ in range(5)]

    assert [d.allowed for d in decisions] == [True, True, True, False, False]
    assert 1 <= decisions[-1].retry_after <= 60


def test_each_key_has_its_own_budget_and_every_counter_expires(redis_connection: Redis) -> None:
    limiter = RedisRateLimiter(redis_connection, NAMESPACE)
    for _ in range(3):
        limiter.hit("submit:a", limit=3, window_seconds=60)

    assert limiter.hit("submit:b", limit=3, window_seconds=60).allowed is True
    keys = list(redis_connection.scan_iter(match=f"{NAMESPACE}:rl:*"))
    assert keys and all(redis_connection.ttl(key) > 0 for key in keys)


# --- per-run cleanup and presence ----------------------------------------------------------------


def test_the_run_cleaner_removes_that_runs_keys_and_no_others(redis_connection: Redis) -> None:
    mine, theirs = uuid4(), uuid4()
    redis_connection.set(f"{NAMESPACE}:run:{mine}:a", 1)
    redis_connection.set(f"{NAMESPACE}:run:{mine}:b", 1)
    redis_connection.set(f"{NAMESPACE}:run:{theirs}:a", 1)

    RedisRunCleaner(redis_connection, NAMESPACE).remove(mine)

    assert sorted(redis_connection.keys(f"{NAMESPACE}:run:*")) == [
        f"{NAMESPACE}:run:{theirs}:a".encode()
    ]


def test_presence_shows_a_live_worker_and_carries_the_stop_announcement(
    redis_connection: Redis,
) -> None:
    assert any_worker_alive(redis_connection, NAMESPACE) is False
    presence = WorkerPresence(redis_connection, NAMESPACE, "w1")

    presence.beat()
    assert any_worker_alive(redis_connection, NAMESPACE) is True
    assert 0 < redis_connection.ttl(f"{NAMESPACE}:worker:w1") <= WorkerPresence.TTL_SECONDS
    assert presence.stop_announced() is False
    presence.announce_stop()
    assert presence.stop_announced() is True
    presence.clear()
    assert any_worker_alive(redis_connection, NAMESPACE) is False
    assert presence.stop_announced() is False


def test_a_stop_announcement_alone_does_not_count_as_a_live_worker(
    redis_connection: Redis,
) -> None:
    WorkerPresence(redis_connection, NAMESPACE, "w1").announce_stop()

    assert any_worker_alive(redis_connection, NAMESPACE) is False


# --- delivery end to end -------------------------------------------------------------------------


def _drain(connection: Redis, runner: JobRunner) -> None:
    """Take every queued message with a real RQ worker, running jobs through ``runner``."""
    runtime = cast(WorkerRuntime, SimpleNamespace(runner=runner))
    tasks.set_runtime_factory(lambda: runtime)
    try:
        SimpleWorker([_queue(connection)], connection=connection, serializer=JSONSerializer).work(
            burst=True, with_scheduler=False
        )
    finally:
        tasks.set_runtime_factory(None)


def _runner(services: Services, calls: list[UUID]) -> JobRunner:
    def counted(context: JobContext) -> None:
        calls.append(context.job_id)
        context.record_commit(COMMIT)

    lifecycle = JobLifecycle(services.database, services.quota, job_policy())
    return JobRunner(
        lifecycle, HandlerRegistry({"analysis": counted}), job_policy(), worker_id="e2e"
    )


def _dispatcher(services: Services, connection: Redis) -> Dispatcher:
    return Dispatcher(
        services.database, _publisher(connection), redelivery_after=timedelta(minutes=5)
    )


def test_a_submitted_job_travels_through_redis_and_is_completed_by_a_worker(
    services: Services, redis_connection: Redis
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    calls: list[UUID] = []

    assert _dispatcher(services, redis_connection).publish_due() == 1
    _drain(redis_connection, _runner(services, calls))

    assert calls == [job_id]
    assert job_row(services.url, job_id)["state"] == "completed"
    assert run_sql(
        services.url, "select core_status from app.analysis_runs where id = :r", r=run_id
    ) == [("core_completed",)]


def test_a_message_delivered_twice_runs_the_job_once(
    services: Services, redis_connection: Redis
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    calls: list[UUID] = []
    dispatcher = _dispatcher(services, redis_connection)
    dispatcher.publish_due()
    with services.database.transaction() as session:
        jobs.add_outbox(session, job_id)  # a second dispatch record for the same job
    dispatcher.publish_due()
    assert len(_queue(redis_connection)) == 2

    _drain(redis_connection, _runner(services, calls))

    assert calls == [job_id]  # the second message found the job already taken
    ((attempts,),) = run_sql(
        services.url, "select count(*) from app.job_attempts where job_id = :j", j=job_id
    )
    assert attempts == 1


def test_a_job_whose_message_redis_lost_is_published_again_and_completed(
    services: Services, redis_connection: Redis
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    calls: list[UUID] = []
    dispatcher = _dispatcher(services, redis_connection)
    dispatcher.publish_due()
    redis_connection.flushdb()  # Redis restarts and forgets its queue
    run_sql(
        services.url,
        "update app.dispatch_outbox set published_at = now() - interval '10 minutes'",
    )

    assert dispatcher.redeliver_stale() == 1
    assert dispatcher.publish_due() == 1
    _drain(redis_connection, _runner(services, calls))

    assert calls == [job_id]
    assert job_row(services.url, job_id)["state"] == "completed"
