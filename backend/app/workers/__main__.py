"""``python -m app.workers``: run a worker (ADR-0015).

Options: ``--burst`` drain the queue and exit; ``--simple`` run jobs in this process (the default
on Windows, where there is no ``fork``); ``--no-supervisor`` do not run the sweepers.

Stop it with Ctrl+C (on Windows, Ctrl+Break also works) or SIGTERM. It finishes or hands back the
running job, then exits.
"""

import argparse
import logging
import os
import shutil
import sys
from typing import Any

from rq import SimpleWorker, Worker
from rq.serializers import JSONSerializer

from app.config import load_settings
from app.integrations import redis_queue
from app.observability.logging import configure_logging
from app.workers import tasks
from app.workers.runtime import Supervisor, WorkerRuntime, build_runtime, process_worker_id

logger = logging.getLogger(__name__)


def idle_wait_seconds(configured: int | None, platform: str) -> int | None:
    """How long one blocking read of the queue may last; None keeps RQ's default.

    Windows does not interrupt a blocking read, so a Ctrl+C or Ctrl+Break is only acted on when
    the read returns: at RQ's default that is minutes (KI-36). POSIX interrupts it at once.
    """
    if configured is not None:
        return configured
    return 5 if platform == "win32" else None


def _graceful(base: type[Any], runtime: WorkerRuntime, idle_wait: int | None) -> type[Any]:
    """An RQ worker class that also tells the running job to stop when asked to shut down."""

    class GracefulWorker(base):  # type: ignore[misc]
        def handle_warm_shutdown_request(self) -> None:
            logger.warning("stop requested: handing back the running job, if any")
            runtime.stop.set()
            super().handle_warm_shutdown_request()

        def unsubscribe(self) -> None:
            """Leave RQ's command channel without waiting on its thread (KI-35).

            RQ 3.1 calls ``stop()`` with no time limit, and redis-py 8 lets that thread sleep for
            up to a minute after unsubscribing. It is a daemon thread: nothing waits for it.
            """
            thread = self.pubsub_thread
            if thread is None:
                return
            self.pubsub.unsubscribe()
            thread.stop(timeout=1.0)
            if not thread.is_alive():
                self.pubsub.close()

    if idle_wait is not None:
        GracefulWorker.dequeue_timeout = property(lambda self: idle_wait)
    return GracefulWorker


def _accept_ctrl_c() -> None:
    """Windows: a process can inherit "ignore Ctrl+C" from whatever started it (KI-36)."""
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m app.workers")
    parser.add_argument("--burst", action="store_true", help="process queued jobs, then exit")
    parser.add_argument("--simple", action="store_true", help="run jobs in this process")
    parser.add_argument("--no-supervisor", action="store_true", help="do not run the sweepers")
    args = parser.parse_args(argv)

    settings = load_settings()
    configure_logging(
        level=settings.log_level, fmt=settings.log_format, service=settings.service_name
    )
    _accept_ctrl_c()
    if shutil.which(settings.git_executable) is None:
        logger.error("git was not found: repositories cannot be copied")
    runtime = build_runtime(settings)
    worker_id = process_worker_id()
    queue = redis_queue.queue_for(runtime.redis, settings.redis_namespace, settings.queue_name)

    # Real forking (and so a killable work horse) exists only on POSIX. Windows runs jobs in the
    # worker process itself: the same code, without a separate process to kill on a timeout.
    forks = hasattr(os, "fork") and not args.simple
    base: type[Any] = Worker if forks else SimpleWorker
    idle_wait = idle_wait_seconds(settings.worker_idle_wait_seconds, sys.platform)
    worker = _graceful(base, runtime, idle_wait)(
        [queue],
        connection=runtime.redis,
        name=worker_id,
        serializer=JSONSerializer,
    )

    if not forks:
        tasks.set_shared_stop(runtime.stop)
    supervisor = None if args.no_supervisor else Supervisor(runtime)
    logger.info(
        "worker starting",
        extra={"worker_id": worker_id, "mode": "fork" if forks else "in-process"},
    )
    if supervisor is not None:
        supervisor.start()
    try:
        worker.work(burst=args.burst, with_scheduler=False)
    finally:
        runtime.stop.set()
        tasks.set_shared_stop(None)
        if supervisor is not None:
            supervisor.stop()
        runtime.presence.clear()
        runtime.close()
        logger.info("worker stopped", extra={"worker_id": worker_id})
    return 0


if __name__ == "__main__":
    sys.exit(main())
