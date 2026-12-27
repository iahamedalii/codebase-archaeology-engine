"""Running one claimed job: the handler, the heartbeat that keeps the lease, and the ending.

``JobRunner.run`` is what a queue message turns into. It is plain Python over PostgreSQL, so the
same code runs in a forked RQ work horse, in a ``SimpleWorker`` on Windows, and directly in a test.
"""

import logging
import threading
import time
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol
from uuid import UUID

from app.application.job_errors import (
    JobCancelled,
    LeaseLostError,
    PermanentJobError,
    ShutdownRequested,
    TransientJobError,
)
from app.application.job_lifecycle import ClaimedJob, JobLifecycle, JobPolicy
from app.application.parsing import AnalysisRows
from app.observability.context import correlation_id_var

logger = logging.getLogger(__name__)

# How often a busy handler asks the database whether a cancel is waiting.
POLL_INTERVAL_SECONDS = 2.0


class StopSignal(Protocol):
    """Whether the worker has been told to stop. Checked at checkpoints and on each heartbeat."""

    def requested(self) -> bool: ...


class NeverStop:
    def requested(self) -> bool:
        return False


class RunOutcome(StrEnum):
    IGNORED = "ignored"  # not claimable: a duplicate message, or not due yet
    COMPLETED = "completed"
    FAILED = "failed"  # failed for good, or queued again for another attempt
    CANCELLED = "cancelled"
    RELEASED = "released"  # the worker was stopping
    LOST = "lost"  # this worker no longer owned the attempt; it wrote nothing more
    UNSETTLED = "unsettled"  # the database could not be reached to record the ending


class JobContext:
    """What a handler is given. Every method that touches the job is fenced by the attempt."""

    def __init__(
        self,
        claim: ClaimedJob,
        lifecycle: JobLifecycle,
        stop: StopSignal,
        *,
        deadline: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.claim = claim
        self._lifecycle = lifecycle
        self._stop = stop
        self._deadline = deadline
        self._clock = clock
        self._cancel_seen = threading.Event()
        self._lease_lost = threading.Event()
        self._polled_at = clock()

    @property
    def job_id(self) -> UUID:
        return self.claim.job_id

    @property
    def run_id(self) -> UUID:
        return self.claim.run_id

    @property
    def owner_id(self) -> UUID:
        return self.claim.owner_id

    def enter_stage(self, stage: str) -> None:
        """Begin a stage. Raises ``JobCancelled`` if the user asked to stop, before any work."""
        self.checkpoint()
        if self._lifecycle.enter_stage(self.claim, stage):
            self._cancel_seen.set()
            raise JobCancelled

    def record_commit(self, commit: str) -> None:
        self._lifecycle.record_commit(self.claim, commit)

    def start_projection(self) -> None:
        self._lifecycle.start_projection(self.claim)

    def finish_projection(self, nodes: int, edges: int) -> None:
        self._lifecycle.finish_projection(self.claim, nodes, edges)

    def record_inventory(
        self,
        files: Sequence[Mapping[str, Any]],
        coverage: Mapping[str, Any],
        *,
        visibility: str | None = None,
        provider_repo_id: int | None = None,
        analysis: AnalysisRows | None = None,
    ) -> None:
        self._lifecycle.record_inventory(
            self.claim,
            files,
            coverage,
            visibility=visibility,
            provider_repo_id=provider_repo_id,
            analysis=analysis,
        )

    def poll(self) -> None:
        """A checkpoint for waiting loops: also looks for a cancel without waiting for a beat."""
        if self._clock() - self._polled_at >= POLL_INTERVAL_SECONDS:
            self._polled_at = self._clock()
            if self._lifecycle.heartbeat(self.claim):
                self._cancel_seen.set()
        self.checkpoint()

    def checkpoint(self) -> None:
        """Call between units of work. Stops the handler if it must not go on."""
        if self._lease_lost.is_set():
            raise LeaseLostError
        if self._stop.requested():
            raise ShutdownRequested
        if self._cancel_seen.is_set():
            raise JobCancelled
        if self._clock() > self._deadline:
            raise PermanentJobError("JOB_TIMEOUT", user_caused=True)

    # Used by the heartbeat thread.
    def _note_cancel(self) -> None:
        self._cancel_seen.set()

    def _note_lease_lost(self) -> None:
        self._lease_lost.set()


Handler = Callable[[JobContext], None]


@dataclass(frozen=True)
class HandlerRegistry:
    """The kinds of job this process can do. A kind with no handler fails as our fault."""

    handlers: Mapping[str, Handler]

    def get(self, kind: str) -> Handler | None:
        return self.handlers.get(kind)


class _Heartbeat(threading.Thread):
    """Renews the lease while the handler works, and notices a cancel between stages."""

    def __init__(self, context: JobContext, lifecycle: JobLifecycle, interval: float) -> None:
        super().__init__(name="job-heartbeat", daemon=True)
        self._context = context
        self._lifecycle = lifecycle
        self._interval = interval
        self._done = threading.Event()

    def run(self) -> None:
        while not self._done.wait(self._interval):
            try:
                if self._lifecycle.heartbeat(self._context.claim):
                    self._context._note_cancel()
            except LeaseLostError:
                self._context._note_lease_lost()
                return
            except Exception:
                # A database blip: try again next beat. The lease has room for several misses.
                logger.warning("heartbeat failed", exc_info=True)

    def stop(self) -> None:
        self._done.set()
        self.join(timeout=5)


class JobRunner:
    def __init__(
        self,
        lifecycle: JobLifecycle,
        registry: HandlerRegistry,
        policy: JobPolicy,
        *,
        worker_id: str,
        stop: StopSignal | None = None,
    ) -> None:
        self._lifecycle = lifecycle
        self._registry = registry
        self._policy = policy
        self._worker_id = worker_id
        self._stop = stop or NeverStop()

    def run(self, job_id: UUID) -> RunOutcome:
        claim = self._lifecycle.claim(job_id, self._worker_id)
        if claim is None:
            return RunOutcome.IGNORED
        token = correlation_id_var.set(claim.correlation_id)
        try:
            return self._work(claim)
        finally:
            correlation_id_var.reset(token)

    def _work(self, claim: ClaimedJob) -> RunOutcome:
        deadline = time.monotonic() + self._policy.max_runtime.total_seconds()
        context = JobContext(claim, self._lifecycle, self._stop, deadline=deadline)
        heartbeat = _Heartbeat(context, self._lifecycle, self._policy.heartbeat.total_seconds())
        heartbeat.start()
        log = {
            "job_id": str(claim.job_id),
            "run_id": str(claim.run_id),
            "attempt": claim.attempt_number,
            "worker_id": claim.worker_id,
        }
        logger.info("job started", extra=log)
        try:
            handler = self._registry.get(claim.kind)
            if handler is None:
                raise PermanentJobError("PIPELINE_NOT_AVAILABLE", user_caused=False)
            handler(context)
            heartbeat.stop()
            self._lifecycle.succeed(claim)
            logger.info("job completed", extra=log)
            return RunOutcome.COMPLETED
        except LeaseLostError:
            logger.warning("job lost its lease; stopping without writing", extra=log)
            return RunOutcome.LOST
        except JobCancelled:
            return self._settle(
                self._lifecycle.acknowledge_cancel, claim, RunOutcome.CANCELLED, log
            )
        except ShutdownRequested:
            return self._settle(self._lifecycle.release, claim, RunOutcome.RELEASED, log)
        except Exception as error:
            if not isinstance(error, PermanentJobError | TransientJobError):
                logger.exception("job raised an unexpected error", extra=log)
            return self._fail(claim, error, log)
        finally:
            heartbeat.stop()

    def _settle(
        self,
        ending: Callable[[ClaimedJob], None],
        claim: ClaimedJob,
        outcome: RunOutcome,
        log: Mapping[str, object],
    ) -> RunOutcome:
        try:
            ending(claim)
        except LeaseLostError:
            return RunOutcome.LOST
        except Exception:
            # Could not reach the database. The lease runs out and recovery settles the attempt.
            logger.exception("could not record how the job ended", extra=log)
            return RunOutcome.UNSETTLED
        logger.info("job %s", outcome.value, extra=log)
        return outcome

    def _fail(
        self, claim: ClaimedJob, error: BaseException, log: Mapping[str, object]
    ) -> RunOutcome:
        try:
            failure = self._lifecycle.fail(claim, error)
        except LeaseLostError:
            return RunOutcome.LOST
        except Exception:
            logger.exception("could not record how the job ended", extra=log)
            return RunOutcome.UNSETTLED
        logger.warning("job failed", extra={**log, "code": failure.code})
        return RunOutcome.FAILED
