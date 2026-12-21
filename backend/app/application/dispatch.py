"""Moving jobs from the database to the queue (Doc 03 s7, Doc 04 s9.1).

A submission commits the job and a dispatch record together. This publishes the record to the
queue, then marks it published. Publishing can fail or be repeated without harm: a message that
arrives twice is ignored by the claim, and a message the queue lost is published again by
``redeliver_stale``. The queue is never the record of anything.
"""

import logging
from datetime import timedelta
from typing import Protocol
from uuid import UUID

from app.persistence import jobs
from app.persistence.database import Database
from app.persistence.models import JOB_QUEUED

logger = logging.getLogger(__name__)

MAX_PUBLISH_DELAY = timedelta(seconds=60)


class QueueUnavailableError(Exception):
    """The queue could not take the message right now."""


class QueuePublisher(Protocol):
    def publish(self, *, job_id: UUID, outbox_id: UUID, correlation_id: str | None) -> None:
        """Queue a message naming the job. Raises ``QueueUnavailableError`` if it cannot."""
        ...


class Dispatcher:
    def __init__(
        self, database: Database, publisher: QueuePublisher, *, redelivery_after: timedelta
    ) -> None:
        self._database = database
        self._publisher = publisher
        self._redelivery_after = redelivery_after

    def publish_due(self, *, limit: int = 50) -> int:
        """Publish dispatch records that are due. Returns how many reached the queue."""
        published = 0
        with self._database.transaction() as session:
            for message in jobs.due_messages(session, limit=limit):
                if message.job_state != JOB_QUEUED:
                    # Cancelled or already taken before its message went out: nothing to queue.
                    jobs.mark_published(session, message.outbox_id, skipped=True)
                    continue
                try:
                    self._publisher.publish(
                        job_id=message.job_id,
                        outbox_id=message.outbox_id,
                        correlation_id=message.correlation_id,
                    )
                except QueueUnavailableError:
                    delay = min(timedelta(seconds=2**message.publish_attempts), MAX_PUBLISH_DELAY)
                    jobs.mark_publish_failed(
                        session,
                        message.outbox_id,
                        error_code="QUEUE_UNAVAILABLE",
                        retry_in=delay,
                    )
                    logger.warning(
                        "queue unavailable; will try again", extra={"retry_in": delay.seconds}
                    )
                    break  # the queue is down: do not try every other record this round
                jobs.mark_published(session, message.outbox_id)
                published += 1
        return published

    def redeliver_stale(self, *, limit: int = 50) -> int:
        """Queue again any job that is still waiting long after its message went out.

        This is the recovery for a queue that lost its data. A job that merely waits behind many
        others may get a second message; the claim makes that harmless.
        """
        with self._database.transaction() as session:
            stale = jobs.stale_queued_jobs(session, older_than=self._redelivery_after, limit=limit)
            for job_id in stale:
                jobs.add_outbox(session, job_id)
        if stale:
            logger.warning(
                "queued jobs had no claim; publishing again", extra={"count": len(stale)}
            )
        return len(stale)
