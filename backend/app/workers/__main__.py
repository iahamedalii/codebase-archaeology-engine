"""``python -m app.workers``: run a worker (ADR-0015).

Options: ``--burst`` drain the queue and exit; ``--simple`` run jobs in this process (the default
on Windows, where there is no ``fork``); ``--no-supervisor`` do not run the sweepers.

Stop it with Ctrl+C or SIGTERM. It finishes or hands back the running job, then exits.
"""

import argparse
import logging
import os
import sys
from typing import Any

from rq import SimpleWorker, Worker
from rq.serializers import JSONSerializer

from app.config import load_settings
from app.integrations import redis_queue
from app.observability.logging import configure_logging
from app.workers.runtime import Supervisor, WorkerRuntime, build_runtime, process_worker_id

logger = logging.getLogger(__name__)


def _graceful(base: type[Any], runtime: WorkerRuntime) -> type[Any]:
    """An RQ worker class that also tells the running job to stop when asked to shut down."""

    class GracefulWorker(base):  # type: ignore[misc]
        def handle_warm_shutdown_request(self) -> None:
            runtime.stop.set()
            super().handle_warm_shutdown_request()

    return GracefulWorker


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
    runtime = build_runtime(settings)
    worker_id = process_worker_id()
    queue = redis_queue.queue_for(runtime.redis, settings.redis_namespace, settings.queue_name)

    # Real forking (and so a killable work horse) exists only on POSIX. Windows runs jobs in the
    # worker process itself: the same code, without a separate process to kill on a timeout.
    forks = hasattr(os, "fork") and not args.simple
    base: type[Any] = Worker if forks else SimpleWorker
    worker = _graceful(base, runtime)(
        [queue],
        connection=runtime.redis,
        name=worker_id,
        serializer=JSONSerializer,
    )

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
        if supervisor is not None:
            supervisor.stop()
        runtime.presence.clear()
        runtime.close()
        logger.info("worker stopped", extra={"worker_id": worker_id})
    return 0


if __name__ == "__main__":
    sys.exit(main())
