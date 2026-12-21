"""Redis and RQ: the queue, the rate limiter, per-run cleanup and worker presence (ADR-0015).

Redis holds only identifiers and short-lived coordination keys; nothing here is a record of
anything (Doc 04 s5). Every key starts with ``<prefix>:<env>:``. Messages use RQ's JSON serializer,
never pickle, because Redis is a shared service and unpickling its contents would let anyone who
can write to it run code in the worker.
"""

import logging
import time
from uuid import UUID

from redis import Redis
from redis.exceptions import RedisError
from rq import Queue
from rq.serializers import JSONSerializer

from app.application.admission import RateDecision, RateLimiterUnavailableError
from app.application.dispatch import QueueUnavailableError

logger = logging.getLogger(__name__)

TASK = "app.workers.tasks.run_job"
SOCKET_TIMEOUT = 5.0


def connect(url: str) -> Redis:
    """A client that does not hang: bounded connect and read time, and checked when idle.

    ``decode_responses`` stays off because RQ stores bytes.
    """
    return Redis.from_url(
        url,
        socket_timeout=SOCKET_TIMEOUT,
        socket_connect_timeout=SOCKET_TIMEOUT,
        health_check_interval=30,
    )


def queue_for(connection: Redis, namespace: str, name: str) -> Queue:
    return Queue(f"{namespace}:{name}", connection=connection, serializer=JSONSerializer)


class RqPublisher:
    """Implements ``QueuePublisher``: one RQ job per dispatch record, naming a job by id only."""

    def __init__(self, queue: Queue, *, job_timeout: int) -> None:
        self._queue = queue
        self._job_timeout = job_timeout

    def publish(self, *, job_id: UUID, outbox_id: UUID, correlation_id: str | None) -> None:
        try:
            self._queue.enqueue(
                TASK,
                str(job_id),
                correlation_id,
                # One RQ job per dispatch record: publishing the same record twice cannot make two.
                job_id=str(outbox_id),
                job_timeout=self._job_timeout,
                result_ttl=0,  # the outcome is in PostgreSQL; Redis keeps no results
                failure_ttl=3_600,
            )
        except RedisError as error:
            raise QueueUnavailableError from error

    def depth(self) -> int:
        return len(self._queue)


class RedisRateLimiter:
    """A fixed window per key. Simple and bounded: a burst across a window edge can be up to twice
    the limit, which is fine for protecting an expensive endpoint.
    """

    def __init__(self, connection: Redis, namespace: str) -> None:
        self._redis = connection
        self._namespace = namespace

    def hit(self, key: str, *, limit: int, window_seconds: int) -> RateDecision:
        now = int(time.time())
        window = now // window_seconds
        name = f"{self._namespace}:rl:{key}:{window}"
        try:
            pipe = self._redis.pipeline(transaction=True)
            pipe.incr(name)
            pipe.expire(name, window_seconds + 5)  # always set, so no key can outlive its window
            count = int(pipe.execute()[0])
        except RedisError as error:
            raise RateLimiterUnavailableError from error
        retry_after = window_seconds - (now % window_seconds)
        return RateDecision(allowed=count <= limit, retry_after=retry_after)


class RedisRunCleaner:
    """Removes the per-run keys (``<ns>:run:<id>:*``). Nothing writes any yet; this is ready for
    the first thing that does, and a scan that finds nothing is a correct answer.
    """

    def __init__(self, connection: Redis, namespace: str) -> None:
        self._redis = connection
        self._namespace = namespace

    def remove(self, namespace_id: UUID) -> None:
        pattern = f"{self._namespace}:run:{namespace_id}:*"
        for key in self._redis.scan_iter(match=pattern, count=100):
            self._redis.delete(key)


class WorkerPresence:
    """Shows that a worker is alive, and lets a worker be told to stop."""

    TTL_SECONDS = 30

    def __init__(self, connection: Redis, namespace: str, worker_id: str) -> None:
        self._redis = connection
        self._key = f"{namespace}:worker:{worker_id}"

    def beat(self) -> None:
        try:
            self._redis.set(self._key, int(time.time()), ex=self.TTL_SECONDS)
        except RedisError:
            logger.warning("could not record worker presence")

    def announce_stop(self) -> None:
        try:
            self._redis.set(f"{self._key}:stop", 1, ex=300)
        except RedisError:
            logger.warning("could not announce the stop")

    def stop_announced(self) -> bool:
        try:
            return bool(self._redis.exists(f"{self._key}:stop"))
        except RedisError:
            return False

    def clear(self) -> None:
        try:
            self._redis.delete(self._key, f"{self._key}:stop")
        except RedisError:
            logger.warning("could not clear worker presence")


def any_worker_alive(connection: Redis, namespace: str) -> bool:
    """True if some worker has recorded presence within its TTL (used for readiness reporting)."""
    try:
        for key in connection.scan_iter(match=f"{namespace}:worker:*", count=100):
            if not key.endswith(b":stop"):
                return True
    except RedisError:
        return False
    return False
