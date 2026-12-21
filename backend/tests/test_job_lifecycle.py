"""The job state machine against a real PostgreSQL: claim, stages, endings, retry, recovery.

Each test names the rule it checks. Rules come from ADR-0015, ADR-0005 (what is refunded) and
Doc 03 s7, s12 and s13.
"""

import threading
from uuid import UUID

import pytest

from app.application.job_errors import LeaseLostError, PermanentJobError, TransientJobError
from app.application.job_lifecycle import ClaimedJob, JobLifecycle
from app.persistence import jobs
from conftest import (
    Services,
    create_account,
    expire_lease,
    job_row,
    make_due,
    queue_job,
    refunds,
    run_sql,
    run_status,
)

COMMIT = "a" * 40


def _claim(lifecycle: JobLifecycle, job_id: UUID, worker: str = "w1") -> ClaimedJob:
    claim = lifecycle.claim(job_id, worker)
    assert claim is not None
    return claim


def _ask_to_cancel(services: Services, job_id: UUID) -> None:
    with services.database.transaction() as session:
        assert jobs.request_cancel(session, job_id)


def _attempts(url: str, job_id: UUID) -> list[tuple[object, ...]]:
    return run_sql(
        url,
        "select attempt_number, outcome, error_code from app.job_attempts "
        "where job_id = :id order by attempt_number",
        id=job_id,
    )


def _outbox_count(url: str, job_id: UUID) -> int:
    ((count,),) = run_sql(
        url, "select count(*) from app.dispatch_outbox where job_id = :id", id=job_id
    )
    return int(str(count))


# --- claiming ------------------------------------------------------------------------------------


def test_claiming_a_queued_job_starts_it_and_its_run(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    claim = _claim(lifecycle, job_id)

    assert (claim.attempt_number, claim.max_attempts) == (1, 3)
    assert job_row(services.url, job_id)["state"] == "running"
    assert job_row(services.url, job_id)["stage"] == "acquiring"
    assert run_status(services.url, run_id) == "running"
    assert _attempts(services.url, job_id) == [(1, None, None)]


def test_a_second_message_for_the_same_job_does_not_start_a_second_run(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    _claim(lifecycle, job_id)

    assert lifecycle.claim(job_id, "w2") is None
    assert len(_attempts(services.url, job_id)) == 1


def test_many_workers_claiming_at_once_produce_exactly_one_claim(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    winners: list[ClaimedJob] = []
    barrier = threading.Barrier(6)

    def worker(name: str) -> None:
        barrier.wait()
        claim = lifecycle.claim(job_id, name)
        if claim is not None:
            winners.append(claim)

    threads = [threading.Thread(target=worker, args=(f"w{n}",)) for n in range(6)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(winners) == 1
    assert len(_attempts(services.url, job_id)) == 1


def test_a_retry_cannot_be_claimed_before_its_delay_has_passed(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    lifecycle.fail(_claim(lifecycle, job_id), TransientJobError("GITHUB_UNAVAILABLE"))

    assert lifecycle.claim(job_id, "w2") is None  # backing off
    make_due(services.url, job_id)
    assert lifecycle.claim(job_id, "w2") is not None


# --- stages and the refund boundary --------------------------------------------------------------


def test_only_real_stages_can_be_entered(services: Services, lifecycle: JobLifecycle) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)

    for bad in ("queued", "made_up", ""):
        with pytest.raises(ValueError):
            lifecycle.enter_stage(claim, bad)
    assert lifecycle.enter_stage(claim, "inventory") is False
    assert job_row(services.url, job_id)["stage"] == "inventory"


def test_entering_parsing_marks_the_point_after_which_failures_are_charged(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    lifecycle.enter_stage(claim, "inventory")
    ((before,),) = run_sql(
        services.url, "select parsing_started_at from app.analysis_runs where id = :r", r=run_id
    )
    lifecycle.enter_stage(claim, "parsing")
    ((after,),) = run_sql(
        services.url, "select parsing_started_at from app.analysis_runs where id = :r", r=run_id
    )

    assert before is None and after is not None


# --- success -------------------------------------------------------------------------------------


def test_success_completes_job_run_and_attempt_together(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    lifecycle.record_commit(claim, COMMIT)

    lifecycle.succeed(claim)

    assert job_row(services.url, job_id)["state"] == "completed"
    assert run_status(services.url, run_id) == "core_completed"
    assert _attempts(services.url, job_id) == [(1, "succeeded", None)]
    assert refunds(services.url, run_id) == []


def test_a_run_cannot_complete_without_saying_which_commit_it_analysed(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)

    with pytest.raises(PermanentJobError):
        lifecycle.succeed(claim)

    assert job_row(services.url, job_id)["state"] == "running"  # nothing was half-finished
    assert run_status(services.url, run_id) == "running"


# --- failure, retry and what is refunded ---------------------------------------------------------


def test_a_transient_failure_queues_a_retry_after_a_delay_and_a_new_dispatch_record(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    failure = lifecycle.fail(_claim(lifecycle, job_id), TransientJobError("GITHUB_UNAVAILABLE"))

    row = job_row(services.url, job_id)
    assert failure.code == "GITHUB_UNAVAILABLE"
    assert (row["state"], row["stage"], row["error_code"]) == ("queued", "queued", failure.code)
    ((wait,),) = run_sql(
        services.url,
        "select extract(epoch from (not_before - now())) from app.jobs where id = :id",
        id=job_id,
    )
    assert 3 <= float(str(wait)) <= 10.5  # base 10 s with jitter between one half and one
    assert _outbox_count(services.url, job_id) == 2
    assert run_status(services.url, run_id) == "running"
    assert refunds(services.url, run_id) == []  # a retry is not an ending


def test_the_retry_delay_grows_with_each_attempt(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    lifecycle.fail(_claim(lifecycle, job_id), TransientJobError("GITHUB_UNAVAILABLE"))
    make_due(services.url, job_id)
    lifecycle.fail(_claim(lifecycle, job_id), TransientJobError("GITHUB_UNAVAILABLE"))

    ((wait,),) = run_sql(
        services.url,
        "select extract(epoch from (not_before - now())) from app.jobs where id = :id",
        id=job_id,
    )
    assert 8 <= float(str(wait)) <= 20.5  # base doubled


def test_a_job_that_keeps_failing_transiently_ends_failed_and_is_refunded_in_full(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    for _ in range(3):
        lifecycle.fail(_claim(lifecycle, job_id), TransientJobError("GITHUB_UNAVAILABLE"))
        make_due(services.url, job_id)

    row = job_row(services.url, job_id)
    assert (row["state"], row["error_code"]) == ("failed", "GITHUB_UNAVAILABLE")
    assert run_status(services.url, run_id) == "core_failed"
    assert refunds(services.url, run_id) == ["platform_failure"]  # running out of tries is ours
    assert len(_attempts(services.url, job_id)) == 3


def test_a_permanent_failure_before_parsing_is_refunded_as_the_users_failure(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    lifecycle.fail(_claim(lifecycle, job_id), PermanentJobError("REPOSITORY_NOT_FOUND"))

    assert job_row(services.url, job_id)["state"] == "failed"
    assert run_status(services.url, run_id) == "core_failed"
    assert refunds(services.url, run_id) == ["failed_before_parsing"]


def test_a_permanent_failure_after_parsing_began_stays_charged(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    lifecycle.enter_stage(claim, "parsing")

    lifecycle.fail(claim, PermanentJobError("REPOSITORY_TOO_LARGE"))

    assert run_status(services.url, run_id) == "core_failed"
    assert refunds(services.url, run_id) == []


def test_a_failure_that_is_the_platforms_is_refunded_even_after_parsing_began(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    lifecycle.enter_stage(claim, "parsing")

    lifecycle.fail(claim, PermanentJobError("PIPELINE_NOT_AVAILABLE", user_caused=False))

    assert refunds(services.url, run_id) == ["platform_failure"]


def test_an_unexpected_exception_is_an_internal_error_not_retried_and_not_charged(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    failure = lifecycle.fail(_claim(lifecycle, job_id), RuntimeError("secret detail"))

    assert failure.code == "INTERNAL_ERROR"
    row = job_row(services.url, job_id)
    assert (row["state"], row["error_code"]) == ("failed", "INTERNAL_ERROR")  # no detail stored
    assert refunds(services.url, run_id) == ["platform_failure"]
    assert len(_attempts(services.url, job_id)) == 1


# --- cancellation --------------------------------------------------------------------------------


def test_a_cancel_is_noticed_at_the_next_stage_and_refunded_before_parsing(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    _ask_to_cancel(services, job_id)

    assert lifecycle.enter_stage(claim, "inventory") is True  # told to stop, nothing entered
    lifecycle.acknowledge_cancel(claim)

    assert job_row(services.url, job_id)["state"] == "cancelled"
    assert run_status(services.url, run_id) == "cancelled"
    assert refunds(services.url, run_id) == ["cancelled_before_parsing"]
    assert _attempts(services.url, job_id) == [(1, "cancelled", None)]


def test_a_cancel_after_parsing_began_is_not_refunded(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    lifecycle.enter_stage(claim, "parsing")
    _ask_to_cancel(services, job_id)

    lifecycle.acknowledge_cancel(claim)

    assert run_status(services.url, run_id) == "cancelled"
    assert refunds(services.url, run_id) == []


def test_a_cancel_of_a_queued_job_is_finished_by_the_supervisor_without_running_it(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    _ask_to_cancel(services, job_id)
    assert job_row(services.url, job_id)["state"] == "cancel_requested"

    assert lifecycle.settle_orphan_cancellations() == 1

    assert job_row(services.url, job_id)["state"] == "cancelled"
    assert run_status(services.url, run_id) == "cancelled"
    assert refunds(services.url, run_id) == ["cancelled_before_parsing"]
    assert _attempts(services.url, job_id) == []


def test_a_cancel_wins_over_a_transient_failure(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    _ask_to_cancel(services, job_id)

    lifecycle.fail(claim, TransientJobError("GITHUB_UNAVAILABLE"))

    assert job_row(services.url, job_id)["state"] == "cancelled"  # not requeued
    assert run_status(services.url, run_id) == "cancelled"


def test_a_job_that_finishes_before_noticing_the_cancel_is_completed(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)
    lifecycle.record_commit(claim, COMMIT)
    _ask_to_cancel(services, job_id)

    lifecycle.succeed(claim)  # Doc 03 s12: a cancel does not stop what cannot be interrupted

    assert job_row(services.url, job_id)["state"] == "completed"
    assert run_status(services.url, run_id) == "core_completed"


def test_the_heartbeat_extends_the_lease_and_reports_a_cancel(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    claim = _claim(lifecycle, job_id)

    assert lifecycle.heartbeat(claim) is False
    _ask_to_cancel(services, job_id)
    assert lifecycle.heartbeat(claim) is True


# --- shutdown ------------------------------------------------------------------------------------


def test_a_released_job_goes_back_to_the_queue_without_using_an_attempt(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    lifecycle.release(_claim(lifecycle, job_id))

    assert job_row(services.url, job_id)["state"] == "queued"
    assert _outbox_count(services.url, job_id) == 2
    again = _claim(lifecycle, job_id, "w2")
    assert again.attempt_number == 2  # numbered, but not counted against the limit
    with services.database.transaction() as session:
        assert jobs.attempts_used(session, job_id) == 1


# --- a worker that goes silent -------------------------------------------------------------------


def test_a_worker_that_stops_renewing_its_lease_loses_the_job_and_cannot_write_again(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    zombie = _claim(lifecycle, job_id)
    expire_lease(services.url, job_id)

    assert lifecycle.recover_lost_attempts() == 1

    assert _attempts(services.url, job_id) == [(1, "abandoned", "WORKER_LOST")]
    assert job_row(services.url, job_id)["state"] == "queued"  # another worker may take it
    with pytest.raises(LeaseLostError):
        lifecycle.heartbeat(zombie)
    with pytest.raises(LeaseLostError):
        lifecycle.enter_stage(zombie, "inventory")
    with pytest.raises(LeaseLostError):
        lifecycle.fail(zombie, TransientJobError("GITHUB_UNAVAILABLE"))
    assert job_row(services.url, job_id)["state"] == "queued"  # the zombie changed nothing


def test_recovery_leaves_alone_an_attempt_whose_lease_is_still_valid(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    _claim(lifecycle, job_id)

    assert lifecycle.recover_lost_attempts() == 0
    assert job_row(services.url, job_id)["state"] == "running"


def test_a_job_whose_workers_keep_dying_fails_as_the_platforms_fault_and_is_refunded(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))

    for _ in range(3):
        _claim(lifecycle, job_id)
        expire_lease(services.url, job_id)
        assert lifecycle.recover_lost_attempts() == 1
        make_due(services.url, job_id)

    row = job_row(services.url, job_id)
    assert (row["state"], row["error_code"]) == ("failed", "WORKER_LOST")
    assert run_status(services.url, run_id) == "core_failed"
    assert refunds(services.url, run_id) == ["platform_failure"]


def test_recovering_a_job_that_was_asked_to_cancel_ends_it_cancelled(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    _claim(lifecycle, job_id)
    _ask_to_cancel(services, job_id)
    expire_lease(services.url, job_id)

    assert lifecycle.recover_lost_attempts() == 1

    assert job_row(services.url, job_id)["state"] == "cancelled"
    assert run_status(services.url, run_id) == "cancelled"


def test_an_attempt_that_overran_the_time_limit_fails_for_good_as_a_timeout(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, run_id = queue_job(services, create_account(services.url))
    _claim(lifecycle, job_id)
    run_sql(
        services.url,
        "update app.job_attempts set started_at = now() - interval '2 hours' where job_id = :id",
        id=job_id,
    )
    expire_lease(services.url, job_id)

    lifecycle.recover_lost_attempts()

    row = job_row(services.url, job_id)
    assert (row["state"], row["error_code"]) == ("failed", "JOB_TIMEOUT")  # not retried
    assert refunds(services.url, run_id) == ["failed_before_parsing"]
