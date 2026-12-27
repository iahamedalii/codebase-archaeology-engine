"""A run's graph: the most connected files, one node's neighbourhood, and rebuilding it (Doc 04
s7, ADR-0019). Reads are bounded; a graph that is not validated is reported, never served.
"""

from dataclasses import asdict
from uuid import UUID

from flask import Blueprint, Response, jsonify, request

from app.api.auth import current_account, require_account
from app.api.errors import ApiError
from app.api.v1.common import job_url, json_response, require_services
from app.application.graph_queries import (
    DEFAULT_EXPAND_NODES,
    DEFAULT_OVERVIEW_FILES,
    DIRECTION_BOTH,
    GraphView,
)

bp = Blueprint("graph", __name__)


def _number(name: str, default: int) -> int:
    raw = request.args.get(name)
    if raw is None:
        return default
    if not raw.isdigit() or len(raw) > 6:
        raise _bad(name)
    return int(raw)


def _bad(name: str) -> ApiError:
    return ApiError("INVALID_REQUEST", f"{name} is not valid.", 400, {"fields": [name]})


def _view(view: GraphView) -> Response:
    body = asdict(view)
    for node in body["nodes"]:
        node["id"] = str(node["id"])
    return jsonify(body)


@bp.get("/analyses/<uuid:analysis_id>/graph")
@require_account
def overview(analysis_id: UUID) -> Response:
    return _view(
        require_services().graph.overview(
            current_account(), analysis_id, limit=_number("limit", DEFAULT_OVERVIEW_FILES)
        )
    )


@bp.get("/analyses/<uuid:analysis_id>/graph/expand")
@require_account
def expand(analysis_id: UUID) -> Response:
    try:
        node_id = UUID(request.args.get("node_id", ""))
    except ValueError as error:
        raise _bad("node_id") from error
    types = request.args.get("types")
    return _view(
        require_services().graph.expand(
            current_account(),
            analysis_id,
            node_id,
            direction=request.args.get("direction", DIRECTION_BOTH),
            types=None if types is None else types.split(","),
            depth=_number("depth", 1),
            limit=_number("limit", DEFAULT_EXPAND_NODES),
        )
    )


@bp.post("/analyses/<uuid:analysis_id>/graph/retry")
@require_account
def retry(analysis_id: UUID) -> Response:
    result = require_services().graph.retry(current_account(), analysis_id)
    body = {
        "accepted": result.accepted,
        "job_id": str(result.job_id),
        "status_url": job_url(result.job_id),
    }
    return json_response(body, 202)
