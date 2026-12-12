"""The stable error envelope (Doc 04 s6.2) and the handlers that produce it.

Every error response, including 404s for unknown URLs and unexpected exceptions, has the shape::

    {"error": {"code": "...", "message": "...", "details": null, "correlation_id": "..."}}

Messages are fixed, safe strings. Stack traces and internal details go to protected logs only.
"""

import logging
from collections.abc import Mapping
from typing import Any

from flask import Flask, Response, g, jsonify
from werkzeug.exceptions import HTTPException

from app.application.errors import (
    AccountSuspendedError,
    ResourceNotFoundError,
    StoreUnavailableError,
)
from app.observability.context import correlation_id_var

logger = logging.getLogger(__name__)

# Explicit map: codes are part of the API contract and must not change with the Python version
# (``http.HTTPStatus`` renamed 413 in Python 3.13).
_STATUS_CODES: dict[int, tuple[str, str]] = {
    400: ("BAD_REQUEST", "The request could not be understood."),
    401: ("UNAUTHENTICATED", "Authentication is required."),
    403: ("FORBIDDEN", "You are not allowed to do this."),
    404: ("NOT_FOUND", "The requested resource was not found."),
    405: ("METHOD_NOT_ALLOWED", "This method is not allowed for the resource."),
    406: ("NOT_ACCEPTABLE", "The requested response format is not available."),
    413: ("PAYLOAD_TOO_LARGE", "The request body is too large."),
    415: ("UNSUPPORTED_MEDIA_TYPE", "The request content type is not supported."),
    429: ("RATE_LIMITED", "Too many requests. Try again later."),
}
_FALLBACK_4XX = ("BAD_REQUEST", "The request could not be processed.")
INTERNAL_ERROR = ("INTERNAL_ERROR", "An unexpected error occurred.")


class ApiError(Exception):
    """Raise from application code to produce a specific, safe error response."""

    def __init__(
        self,
        code: str,
        message: str,
        status: int,
        details: Mapping[str, Any] | None = None,
        headers: Mapping[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status
        self.details = dict(details) if details is not None else None
        self.headers = dict(headers) if headers is not None else {}


def current_correlation_id() -> str | None:
    cid: str | None = g.get("correlation_id") or correlation_id_var.get()
    return cid


def error_response(
    code: str, message: str, status: int, details: Mapping[str, Any] | None = None
) -> Response:
    body = {
        "error": {
            "code": code,
            "message": message,
            "details": dict(details) if details is not None else None,
            "correlation_id": current_correlation_id(),
        }
    }
    response = jsonify(body)
    response.status_code = status
    return response


def _handle_api_error(exc: ApiError) -> Response:
    response = error_response(exc.code, exc.message, exc.status, exc.details)
    response.headers.update(exc.headers)
    return response


def _handle_suspended(_exc: AccountSuspendedError) -> Response:
    return error_response("ACCOUNT_SUSPENDED", "This account is suspended.", 403)


def _handle_not_found(_exc: ResourceNotFoundError) -> Response:
    return error_response(*_STATUS_CODES[404], status=404)


def _handle_store_unavailable(exc: StoreUnavailableError) -> Response:
    # The cause class only: database messages can name hosts and roles.
    logger.error("database unavailable", extra={"error": type(exc.__cause__).__name__})
    return error_response(
        "SERVICE_UNAVAILABLE", "The service is temporarily unavailable. Try again shortly.", 503
    )


def _handle_http_exception(exc: HTTPException) -> Response:
    status = exc.code or 500
    code, message = _STATUS_CODES.get(status, _FALLBACK_4XX if status < 500 else INTERNAL_ERROR)
    response = error_response(code, message, status)
    # Keep protocol headers such as ``Allow`` (405) but let Flask set the body headers.
    for name, value in exc.get_headers():
        if name.lower() not in {"content-type", "content-length"}:
            response.headers[name] = value
    return response


def _handle_unexpected(exc: Exception) -> Response:
    logger.error("unhandled exception", exc_info=exc)
    return error_response(*INTERNAL_ERROR, status=500)


def register_error_handlers(app: Flask) -> None:
    app.register_error_handler(ApiError, _handle_api_error)
    app.register_error_handler(AccountSuspendedError, _handle_suspended)
    app.register_error_handler(ResourceNotFoundError, _handle_not_found)
    app.register_error_handler(StoreUnavailableError, _handle_store_unavailable)
    app.register_error_handler(HTTPException, _handle_http_exception)
    app.register_error_handler(Exception, _handle_unexpected)
