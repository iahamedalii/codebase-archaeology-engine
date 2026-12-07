"""Health versus readiness (Doc 02 s15.3, Doc 04 s7).

* ``GET /api/v1/health``: liveness. Cheap, touches no dependency; 200 whenever the process runs.
* ``GET /api/v1/ready``: readiness. Runs the registered dependency checks; 503 if any fails.
"""

from flask import Blueprint, Response, jsonify

from app.api.context import get_readiness, get_settings
from app.version import __version__

bp = Blueprint("health", __name__)


@bp.get("/health")
def health() -> Response:
    settings = get_settings()
    return jsonify(
        {
            "status": "ok",
            "service": settings.service_name,
            "version": __version__,
            # The Git commit this build was made from; null for a local run without one. Lets a
            # deployment prove which code it is running (see scripts/smoke_test.py).
            "commit": settings.build_commit,
        }
    )


@bp.get("/ready")
def ready() -> tuple[Response, int]:
    results = get_readiness().run()
    checks = {name: "ok" if passed else "fail" for name, passed in results.items()}
    is_ready = all(results.values())
    body = {"status": "ready" if is_ready else "not_ready", "checks": checks}
    return jsonify(body), (200 if is_ready else 503)
