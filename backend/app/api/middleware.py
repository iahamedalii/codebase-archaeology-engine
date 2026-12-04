"""Per-request cross-cutting behaviour: correlation ID, access log, safe response headers."""

import logging
import time

from flask import Flask, Response, g, request

from app.observability.context import accept_or_create_correlation_id, correlation_id_var

CORRELATION_HEADER = "X-Correlation-ID"
logger = logging.getLogger("app.access")


def _before_request() -> None:
    cid = accept_or_create_correlation_id(request.headers.get(CORRELATION_HEADER))
    g.correlation_id = cid
    g.started_at = time.perf_counter()
    correlation_id_var.set(cid)


def _after_request(response: Response) -> Response:
    started = g.get("started_at")
    duration_ms = round((time.perf_counter() - started) * 1000, 2) if started is not None else None
    cid = g.get("correlation_id")
    if cid:
        response.headers[CORRELATION_HEADER] = cid
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    # Deliberately not logged: query string, headers, body (may carry tokens or source text).
    logger.info(
        "request completed",
        extra={
            "http_method": request.method,
            "http_path": request.path,
            "http_status": response.status_code,
            "duration_ms": duration_ms,
        },
    )
    return response


def _teardown_request(_exc: BaseException | None) -> None:
    correlation_id_var.set(None)


def register_middleware(app: Flask) -> None:
    app.before_request(_before_request)
    app.after_request(_after_request)
    app.teardown_request(_teardown_request)
