"""The caller's GitHub App connection (ADR-0016). Signing in with GitHub is a different thing.

Nothing here accepts an installation id: the server asks GitHub which installations the person who
just authorised can reach, and keeps only the one on their own account.
"""

from flask import Blueprint, Response, jsonify
from pydantic import Field

from app.api.auth import current_account, require_account
from app.api.v1.common import require_services
from app.api.validation import RequestModel, read_body
from app.application.connections import ConnectionStatus

bp = Blueprint("github", __name__)


class CompleteBody(RequestModel):
    code: str = Field(min_length=1, max_length=256, pattern=r"^[A-Za-z0-9_-]+$")
    state: str = Field(min_length=20, max_length=128, pattern=r"^[A-Za-z0-9_-]+$")


def _status(status: ConnectionStatus) -> Response:
    return jsonify(
        {
            "configured": status.configured,
            "connected": status.connected,
            "account_login": status.account_login,
            "install_url": status.install_url,
        }
    )


@bp.get("/github/connection")
@require_account
def connection() -> Response:
    return _status(require_services().connections.status(current_account()))


@bp.delete("/github/connection")
@require_account
def disconnect() -> Response:
    """Stops future access. Saved results stay; uninstalling the App is done on GitHub."""
    services = require_services()
    services.connections.disconnect(current_account())
    return _status(services.connections.status(current_account()))


@bp.post("/github/connect")
@require_account
def begin() -> Response:
    return jsonify({"authorize_url": require_services().connections.begin(current_account())})


@bp.post("/github/connect/complete")
@require_account
def complete() -> Response:
    body = read_body(CompleteBody)
    return _status(
        require_services().connections.complete(current_account(), code=body.code, state=body.state)
    )


@bp.get("/github/repositories")
@require_account
def repositories() -> Response:
    found = require_services().connections.repositories(current_account())
    return jsonify(
        {
            "items": [
                {
                    "id": item.id,
                    "full_name": f"{item.owner}/{item.name}",
                    "private": item.private,
                    "default_branch": item.default_branch,
                    "size_kb": item.size_kb,
                }
                for item in found
            ]
        }
    )
