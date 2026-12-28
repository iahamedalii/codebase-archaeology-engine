"""Shared pieces of the v1 endpoints: the services, and how results become JSON."""

from uuid import UUID

from flask import Response, jsonify

from app.api.context import get_services
from app.api.errors import ApiError
from app.application.analyses import RunSummary
from app.application.jobs import JobStatus
from app.application.services import ApiServices


def require_services() -> ApiServices:
    services = get_services()
    if services is None:
        raise ApiError(
            "SERVICE_NOT_CONFIGURED", "This feature is not configured on this server.", 503
        )
    return services


def job_url(job_id: UUID) -> str:
    return f"/api/v1/jobs/{job_id}"


def _iso(moment: object) -> str | None:
    return None if moment is None else moment.isoformat()  # type: ignore[attr-defined]


def run_json(run: RunSummary, *, submission_enabled: bool) -> dict[str, object]:
    return {
        "id": str(run.id),
        "repository_source_id": str(run.source_id),
        "revision": {"type": run.revision_type, "name": run.revision_name},
        "resolved_commit": run.resolved_commit,
        "repository": run.repository,
        "coverage": None if run.coverage is None else dict(run.coverage),
        "engine_version": run.engine_version,
        "status": run.core_status,
        "retry_of": None if run.retry_of_run_id is None else str(run.retry_of_run_id),
        "created_at": _iso(run.created_at),
        "job_id": None if run.job_id is None else str(run.job_id),
        "job_state": run.job_state,
        "graph_status": run.graph_status,
        "graph_error_code": run.graph_error_code,
        "availability": run.availability,
        "visibility": run.visibility,
        # Retrying is a submission, so it is offered only where submitting is allowed.
        "can_retry": run.can_retry and submission_enabled,
    }


def job_json(job: JobStatus) -> dict[str, object]:
    return {
        "id": str(job.id),
        "analysis_id": str(job.analysis_id),
        "state": job.state,
        "stage": job.stage,
        "progress": job.progress,
        "cancel_requested": job.cancel_requested,
        "attempt": job.attempt,
        "max_attempts": job.max_attempts,
        "started_at": _iso(job.started_at),
        "updated_at": _iso(job.updated_at),
        "finished_at": _iso(job.finished_at),
        "retry_at": _iso(job.retry_at),
        "failure": None
        if job.failure is None
        else {"code": job.failure.code, "message": job.failure.message},
        "correlation_id": job.correlation_id,
    }


def json_response(body: object, status: int = 200) -> Response:
    response = jsonify(body)
    response.status_code = status
    return response
