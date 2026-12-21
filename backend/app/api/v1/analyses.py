"""Analyses: submit, read, retry, delete (Doc 04 s7). Cancelling and status are under ``/jobs``.

Submitting is built and tested but off unless ``CAE_ANALYSIS_SUBMISSION_ENABLED`` is set: until
Phase 6 there is nothing real for a run to do, and a production deployment must not offer it.
"""

from uuid import UUID

from flask import Blueprint, Response, jsonify, request

from app.api.auth import current_account, require_account
from app.api.context import get_settings
from app.api.errors import ApiError
from app.api.v1.common import job_url, json_response, require_services, run_json
from app.api.validation import RequestModel, idempotency_key, read_body
from app.application.analyses import RepositoryRef, Revision, SubmissionOutcome
from app.application.errors import SubmissionUnavailableError

bp = Blueprint("analyses", __name__)


class RepositoryBody(RequestModel):
    owner: str
    name: str


class RevisionBody(RequestModel):
    type: str = "default_branch"
    name: str | None = None


class SubmitBody(RequestModel):
    repository: RepositoryBody
    revision: RevisionBody = RevisionBody()
    reanalyze: bool = False


def _accepted(outcome: SubmissionOutcome, run_id: UUID, job_id: UUID | None) -> Response:
    body = {
        "outcome": outcome.value,
        "analysis_id": str(run_id),
        "job_id": None if job_id is None else str(job_id),
        "status_url": None if job_id is None else job_url(job_id),
        "analysis_url": f"/api/v1/analyses/{run_id}",
    }
    # An analysis that already exists is opened, not started again: 200, not 202.
    status = 200 if outcome is SubmissionOutcome.ALREADY_COMPLETED else 202
    return json_response(body, status)


@bp.post("/analyses")
@require_account
def submit() -> Response:
    if not get_settings().analysis_submission_enabled:
        raise SubmissionUnavailableError
    body = read_body(SubmitBody)
    result = require_services().analyses.submit(
        current_account(),
        RepositoryRef(body.repository.owner, body.repository.name),
        Revision(body.revision.type, body.revision.name),
        idempotency_key=idempotency_key(),
        reanalyze=body.reanalyze,
    )
    return _accepted(result.outcome, result.run_id, result.job_id)


@bp.get("/analyses")
@require_account
def list_analyses() -> Response:
    raw = request.args.get("limit", "50")
    if not raw.isdigit():
        raise ApiError(
            "INVALID_REQUEST", "limit must be a whole number.", 400, {"fields": ["limit"]}
        )
    runs = require_services().analyses.list_runs(current_account(), limit=int(raw))
    return jsonify({"items": [run_json(run) for run in runs]})


@bp.get("/analyses/<uuid:analysis_id>")
@require_account
def get_analysis(analysis_id: UUID) -> Response:
    return jsonify(run_json(require_services().analyses.get_run(current_account(), analysis_id)))


@bp.post("/analyses/<uuid:analysis_id>/retry")
@require_account
def retry(analysis_id: UUID) -> Response:
    if not get_settings().analysis_submission_enabled:
        raise SubmissionUnavailableError
    result = require_services().analyses.retry(
        current_account(), analysis_id, idempotency_key=idempotency_key()
    )
    return _accepted(result.outcome, result.run_id, result.job_id)


@bp.delete("/analyses/<uuid:analysis_id>")
@require_account
def delete(analysis_id: UUID) -> Response:
    cleanup_id = require_services().deletion.delete_run(current_account(), analysis_id)
    # Hidden at once; the worker removes the data afterwards, so the request is accepted, not done.
    return json_response({"cleanup_id": str(cleanup_id)}, 202)
