"""Job status and cancellation (Doc 04 s7.2 and s7.3)."""

from uuid import UUID

from flask import Blueprint, Response, jsonify

from app.api.auth import current_account, require_account
from app.api.v1.common import job_json, json_response, require_services

bp = Blueprint("jobs", __name__)


@bp.get("/jobs/<uuid:job_id>")
@require_account
def get_job(job_id: UUID) -> Response:
    return jsonify(job_json(require_services().jobs.get_status(current_account(), job_id)))


@bp.post("/jobs/<uuid:job_id>/cancel")
@require_account
def cancel_job(job_id: UUID) -> Response:
    """Idempotent. 202 means "asked", never "stopped": the worker ends the job at a checkpoint."""
    result = require_services().jobs.request_cancel(current_account(), job_id)
    return json_response(job_json(result.status), 202 if result.accepted else 200)
