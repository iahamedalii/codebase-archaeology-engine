"""GitHub Codebase Archaeology Engine API.

``create_app`` is the application factory: it builds a fully configured Flask app from a
``Settings`` object, so tests and processes each get an isolated instance (Doc 02 s3.4).
"""

from flask import Flask
from werkzeug.middleware.proxy_fix import ProxyFix

from app.api.context import (
    ACCOUNTS_KEY,
    READINESS_KEY,
    SERVICES_KEY,
    SETTINGS_KEY,
    VERIFIER_KEY,
)
from app.api.cors import register_cors
from app.api.errors import register_error_handlers
from app.api.middleware import register_middleware
from app.api.v1 import api_v1
from app.application.accounts import AccountService
from app.application.graph_store import GraphStoreError
from app.auth import TokenVerifier
from app.composition import build_api_services, build_graph_store, build_quota_policies
from app.config import Settings, load_settings
from app.integrations import redis_queue
from app.integrations.neo4j_graph import Neo4jGraphStore
from app.observability.logging import configure_logging
from app.observability.readiness import ReadinessRegistry
from app.persistence import Database

API_PREFIX = "/api/v1"
DATABASE_KEY = "cae.database"
REDIS_KEY = "cae.redis"
GRAPH_KEY = "cae.graph"


def _connect(app: Flask, settings: Settings, readiness: ReadinessRegistry) -> None:
    """Build the identity, database and queue collaborators that are configured. None connects yet.

    Production requires identity and database (``Settings``); a local run may omit them, and the
    endpoints that need them then say so instead of pretending. Redis is optional: without it the
    API serves everything except what needs a rate limit, and reports the queue as unconfigured.
    """
    verifier = None
    if settings.supabase_url is not None:
        verifier = TokenVerifier.for_supabase(settings.supabase_url)
        readiness.register("auth_keys", verifier.keys_available)
    accounts = None
    services = None
    url = settings.runtime_database_url
    limiter = None
    if settings.redis_url is not None:
        connection = redis_queue.connect(settings.redis_url.get_secret_value())
        namespace = settings.redis_namespace
        limiter = redis_queue.RedisRateLimiter(connection, namespace)
        # Advisory: Redis down degrades submitting and queueing, but a read of a saved result
        # needs neither, so the API stays ready.
        readiness.register("queue", lambda: _redis_answers(connection), critical=False)
        readiness.register(
            "worker",
            lambda: redis_queue.any_worker_alive(connection, namespace),
            critical=False,
        )
        app.extensions[REDIS_KEY] = connection
    if url is not None:
        database = Database(url)
        readiness.register("database", database.ping)
        accounts = AccountService(database)
        graph_store = build_graph_store(settings)
        if graph_store is not None:
            # Advisory: without the graph every stored result can still be read.
            readiness.register("graph", lambda: _graph_answers(graph_store), critical=False)
            app.extensions[GRAPH_KEY] = graph_store
        services = build_api_services(settings, database, limiter, graph_store)
        app.extensions[DATABASE_KEY] = database  # so a short-lived caller can close the pool
    app.extensions[VERIFIER_KEY] = verifier
    app.extensions[ACCOUNTS_KEY] = accounts
    app.extensions[SERVICES_KEY] = services


def _redis_answers(connection: object) -> bool:
    try:
        return bool(connection.ping())  # type: ignore[attr-defined]
    except Exception:
        return False


def _graph_answers(store: Neo4jGraphStore) -> bool:
    try:
        store.ping()
    except GraphStoreError:
        return False
    return True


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


__all__ = [
    "API_PREFIX",
    "DATABASE_KEY",
    "GRAPH_KEY",
    "REDIS_KEY",
    "build_quota_policies",
    "create_app",
]
