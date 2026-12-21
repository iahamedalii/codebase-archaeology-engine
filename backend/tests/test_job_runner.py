"""Running one job through the runner: the handler, the heartbeat thread and the ending."""

import threading
import time
from datetime import timedelta
from uuid import UUID

from app.application.job_errors import TransientJobError
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import (
    Handler,
    HandlerRegistry,
    JobContext,
    JobRunner,
    RunOutcome,
)
from app.persistence import jobs
from conftest import (
    Services,
    create_account,
    expire_lease,
    job_policy,
    job_row,
    queue_job,
    refunds,
    run_status,
)

COMMIT = "b" * 40


class _Stop:
    def __init__(self, requested: bool = False) -> None:
        self._requested = requested

    def requested(self) -> bool:
        return self._requested


def _runner(
    lifecycle: JobLifecycle,
    handler: Handler | None,
    *,
    stop: _Stop | None = None,
    **policy: timedelta,
) -> JobRunner:
    registry = HandlerRegistry({} if handler is None else {"analysis": handler})
    return JobRunner(lifecycle, registry, job_policy(**policy), worker_id="test", stop=stop)


def _ask_to_cancel(services: Services, job_id: UUID) -> None:
    with services.database.transaction() as session:
        jobs.request_cancel(session, job_id)


def test_a_handler_that_returns_completes_the_job(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    def handler(context: JobContext) -> None:
        context.enter_stage("inventory")
        context.record_commit(COMMIT)

    assert _runner(lifecycle, handler).run(job_id) is RunOutcome.COMPLETED
    assert job_row(services.url, job_id)["state"] == "completed"
    assert run_status(services.url, run_id) == "core_completed"


def test_a_message_for_a_job_already_taken_is_ignored(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    calls: list[int] = []

    def handler(context: JobContext) -> None:
        calls.append(1)
        context.record_commit(COMMIT)

    runner = _runner(lifecycle, handler)
    assert runner.run(job_id) is RunOutcome.COMPLETED
    assert runner.run(job_id) is RunOutcome.IGNORED
    assert calls == [1]


def test_a_kind_of_job_with_no_handler_fails_as_the_platforms_fault_and_is_refunded(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    assert _runner(lifecycle, None).run(job_id) is RunOutcome.FAILED

    row = job_row(services.url, job_id)
    assert (row["state"], row["error_code"]) == ("failed", "PIPELINE_NOT_AVAILABLE")
    assert refunds(services.url, run_id) == ["platform_failure"]


def test_a_transient_error_from_the_handler_queues_a_retry(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))

    def handler(context: JobContext) -> None:
        raise TransientJobError("GITHUB_UNAVAILABLE")

    assert _runner(lifecycle, handler).run(job_id) is RunOutcome.FAILED
    assert job_row(services.url, job_id)["state"] == "queued"


def test_an_unexpected_error_is_recorded_without_its_message(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))

    def handler(context: JobContext) -> None:
        raise RuntimeError("token=ghs_abc123")

    assert _runner(lifecycle, handler).run(job_id) is RunOutcome.FAILED
    row = job_row(services.url, job_id)
    assert row["error_code"] == "INTERNAL_ERROR"
    assert "ghs_" not in str(row)


def test_a_cancel_stops_the_handler_before_its_next_stage(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    reached: list[str] = []

    def handler(context: JobContext) -> None:
        context.enter_stage("inventory")
        reached.append("inventory")
        _ask_to_cancel(services, job_id)
        context.enter_stage("parsing")  # raises: the user asked to stop
        reached.append("parsing")

    assert _runner(lifecycle, handler).run(job_id) is RunOutcome.CANCELLED
    assert reached == ["inventory"]
    assert run_status(services.url, run_id) == "cancelled"
    assert refunds(services.url, run_id) == ["cancelled_before_parsing"]


def test_the_heartbeat_notices_a_cancel_while_the_handler_is_between_stages(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    timer = threading.Timer(0.2, _ask_to_cancel, args=(services, job_id))

    def handler(context: JobContext) -> None:
        timer.start()
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            context.checkpoint()  # raises once the heartbeat has seen the cancel
            time.sleep(0.02)
        raise AssertionError("the cancel was never noticed")

    runner = _runner(lifecycle, handler, heartbeat=timedelta(milliseconds=50))
    assert runner.run(job_id) is RunOutcome.CANCELLED
    timer.join()
    assert run_status(services.url, run_id) == "cancelled"


def test_a_worker_told_to_stop_hands_the_job_back(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))

    def handler(context: JobContext) -> None:
        context.checkpoint()
        raise AssertionError("the stop request was ignored")

    assert _runner(lifecycle, handler, stop=_Stop(True)).run(job_id) is RunOutcome.RELEASED
    assert job_row(services.url, job_id)["state"] == "queued"


def test_a_handler_past_its_time_limit_fails_as_a_timeout(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    def handler(context: JobContext) -> None:
        time.sleep(0.05)
        context.checkpoint()

    runner = _runner(lifecycle, handler, max_runtime=timedelta(0))
    assert runner.run(job_id) is RunOutcome.FAILED
    assert job_row(services.url, job_id)["error_code"] == "JOB_TIMEOUT"
    assert refunds(services.url, run_id) == ["failed_before_parsing"]


def test_a_worker_that_lost_its_lease_stops_and_writes_nothing(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))

    def handler(context: JobContext) -> None:
        expire_lease(services.url, job_id)  # as if this worker had been stuck for a minute
        assert lifecycle.recover_lost_attempts() == 1  # a supervisor gives the job away
        context.enter_stage("inventory")  # the fenced write is refused

    assert _runner(lifecycle, handler).run(job_id) is RunOutcome.LOST
    assert job_row(services.url, job_id)["state"] == "queued"  # still the supervisor's decision
