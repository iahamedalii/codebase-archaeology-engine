"""``GET /api/v1/users/me``: the caller's own account (Doc 04 s7)."""

from flask import Blueprint, Response, jsonify

from app.api.auth import current_account, require_account

bp = Blueprint("users", __name__)


@bp.get("/users/me")
@require_account
def me() -> Response:
    account = current_account()
    return jsonify(
        {
            "id": str(account.id),
            "email": account.email,
            "display_name": account.display_name,
            "provider": account.provider,
            "status": account.status,
            "created_at": account.created_at.isoformat(),
        }
    )
