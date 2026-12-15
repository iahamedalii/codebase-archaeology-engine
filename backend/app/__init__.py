"""GitHub Codebase Archaeology Engine API.

``create_app`` is the application factory: it builds a fully configured Flask app from a
``Settings`` object, so tests and processes each get an isolated instance (Doc 02 s3.4).
"""

from datetime import timedelta

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from app.api.context import ACCOUNTS_KEY, READINESS_KEY, SETTINGS_KEY, VERIFIER_KEY
from app.api.cors import register_cors
from app.api.errors import register_error_handlers
from app.api.middleware import register_middleware
from app.api.v1 import api_v1
from app.application.accounts import AccountService
from app.application.quota import QuotaPolicy
from app.auth import TokenVerifier
from app.config import Settings, load_settings
from app.observability.logging import configure_logging
from app.observability.readiness import ReadinessRegistry
from app.persistence import Database

API_PREFIX = "/api/v1"
DATABASE_KEY = "cae.database"


def _connect(app: Flask, settings: Settings, readiness: ReadinessRegistry) -> None:
    """Build the identity and database collaborators that are configured. Neither connects yet.

    Production requires both (``Settings``); a local run may omit them, and the endpoints that need
    them then say so instead of pretending.
    """
    verifier = None
    if settings.supabase_url is not None:
        verifier = TokenVerifier.for_supabase(settings.supabase_url)
        readiness.register("auth_keys", verifier.keys_available)
    accounts = None
    url = settings.runtime_database_url
    if url is not None:
        database = Database(url)
        readiness.register("database", database.ping)
        accounts = AccountService(database)
        app.extensions[DATABASE_KEY] = database  # so a short-lived caller can close the pool
    app.extensions[VERIFIER_KEY] = verifier
    app.extensions[ACCOUNTS_KEY] = accounts


def build_quota_policies(settings: Settings) -> dict[str, QuotaPolicy]:
    """Configuration to the quota policy the use cases take. The submission endpoint (Phase 5)
    builds its services with this.
    """
    return {
        name: QuotaPolicy(
            analyses=tier.analyses,
            window=timedelta(hours=tier.window_hours),
            user_refunds=tier.user_refunds,
        )
        for name, tier in settings.quota_tiers.items()
    }


def create_app(settings: Settings | None = None) -> Flask:
    settings = settings if settings is not None else load_settings()
    configure_logging(
        level=settings.log_level, fmt=settings.log_format, service=settings.service_name
    )

    app = Flask(__name__)
    app.config["MAX_CONTENT_LENGTH"] = settings.max_request_bytes
    app.json.sort_keys = False  # type: ignore[attr-defined]
    app.extensions[SETTINGS_KEY] = settings
    app.extensions[READINESS_KEY] = readiness = ReadinessRegistry()
    _connect(app, settings, readiness)

    if settings.trusted_proxy_count > 0:
        # Trust exactly this many proxies' X-Forwarded-For entries (counted from the right, where
        # each proxy appends the address it saw). 0 means no forwarded header is ever trusted.
        app.wsgi_app = ProxyFix(  # type: ignore[method-assign]
            app.wsgi_app,
            x_for=settings.trusted_proxy_count,
            x_proto=0,
            x_host=0,
            x_port=0,
            x_prefix=0,
        )

    register_middleware(app)
    register_cors(app)
    register_error_handlers(app)
    app.register_blueprint(api_v1, url_prefix=API_PREFIX)
    return app
