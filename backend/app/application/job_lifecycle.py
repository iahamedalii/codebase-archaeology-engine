"""The job lifecycle (ADR-0015, Doc 03 s7, s12 and s13): claim, work, finish, retry, recover.

PostgreSQL says what state a job is in; a worker only ever changes it with a compare-and-set, and
each ending is one transaction that also settles the run's status and the quota. Lock order is
always account, then run, then job, then attempt, so settling never deadlocks with a submission or
a deletion.

A graph job (ADR-0019) shares the machinery (claim, lease, retry, recovery) and nothing else: its
ending settles the run's graph record, never the run's status or the quota. When an analysis job
succeeds, the graph job is queued in the same transaction.

State machine (``queued`` is also where a retry waits for its delay):

    queued -> running -> completed
                      -> failed
                      -> queued            (transient failure, attempts left; or a lost worker)
                      -> cancel_requested -> cancelled
    queued -> cancel_requested -> cancelled
"""

import logging
import random
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import timedelta
from typing import Any
from uuid import UUID

from sqlalchemy.orm import Session

from app.analysis.graph import PROJECTION_VERSION
from app.application.job_errors import (
    LeaseLostError,
    PermanentJobError,
    TransientJobError,
)
from app.application.parsing import AnalysisRows, excerpt_coverage
from app.application.quota import QuotaService
from app.persistence import files as file_rows
from app.persistence import graph, jobs, results
from app.persistence.database import Database
from app.persistence.models import (
    CORE_CANCELLED,
    CORE_COMPLETED,
    CORE_FAILED,
    ERROR_JOB_TIMEOUT,
    ERROR_WORKER_LOST,
    ERROR_WORKER_SHUTDOWN,
    JOB_KIND_GRAPH,
    JOB_STAGES,
    REASON_CANCELLED_BEFORE_PARSING,
    REASON_FAILED_BEFORE_PARSING,
    REASON_PLATFORM_FAILURE,
)
from app.persistence.users import lock_by_id

logger = logging.getLogger(__name__)

INTERNAL_ERROR_CODE = "INTERNAL_ERROR"
STAGE_PARSING = "parsing"
STAGE_GRAPH = "graph_projection"
GRAPH_CANCELLED = "GRAPH_CANCELLED"


@dataclass(frozen=True)
class JobPolicy:
    """Timing and limits, from configuration. The only place the numbers are read."""

    lease: timedelta
    heartbeat: timedelta
    max_runtime: timedelta
    retry_base: timedelta
    retry_max: timedelta
    redelivery_after: timedelta


@dataclass(frozen=True)
class ClaimedJob:
    job_id: UUID
    run_id: UUID
    owner_id: UUID
    kind: str
    attempt_id: UUID
    attempt_number: int
    max_attempts: int
    correlation_id: str | None
    worker_id: str
    # The run's stored configuration, read once at claim time. Handlers take their options from it.
    config: Mapping[str, object]


@dataclass(frozen=True)
class Failure:
    """What a failure means, reduced to the three questions the lifecycle asks."""

    code: str
    transient: bool  # worth another attempt
    user_caused: bool  # decides the refund once the job has failed for good


def classify(error: BaseException) -> Failure:
    if isinstance(error, TransientJobError):
        return Failure(error.code, transient=True, user_caused=False)
    if isinstance(error, PermanentJobError):
        return Failure(error.code, transient=False, user_caused=error.user_caused)
    # An exception nobody planned for is a defect in the platform: do not retry it, and do not
    # charge the user for it.
    return Failure(INTERNAL_ERROR_CODE, transient=False, user_caused=False)


class JobLifecycle:
    def __init__(
        self,
        database: Database,
        quota: QuotaService,
        policy: JobPolicy,
        *,
        rng: random.Random | None = None,
        project_graphs: bool = False,
    ) -> None:
        self._database = database
        self._quota = quota
        self._policy = policy
        self._rng = rng or random.Random()  # noqa: S311 - retry jitter, not security
        # True when a graph database is configured: a finished analysis then queues its graph.
        self._project_graphs = project_graphs

    # --- the worker's side ------------------------------------------------------------------

    def claim(self, job_id: UUID, worker_id: str) -> ClaimedJob | None:
        """Take a queued job. None when it is not claimable: a duplicate message, or too early."""
        with self._database.transaction() as session:
            row = jobs.claim_job(session, job_id)
            if row is None:
                return None
            if row.kind == JOB_KIND_GRAPH:
                owner_id = graph.projectable_owner(session, row.run_id)
                if owner_id is None:
                    # Deleted since it was queued: nothing to build, and nothing to redeliver.
                    jobs.finish_job(session, row.id, state="cancelled", error_code=None)
                    return None
                jobs.set_stage(session, row.id, STAGE_GRAPH)
            else:
                owner_id = jobs.start_run(session, row.run_id)
            if owner_id is None:
                # The run cannot run (it is over or gone). Leave the job as it was.
                session.rollback()
                logger.error("claimed job has no runnable run", extra={"job_id": str(job_id)})
                return None
            number = jobs.next_attempt_number(session, row.id)
            attempt_id = jobs.open_attempt(
                session,
                job_id=row.id,
                number=number,
                worker_id=worker_id,
                lease=self._policy.lease,
            )
            return ClaimedJob(
                job_id=row.id,
                run_id=row.run_id,
                owner_id=owner_id,
                kind=row.kind,
                attempt_id=attempt_id,
                attempt_number=number,
                max_attempts=row.max_attempts,
                correlation_id=row.correlation_id,
                worker_id=worker_id,
                config=jobs.run_config(session, row.run_id),
            )

    def heartbeat(self, claim: ClaimedJob) -> bool:
        """Renew the lease. Says whether a cancel was requested; raises if the lease is lost."""
        with self._database.transaction() as session:
            if not jobs.renew_lease(session, claim.attempt_id, self._policy.lease):
                raise LeaseLostError
            return jobs.job_state(session, claim.job_id) == "cancel_requested"

    def enter_stage(self, claim: ClaimedJob, stage: str) -> bool:
        """Begin a stage. Returns True, without changing anything, if a cancel is waiting."""
        if stage not in JOB_STAGES or stage == "queued":
            raise ValueError(f"not a stage a worker can enter: {stage!r}")
        with self._database.transaction() as session:
            if not jobs.renew_lease(session, claim.attempt_id, self._policy.lease):
                raise LeaseLostError
            if jobs.job_state(session, claim.job_id) == "cancel_requested":
                return True
            if not jobs.set_stage(session, claim.job_id, stage):
                raise LeaseLostError
            if stage == STAGE_PARSING:
                # From here a failure is charged: parsing is where the platform's work begins.
                jobs.mark_parsing_started(session, claim.run_id)
            return False

    def record_commit(self, claim: ClaimedJob, commit: str) -> None:
        with self._database.transaction() as session:
            if not jobs.renew_lease(session, claim.attempt_id, self._policy.lease):
                raise LeaseLostError
            if not jobs.record_commit(session, claim.run_id, commit):
                raise LeaseLostError

    def record_inventory(
        self,
        claim: ClaimedJob,
        files: Sequence[Mapping[str, Any]],
        coverage: Mapping[str, Any],
        *,
        visibility: str | None = None,
        provider_repo_id: int | None = None,
        analysis: AnalysisRows | None = None,
    ) -> None:
        """Store what the commit contains and what was found in it, all of it or none of it."""
        with self._database.transaction() as session:
            lock_by_id(session, claim.owner_id)
            if not jobs.renew_lease(session, claim.attempt_id, self._policy.lease):
                raise LeaseLostError
            source_id = jobs.run_source_id(session, claim.run_id)
            if source_id is None:
                raise LeaseLostError
            file_rows.insert_files(session, claim.run_id, files)
            if analysis is not None:
                coverage = {**coverage, **_store_analysis(session, claim, analysis)}
            file_rows.set_coverage(session, claim.run_id, coverage)
            if visibility is not None and provider_repo_id is not None:
                file_rows.set_source_facts(
                    session, source_id, visibility=visibility, provider_repo_id=provider_repo_id
                )

    def start_projection(self, claim: ClaimedJob) -> None:
        with self._database.transaction() as session:
            if not jobs.renew_lease(session, claim.attempt_id, self._policy.lease):
                raise LeaseLostError
            graph.set_projection(session, claim.run_id, PROJECTION_VERSION, status=graph.WRITING)

    def finish_projection(self, claim: ClaimedJob, nodes: int, edges: int) -> None:
        """Only the holder of the attempt may call a graph validated."""
        with self._database.transaction() as session:
            if not jobs.renew_lease(session, claim.attempt_id, self._policy.lease):
                raise LeaseLostError
            graph.set_projection(
                session,
                claim.run_id,
                PROJECTION_VERSION,
                status=graph.VALIDATED,
                node_count=nodes,
                edge_count=edges,
                reset_repairs=True,
            )

    def succeed(self, claim: ClaimedJob) -> None:
        with self._database.transaction() as session:
            lock_by_id(session, claim.owner_id)
            if claim.kind == JOB_KIND_GRAPH:
                self._close(session, claim, outcome="succeeded", code=None)
                if not jobs.finish_job(session, claim.job_id, state="completed", error_code=None):
                    raise LeaseLostError
                return
            if not jobs.has_commit(session, claim.run_id):
                # A run is only complete when it says which commit it analysed.
                raise PermanentJobError("NO_COMMIT_RECORDED", user_caused=False)
            self._close(session, claim, outcome="succeeded", code=None)
            if not jobs.finish_job(session, claim.job_id, state="completed", error_code=None):
                raise LeaseLostError
            jobs.set_run_status(session, claim.run_id, CORE_COMPLETED, completed=True)
            if self._project_graphs:
                graph.set_projection(
                    session, claim.run_id, PROJECTION_VERSION, status=graph.PENDING
                )
                graph.add_graph_job(
                    session,
                    claim.run_id,
                    max_attempts=claim.max_attempts,
                    correlation_id=claim.correlation_id,
                )

    def acknowledge_cancel(self, claim: ClaimedJob) -> None:
        with self._database.transaction() as session:
            lock_by_id(session, claim.owner_id)
            self._close(session, claim, outcome="cancelled", code=None)
            self._cancel(session, claim.job_id, claim.run_id, via_attempt=True)

    def release(self, claim: ClaimedJob) -> None:
        """Give the job back because the worker is stopping. It does not use up an attempt."""
        with self._database.transaction() as session:
            lock_by_id(session, claim.owner_id)
            self._close(session, claim, outcome="abandoned", code=ERROR_WORKER_SHUTDOWN)
            if jobs.job_state(session, claim.job_id) == "cancel_requested":
                self._cancel(session, claim.job_id, claim.run_id, via_attempt=True)
                return
            if not jobs.requeue_job(
                session, claim.job_id, delay=timedelta(0), error_code=ERROR_WORKER_SHUTDOWN
            ):
                raise LeaseLostError
            jobs.add_outbox(session, claim.job_id)

    def fail(self, claim: ClaimedJob, error: BaseException) -> Failure:
        failure = classify(error)
        with self._database.transaction() as session:
            lock_by_id(session, claim.owner_id)
            self._close(session, claim, outcome="failed", code=failure.code)
            self._settle_failure(session, claim.job_id, claim.run_id, failure)
        return failure

    # --- the supervisor's side --------------------------------------------------------------

    def recover_lost_attempts(self, *, limit: int = 20) -> int:
        """Settle attempts whose worker stopped renewing its lease (a crash, a hard kill).

        Each one is its own transaction, so one bad row cannot hold up the others.
        """
        with self._database.transaction() as session:
            found = jobs.expired_attempts(session, limit=limit)
        settled = 0
        for lost in found:
            try:
                with self._database.transaction() as session:
                    lock_by_id(session, lost.owner_id)
                    overran = jobs.attempt_overran(
                        session, lost.attempt_id, max_runtime=self._policy.max_runtime
                    )
                    code = ERROR_JOB_TIMEOUT if overran else ERROR_WORKER_LOST
                    if not jobs.close_attempt(
                        session, lost.attempt_id, outcome="abandoned", error_code=code
                    ):
                        continue  # someone else settled it first
                    failure = (
                        Failure(code, transient=False, user_caused=True)
                        if overran
                        else Failure(code, transient=True, user_caused=False)
                    )
                    self._settle_failure(session, lost.job_id, lost.run_id, failure)
                settled += 1
                logger.warning(
                    "recovered a lost attempt",
                    extra={"job_id": str(lost.job_id), "attempt_id": str(lost.attempt_id)},
                )
            except Exception:
                logger.exception("could not recover a lost attempt")
        return settled

    def settle_orphan_cancellations(self, *, limit: int = 20) -> int:
        """Finish cancels requested while no worker held the job (queued, or its worker died)."""
        with self._database.transaction() as session:
            found = jobs.orphan_cancellations(session, limit=limit)
        settled = 0
        for job_id, run_id, owner_id in found:
            try:
                with self._database.transaction() as session:
                    lock_by_id(session, owner_id)
                    self._cancel(session, job_id, run_id, via_attempt=False)
                settled += 1
            except Exception:
                logger.exception("could not settle a cancellation")
        return settled

    # --- shared endings ---------------------------------------------------------------------

    def _close(
        self, session: Session, claim: ClaimedJob, *, outcome: str, code: str | None
    ) -> None:
        if not jobs.close_attempt(session, claim.attempt_id, outcome=outcome, error_code=code):
            raise LeaseLostError  # the attempt was already ended by someone else: write nothing

    def _cancel(self, session: Session, job_id: UUID, run_id: UUID, *, via_attempt: bool) -> None:
        ended = (
            jobs.finish_job(session, job_id, state="cancelled", error_code=None)
            if via_attempt
            else jobs.finish_orphan_cancellation(session, job_id)
        )
        if not ended:
            raise LeaseLostError
        if self._is_graph_job(session, job_id):
            record = graph.find_projection(session, run_id, PROJECTION_VERSION)
            if record is None or record.status != graph.VALIDATED:
                graph.set_projection(
                    session,
                    run_id,
                    PROJECTION_VERSION,
                    status=graph.FAILED,
                    error_code=GRAPH_CANCELLED,
                )
            return
        jobs.set_run_status(session, run_id, CORE_CANCELLED)
        if not jobs.parsing_started(session, run_id):
            self._quota.refund_within(session, run_id, REASON_CANCELLED_BEFORE_PARSING)

    def _settle_failure(
        self, session: Session, job_id: UUID, run_id: UUID, failure: Failure
    ) -> None:
        """Decide a failed attempt's consequence and apply it, in the caller's transaction."""
        if jobs.job_state(session, job_id) == "cancel_requested":
            # Whatever went wrong, the user wanted it stopped: it ends as cancelled.
            self._cancel(session, job_id, run_id, via_attempt=True)
            return
        if failure.transient and jobs.attempts_used(session, job_id) < self._max_attempts(
            session, job_id
        ):
            delay = self._backoff(jobs.attempts_used(session, job_id))
            if not jobs.requeue_job(session, job_id, delay=delay, error_code=failure.code):
                raise LeaseLostError
            jobs.add_outbox(session, job_id, delay=delay)
            if self._is_graph_job(session, job_id):
                graph.set_projection(
                    session,
                    run_id,
                    PROJECTION_VERSION,
                    status=graph.PENDING,
                    error_code=failure.code,
                )
            return
        if not jobs.finish_job(session, job_id, state="failed", error_code=failure.code):
            raise LeaseLostError
        if self._is_graph_job(session, job_id):
            graph.set_projection(
                session, run_id, PROJECTION_VERSION, status=graph.FAILED, error_code=failure.code
            )
            return
        jobs.set_run_status(session, run_id, CORE_FAILED)
        reason = self._refund_reason(session, run_id, failure)
        if reason is not None:
            self._quota.refund_within(session, run_id, reason)

    def _refund_reason(self, session: Session, run_id: UUID, failure: Failure) -> str | None:
        if not failure.user_caused:
            return REASON_PLATFORM_FAILURE  # always returned, never capped
        if jobs.parsing_started(session, run_id):
            return None  # the platform did real work: the failure stays charged
        return REASON_FAILED_BEFORE_PARSING

    def _is_graph_job(self, session: Session, job_id: UUID) -> bool:
        job = jobs.find_job(session, job_id)
        return job is not None and job.kind == JOB_KIND_GRAPH

    def _max_attempts(self, session: Session, job_id: UUID) -> int:
        job = jobs.find_job(session, job_id)
        return 1 if job is None else job.max_attempts

    def _backoff(self, attempts_used: int) -> timedelta:
        """Exponential, capped, with jitter so retries from many jobs do not arrive together."""
        exponent = max(attempts_used - 1, 0)
        ceiling = min(self._policy.retry_max, self._policy.retry_base * (2**exponent))
        jittered: timedelta = ceiling * self._rng.uniform(0.5, 1.0)
        return jittered


def _store_analysis(session: Session, claim: ClaimedJob, analysis: AnalysisRows) -> dict[str, Any]:
    """Write symbols, imports and excerpts; returns the excerpts' coverage.

    Under the account lock the caller holds, so two runs cannot both take the last of the
    account's excerpt allowance.
    """
    ids = results.file_ids(session, claim.run_id)

    def with_file(row: Mapping[str, Any]) -> dict[str, Any]:
        stored = {key: value for key, value in row.items() if key not in ("path", "target_path")}
        stored.update(run_id=claim.run_id, file_id=ids[row["path"]])
        if "target_path" in row:
            stored["target_file_id"] = (
                None if row["target_path"] is None else ids[row["target_path"]]
            )
        return stored

    results.insert_symbols(session, map(with_file, analysis.symbols))
    results.insert_imports(session, map(with_file, analysis.imports))
    remaining = analysis.max_user_snippet_bytes - results.snippet_bytes_of_owner(
        session, claim.owner_id, without_run=claim.run_id
    )
    kept: list[Mapping[str, Any]] = []
    for snippet in analysis.snippets:
        if snippet["byte_size"] <= remaining:
            kept.append(snippet)
            remaining -= snippet["byte_size"]
    results.insert_snippets(session, map(with_file, kept))
    return excerpt_coverage(analysis.snippets, kept, analysis.eligible_documents)
