"""Moving jobs to the queue: publishing is safe to repeat, and a lost message is found again."""

from datetime import timedelta
from uuid import UUID

from app.application.dispatch import Dispatcher, QueueUnavailableError
from app.application.job_lifecycle import JobLifecycle
from conftest import Services, create_account, job_row, queue_job, run_sql


class _Publisher:
    def __init__(self, *, down: bool = False) -> None:
        self.down = down
        self.sent: list[tuple[UUID, UUID, str | None]] = []

    def publish(self, *, job_id: UUID, outbox_id: UUID, correlation_id: str | None) -> None:
        if self.down:
            raise QueueUnavailableError
        self.sent.append((job_id, outbox_id, correlation_id))


def _dispatcher(services: Services, publisher: _Publisher, **kwargs: timedelta) -> Dispatcher:
    return Dispatcher(
        services.database,
        publisher,
        redelivery_after=kwargs.get("redelivery_after", timedelta(minutes=5)),
    )


def _outbox(url: str, job_id: UUID) -> list[tuple[object, ...]]:
    return run_sql(
        url,
        "select published_at is not null, publish_attempts, last_error_code "
        "from app.dispatch_outbox where job_id = :id order by created_at",
        id=job_id,
    )


def test_a_submitted_job_is_published_once_and_marked(services: Services) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    publisher = _Publisher()

    assert _dispatcher(services, publisher).publish_due() == 1
    assert _dispatcher(services, publisher).publish_due() == 0  # nothing left to send

    assert [sent[0] for sent in publisher.sent] == [job_id]
    assert _outbox(services.url, job_id) == [(True, 1, None)]


def test_an_unreachable_queue_leaves_the_record_for_later_with_a_delay(
    services: Services,
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    publisher = _Publisher(down=True)

    assert _dispatcher(services, publisher).publish_due() == 0

    assert _outbox(services.url, job_id) == [(False, 1, "QUEUE_UNAVAILABLE")]
    assert _dispatcher(services, publisher).publish_due() == 0  # backing off: not due yet
    publisher.down = False
    run_sql(
        services.url,
        "update app.dispatch_outbox set available_at = now() where job_id = :id",
        id=job_id,
    )
    assert _dispatcher(services, publisher).publish_due() == 1  # back up: it goes out


def test_a_record_for_a_job_no_longer_queued_is_closed_without_sending(
    services: Services, lifecycle: JobLifecycle
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    assert lifecycle.claim(job_id, "w1") is not None  # taken before its message went out
    publisher = _Publisher()

    assert _dispatcher(services, publisher).publish_due() == 0

    assert publisher.sent == []
    assert _outbox(services.url, job_id) == [(True, 1, "SKIPPED_NOT_QUEUED")]


def test_a_queued_job_whose_message_was_published_long_ago_is_published_again(
    services: Services,
) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    publisher = _Publisher()
    dispatcher = _dispatcher(services, publisher, redelivery_after=timedelta(minutes=5))
    dispatcher.publish_due()
    assert dispatcher.redeliver_stale() == 0  # published a moment ago: give it time

    run_sql(
        services.url,
        "update app.dispatch_outbox set published_at = now() - interval '10 minutes' "
        "where job_id = :id",
        id=job_id,
    )  # as if Redis had lost the message
    assert dispatcher.redeliver_stale() == 1
    assert dispatcher.publish_due() == 1

    assert len(publisher.sent) == 2  # both messages name the same job: the claim keeps one
    assert {sent[0] for sent in publisher.sent} == {job_id}


def test_a_job_waiting_for_its_retry_delay_is_not_republished(services: Services) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    dispatcher = _dispatcher(services, _Publisher())
    dispatcher.publish_due()
    run_sql(
        services.url,
        "update app.dispatch_outbox set published_at = now() - interval '10 minutes' "
        "where job_id = :id",
        id=job_id,
    )
    run_sql(
        services.url,
        "update app.jobs set not_before = now() + interval '1 hour' where id = :id",
        id=job_id,
    )

    assert dispatcher.redeliver_stale() == 0
    assert job_row(services.url, job_id)["state"] == "queued"


def test_a_record_with_a_future_available_time_is_not_published_yet(services: Services) -> None:
    job_id, _ = queue_job(services, create_account(services.url))
    run_sql(
        services.url,
        "update app.dispatch_outbox set available_at = now() + interval '1 hour' "
        "where job_id = :id",
        id=job_id,
    )

    assert _dispatcher(services, _Publisher()).publish_due() == 0
