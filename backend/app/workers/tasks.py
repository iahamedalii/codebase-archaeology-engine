"""The function a queue message runs. RQ imports it by name: ``app.workers.tasks.run_job``."""

import logging
from collections.abc import Callable
from uuid import UUID

from app.config import load_settings
from app.workers.runtime import StopFlag, WorkerRuntime, build_runtime

logger = logging.getLogger(__name__)

# Tests, and the in-process worker, replace how a runtime is built. Production leaves this alone.
_runtime_factory: Callable[[], WorkerRuntime] | None = None


def set_runtime_factory(factory: Callable[[], WorkerRuntime] | None) -> None:
    global _runtime_factory
    _runtime_factory = factory


# The in-process worker's own stop flag, so the job it runs sees a stop request directly.
_shared_stop: StopFlag | None = None


def set_shared_stop(stop: StopFlag | None) -> None:
    global _shared_stop
    _shared_stop = stop


def run_job(job_id: str, correlation_id: str | None = None) -> str:
    """Run the job a message names. Returns the outcome (RQ discards it; it is only for logs).

    A fresh database connection pool is built for each message, inside whichever process runs it:
    a forked work horse must not share its parent's connections.
    """
    del correlation_id  # the job row carries it; the message copy is only for tracing a queue
    if _runtime_factory is not None:
        runtime = _runtime_factory()
    else:
        runtime = build_runtime(load_settings(), stop=_shared_stop)
    try:
        return runtime.runner.run(UUID(job_id)).value
    finally:
        if _runtime_factory is None:
            runtime.close()
