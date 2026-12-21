"""The function a queue message runs. RQ imports it by name: ``app.workers.tasks.run_job``."""

import logging
from collections.abc import Callable
from uuid import UUID

from app.config import load_settings
from app.workers.runtime import WorkerRuntime, build_runtime

logger = logging.getLogger(__name__)

# Tests, and the in-process worker, replace how a runtime is built. Production leaves this alone.
_runtime_factory: Callable[[], WorkerRuntime] | None = None


def set_runtime_factory(factory: Callable[[], WorkerRuntime] | None) -> None:
    global _runtime_factory
    _runtime_factory = factory


def run_job(job_id: str, correlation_id: str | None = None) -> str:
    """Run the job a message names. Returns the outcome (RQ discards it; it is only for logs).

    A fresh database connection pool is built for each message, inside whichever process runs it:
    a forked work horse must not share its parent's connections.
    """
    del correlation_id  # the job row carries it; the message copy is only for tracing a queue
    runtime = _runtime_factory() if _runtime_factory is not None else build_runtime(load_settings())
    try:
        return runtime.runner.run(UUID(job_id)).value
    finally:
        if _runtime_factory is None:
            runtime.close()
