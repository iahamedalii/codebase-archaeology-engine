"""A development-only stand-in for the analysis pipeline, so the job lifecycle can be watched.

It is registered only when ``CAE_ENV=development`` (``Settings.rehearsal_allowed``), and it only
accepts runs that were created as rehearsals (``config.rehearsal``), which only a development API
creates. It does no analysis and produces no data. It walks the real stages, checks for a cancel
and a stop request as a real handler must, and ends the run with the all-zero commit hash (a hash
Git can never produce) so a rehearsal can never be mistaken for a real analysis.

This is tracked scaffolding: Phases 6 and 7 replace it with the real pipeline (KI-27).
"""

import time

from app.application.job_errors import PermanentJobError, TransientJobError
from app.application.job_runner import JobContext

REHEARSAL_COMMIT = "0" * 40
STAGES = ("acquiring", "inventory", "parsing", "analysis", "persistence", "cleanup")
OUTCOMES = ("complete", "fail_transient", "fail_permanent", "hang")
MAX_STAGE_SECONDS = 10.0
TICK = 0.2


def rehearsal_handler(context: JobContext) -> None:
    config = context.claim.config
    if config.get("rehearsal") is not True:
        raise PermanentJobError("PIPELINE_NOT_AVAILABLE", user_caused=False)
    outcome = str(config.get("outcome", "complete"))
    if outcome not in OUTCOMES:
        raise PermanentJobError("INVALID_REHEARSAL", user_caused=False)
    raw_seconds = config.get("stage_seconds", 1.0)
    seconds = (
        min(max(float(raw_seconds), 0.0), MAX_STAGE_SECONDS)
        if isinstance(raw_seconds, int | float)
        else 1.0
    )

    for stage in STAGES:
        context.enter_stage(stage)
        if stage == "parsing" and outcome == "fail_transient":
            raise TransientJobError("REHEARSAL_TRANSIENT")
        if stage == "parsing" and outcome == "fail_permanent":
            raise PermanentJobError("REHEARSAL_PERMANENT", user_caused=True)
        _work(context, seconds, hang=outcome == "hang" and stage == "analysis")
    context.record_commit(REHEARSAL_COMMIT)


def _work(context: JobContext, seconds: float, *, hang: bool) -> None:
    """Pretend to work, checking for a cancel or stop between short ticks."""
    deadline = time.monotonic() + seconds
    while hang or time.monotonic() < deadline:
        context.checkpoint()
        time.sleep(TICK)
