"""Building a worker's collaborators, the stop signal, and the supervisor loop (ADR-0015)."""

import logging
import os
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import timedelta
from socket import gethostname
from uuid import uuid4

from redis import Redis

from app.application.cleanup_executor import CleanupExecutor, StoreCleaner
from app.application.dispatch import Dispatcher
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import Handler, HandlerRegistry, JobContext, JobRunner
from app.application.quota import QuotaService
from app.composition import build_acquisition, build_job_policy, build_quota_policies
from app.config import Settings
from app.integrations import redis_queue
from app.integrations.workspace import WorkspaceCleaner
from app.persistence.database import Database
from app.workers.rehearsal import rehearsal_handler

logger = logging.getLogger(__name__)

# The id of the worker process this interpreter belongs to. A forked work horse inherits it, which
# is how the horse knows which stop announcement to look for.
_process_worker_id: str | None = None


def process_worker_id() -> str:
    global _process_worker_id
    if _process_worker_id is None:
        _process_worker_id = f"{gethostname()}-{os.getpid()}-{uuid4().hex[:6]}"
    return _process_worker_id


class StopFlag:
    """Whether this worker has been told to stop.

    In the supervising process an event is enough. A forked work horse cannot see the parent's
    event, so the parent also announces the stop in Redis, which the horse checks about once a
    second.
    """

    def __init__(self, presence: redis_queue.WorkerPresence | None) -> None:
        self._event = threading.Event()
        self._presence = presence
        self._checked_at = 0.0
        self._announced = False

    def set(self) -> None:
        self._event.set()
        if self._presence is not None:
            self._presence.announce_stop()

    def requested(self) -> bool:
        if self._event.is_set():
            return True
        if self._presence is None:
            return False
        now = time.monotonic()
        if now - self._checked_at >= 1.0:
            self._checked_at = now
            self._announced = self._presence.stop_announced()
        return self._announced


@dataclass
class WorkerRuntime:
    settings: Settings
    database: Database
    redis: Redis
    lifecycle: JobLifecycle
    runner: JobRunner
    dispatcher: Dispatcher
    cleanup: CleanupExecutor
    presence: redis_queue.WorkerPresence
    stop: StopFlag
    publisher: redis_queue.RqPublisher
    workspaces: WorkspaceCleaner

    def close(self) -> None:
        self.database.dispose()
        self.redis.close()


def default_registry(settings: Settings, acquisition: Handler) -> HandlerRegistry:
    """The kinds of job this deployment can do.

    An analysis job copies and lists the repository (Phase 6); Phase 7 adds what follows. In
    development only, a run created by ``app.workers.rehearse`` goes to the rehearsal stand-in,
    so the lifecycle's failure paths can still be watched.
    """

    def analysis(context: JobContext) -> None:
        if settings.rehearsal_allowed and context.claim.config.get("rehearsal") is True:
            rehearsal_handler(context)
        else:
            acquisition(context)

    return HandlerRegistry({"analysis": analysis})


def build_runtime(
    settings: Settings,
    *,
    worker_id: str | None = None,
    registry: HandlerRegistry | None = None,
    stop: StopFlag | None = None,
) -> WorkerRuntime:
    if settings.runtime_database_url is None or settings.redis_url is None:
        raise RuntimeError("a worker needs CAE_DATABASE_URL and CAE_REDIS_URL")
    worker = worker_id or process_worker_id()
    namespace = settings.redis_namespace
    database = Database(settings.runtime_database_url)
    connection = redis_queue.connect(settings.redis_url.get_secret_value())
    policy = build_job_policy(settings)
    quota = QuotaService(database, build_quota_policies(settings))
    lifecycle = JobLifecycle(database, quota, policy)
    presence = redis_queue.WorkerPresence(connection, namespace, worker)
    stop = stop or StopFlag(presence)
    queue = redis_queue.queue_for(connection, namespace, settings.queue_name)
    # RQ's own hard stop sits above the cooperative deadline and the shutdown grace.
    hard_timeout = int(policy.max_runtime.total_seconds()) + settings.shutdown_grace_seconds + 60
    publisher = redis_queue.RqPublisher(queue, job_timeout=hard_timeout)
    cleaners: dict[str, StoreCleaner] = {
        "redis": redis_queue.RedisRunCleaner(connection, namespace)
    }
    workspaces = WorkspaceCleaner(settings.workspace_directory)
    cleaners["workspace"] = workspaces
    if registry is None:
        registry = default_registry(settings, build_acquisition(settings, database))
    return WorkerRuntime(
        settings=settings,
        database=database,
        redis=connection,
        lifecycle=lifecycle,
        runner=JobRunner(lifecycle, registry, policy, worker_id=worker, stop=stop),
        dispatcher=Dispatcher(database, publisher, redelivery_after=policy.redelivery_after),
        cleanup=CleanupExecutor(database, cleaners),
        presence=presence,
        stop=stop,
        publisher=publisher,
        workspaces=workspaces,
    )


class Supervisor(threading.Thread):
    """Keeps the platform's promises while workers come and go (Doc 03 s7 and s13.2).

    Each round: publish due dispatch records, settle attempts whose worker went silent, finish
    cancellations no worker holds, and record that this worker is alive. Less often: publish jobs
    the queue seems to have lost, and run recorded deletions. A task that fails is logged and
    tried again next round; one failing task never stops the others.
    """

    SLOW_EVERY = timedelta(seconds=30)

    def __init__(self, runtime: WorkerRuntime) -> None:
        super().__init__(name="supervisor", daemon=True)
        self._runtime = runtime
        self._done = threading.Event()
        self._last_slow = 0.0

    def run(self) -> None:
        interval = self._runtime.settings.dispatch_poll_seconds
        while not self._done.is_set():
            self.round()
            self._done.wait(interval)

    def round(self) -> None:
        runtime = self._runtime
        self._safely("presence", runtime.presence.beat)
        self._safely("publish", runtime.dispatcher.publish_due)
        self._safely("recover", runtime.lifecycle.recover_lost_attempts)
        self._safely("cancellations", runtime.lifecycle.settle_orphan_cancellations)
        if time.monotonic() - self._last_slow >= self.SLOW_EVERY.total_seconds():
            self._last_slow = time.monotonic()
            self._safely("redeliver", runtime.dispatcher.redeliver_stale)
            self._safely("cleanup", runtime.cleanup.run_due)
            self._safely("workspaces", self._sweep_workspaces)

    def _sweep_workspaces(self) -> None:
        """Remove copies a killed process left behind: older than any job may run."""
        limit = self._runtime.settings.job_max_runtime_seconds + 600
        self._runtime.workspaces.sweep(older_than_seconds=limit)

    @staticmethod
    def _safely(name: str, task: Callable[[], object]) -> None:
        try:
            task()
        except Exception:
            logger.exception("supervisor task failed", extra={"task": name})

    def stop(self) -> None:
        self._done.set()
        self.join(timeout=10)
