"""``GET /api/v1/usage``: the caller's quota and their own ledger entries (ADR-0005 clause 9)."""

from flask import Blueprint, Response, jsonify

from app.api.auth import current_account, require_account
from app.api.context import get_settings
from app.api.v1.common import require_services

bp = Blueprint("usage", __name__)


@bp.get("/usage")
@require_account
def usage() -> Response:
    overview = require_services().usage.overview(current_account())
    quota = overview.quota
    return jsonify(
        {
            "submission_enabled": get_settings().analysis_submission_enabled,
            "analyses": {
                "limit": quota.limit,
                "used": quota.used,
                "remaining": quota.remaining,
                "window_hours": overview.window_hours,
                "next_available_at": None
                if quota.next_available_at is None
                else quota.next_available_at.isoformat(),
            },
            "entries": [
                {
                    "id": str(entry.id),
                    "kind": entry.kind,
                    "reason": entry.reason,
                    "analysis_id": str(entry.analysis_id),
                    "created_at": entry.created_at.isoformat(),
                }
                for entry in overview.entries
            ],
        }
    )
