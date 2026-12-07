"""Per-request cross-cutting behaviour: correlation ID, access log, safe response headers."""

import logging
import time

from flask import Flask, Response, g, request

from app.api.context import get_settings
from app.observability.context import accept_or_create_correlation_id, correlation_id_var

CORRELATION_HEADER = "X-Correlation-ID"
logger = logging.getLogger("app.access")

# Headers a proxy chain may use to carry the client address. Logged only while the temporary
# diagnostic CAE_LOG_FORWARDED_HEADERS is on (ADR-0011), never trusted by this module.
_FORWARDING_HEADERS = (
    ("fwd_x_forwarded_for", "X-Forwarded-For"),
    ("fwd_x_real_ip", "X-Real-IP"),
    ("fwd_forwarded", "Forwarded"),
    ("fwd_cf_connecting_ip", "CF-Connecting-IP"),
    ("fwd_true_client_ip", "True-Client-IP"),
    ("fwd_x_forwarded_proto", "X-Forwarded-Proto"),
)
_MAX_LOGGED_HEADER_CHARS = 256


def _before_request() -> None:
    cid = accept_or_create_correlation_id(request.headers.get(CORRELATION_HEADER))
    g.correlation_id = cid
    g.started_at = time.perf_counter()
    correlation_id_var.set(cid)


def _forwarding_diagnostics() -> dict[str, str | None]:
    """Socket peer plus the raw forwarding headers, for the proxy-chain procedure only."""
    # ProxyFix (when enabled) overwrites REMOTE_ADDR and keeps the original here.
    original = request.environ.get("werkzeug.proxy_fix.orig", {})
    peer = original.get("REMOTE_ADDR") or request.environ.get("REMOTE_ADDR")
    fields: dict[str, str | None] = {
        "socket_peer": peer,
        "flask_remote_addr": request.remote_addr,
    }
    for field, header in _FORWARDING_HEADERS:
        raw = request.headers.get(header)
        fields[field] = None if raw is None else raw[:_MAX_LOGGED_HEADER_CHARS]
    return fields


def _after_request(response: Response) -> Response:
    started = g.get("started_at")
    duration_ms = round((time.perf_counter() - started) * 1000, 2) if started is not None else None
    cid = g.get("correlation_id")
    if cid:
        response.headers[CORRELATION_HEADER] = cid
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    # Deliberately not logged: query string, headers, body (may carry tokens or source text).
    extra: dict[str, object] = {
        "http_method": request.method,
        "http_path": request.path,
        "http_status": response.status_code,
        "duration_ms": duration_ms,
    }
    if get_settings().log_forwarded_headers:
        extra.update(_forwarding_diagnostics())
    logger.info("request completed", extra=extra)
    return response


def _teardown_request(_exc: BaseException | None) -> None:
    correlation_id_var.set(None)


def register_middleware(app: Flask) -> None:
    app.before_request(_before_request)
    app.after_request(_after_request)
    app.teardown_request(_teardown_request)
