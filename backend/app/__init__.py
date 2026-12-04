"""GitHub Codebase Archaeology Engine API.

``create_app`` is the application factory: it builds a fully configured Flask app from a
``Settings`` object, so tests and processes each get an isolated instance (Doc 02 s3.4).
"""

from flask import Flask

from app.api.context import READINESS_KEY, SETTINGS_KEY
from app.api.errors import register_error_handlers
from app.api.middleware import register_middleware
from app.api.v1 import api_v1
from app.config import Settings, load_settings
from app.observability.logging import configure_logging
from app.observability.readiness import ReadinessRegistry

API_PREFIX = "/api/v1"


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings if settings is not None else load_settings()
    configure_logging(
        level=settings.log_level, fmt=settings.log_format, service=settings.service_name
    )

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = settings.max_request_bytes
    app.json.sort_keys = False  # type: ignore[attr-defined]
    app.extensions[SETTINGS_KEY] = settings
    app.extensions[READINESS_KEY] = ReadinessRegistry()

    register_middleware(app)
    register_error_handlers(app)
    app.register_blueprint(api_v1, url_prefix=API_PREFIX)
    return app
