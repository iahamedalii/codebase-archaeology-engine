"""The stable error envelope (Doc 04 s6.2) and the handlers that produce it.

Every error response, including 404s for unknown URLs and unexpected exceptions, has the shape::

    {"error": {"code": "...", "message": "...", "details": null, "correlation_id": "..."}}

Messages are fixed, safe strings. Stack traces and internal details go to protected logs only.
"""

import logging
from collections.abc import Callable, Mapping
from datetime import datetime
from typing import Any

from flask import Flask, Response, g, jsonify
from werkzeug.exceptions import HTTPException

from app.application.errors import (
    AccountSuspendedError,
    BacklogFullError,
    GitHubConnectError,
    GitHubNotConfiguredError,
    GitHubNotConnectedError,
    GitHubUnavailableError,
    GraphAlreadyBuiltError,
    GraphNotAvailableError,
    IdempotencyConflictError,
    InvalidRequestError,
    QuotaExceededError,
    RateLimitedError,
    RepositoryCooldownError,
    RepositoryRejectedError,
    ResourceBusyError,
    ResourceNotFoundError,
    RetryNotAllowedError,
    StoreUnavailableError,
    SubmissionUnavailableError,
    TooManyActiveRunsError,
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


def _with_retry_after(response: Response, seconds: int | None) -> Response:
    if seconds is not None:
        response.headers["Retry-After"] = str(max(1, seconds))
    return response


def _handle_quota(exc: QuotaExceededError) -> Response:
    details = {
        "limit": exc.limit,
        "retry_at": None if exc.retry_at is None else exc.retry_at.isoformat(),
    }
    response = error_response(
        "QUOTA_EXCEEDED", "The analysis allowance for this period is used up.", 429, details
    )
    if exc.retry_at is not None:
        wait = int((exc.retry_at - datetime.now(tz=exc.retry_at.tzinfo)).total_seconds())
        _with_retry_after(response, wait)
    return response


def _handle_rate_limited(exc: RateLimitedError) -> Response:
    response = error_response("RATE_LIMITED", "Too many requests. Try again shortly.", 429)
    return _with_retry_after(response, exc.retry_after)


def _handle_active_limit(exc: TooManyActiveRunsError) -> Response:
    return error_response(
        "ACTIVE_RUN_LIMIT",
        "Wait for your running analysis to finish, or cancel it, before starting another.",
        429,
        {"limit": exc.limit},
    )


def _handle_backlog(_exc: BacklogFullError) -> Response:
    response = error_response(
        "QUEUE_FULL", "Many analyses are waiting. Try again in a few minutes.", 503
    )
    return _with_retry_after(response, 60)


def _handle_unavailable_submission(_exc: SubmissionUnavailableError) -> Response:
    return error_response(
        "SUBMISSION_UNAVAILABLE", "Starting an analysis is not available yet.", 503
    )


def _handle_rejected(exc: RepositoryRejectedError) -> Response:
    # Code and message are fixed strings from our own code, safe to show.
    return error_response(exc.code, str(exc), 422)


def _handle_cooldown(exc: RepositoryCooldownError) -> Response:
    response = error_response(
        "REPOSITORY_COOLDOWN",
        "This repository failed several times in a row. Check it, then try again later.",
        429,
    )
    return _with_retry_after(response, exc.retry_after)


# What a person is told for each reason a graph cannot be read. The analysis itself is unaffected.
_GRAPH_REASONS = {
    "not_ready": "The analysis has not finished yet.",
    "not_configured": "No graph database is set up on this server.",
    "none": "The graph has not been built yet.",
    "pending": "The graph is waiting to be built.",
    "writing": "The graph is being built.",
    "failed": "The graph could not be built. The analysis itself is not affected.",
    "lost": "The graph is missing and needs to be built again.",
    "unreachable": "The graph database cannot be reached at the moment.",
}


def _handle_graph_unavailable(exc: GraphNotAvailableError) -> Response:
    return error_response(
        "GRAPH_UNAVAILABLE",
        _GRAPH_REASONS.get(exc.reason, "The graph is not available."),
        503,
        {"reason": exc.reason, "graph_status": exc.graph_status},
    )


def _handle_fixed(code: str, message: str, status: int) -> Callable[[Exception], Response]:
    def handle(_exc: Exception) -> Response:
        return error_response(code, message, status)

    return handle


def _handle_conflict(code: str, message: str) -> Callable[[Exception], Response]:
    def handle(_exc: Exception) -> Response:
        return error_response(code, message, 409)

    return handle


def _handle_invalid(exc: InvalidRequestError) -> Response:
    # Messages of this error are fixed strings written in our code, safe to show.
    return error_response("INVALID_REQUEST", str(exc) or "The request is not valid.", 400)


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
    app.register_error_handler(QuotaExceededError, _handle_quota)
    app.register_error_handler(RateLimitedError, _handle_rate_limited)
    app.register_error_handler(TooManyActiveRunsError, _handle_active_limit)
    app.register_error_handler(BacklogFullError, _handle_backlog)
    app.register_error_handler(SubmissionUnavailableError, _handle_unavailable_submission)
    app.register_error_handler(InvalidRequestError, _handle_invalid)
    app.register_error_handler(RepositoryRejectedError, _handle_rejected)
    app.register_error_handler(RepositoryCooldownError, _handle_cooldown)
    app.register_error_handler(GraphNotAvailableError, _handle_graph_unavailable)
    app.register_error_handler(
        GraphAlreadyBuiltError,
        _handle_conflict("GRAPH_ALREADY_BUILT", "The graph is already built."),
    )
    for error_type, code, message, status in (
        (
            GitHubNotConfiguredError,
            "GITHUB_NOT_CONFIGURED",
            "Connecting GitHub is not set up on this server.",
            503,
        ),
        (
            GitHubNotConnectedError,
            "GITHUB_NOT_CONNECTED",
            "Connect your GitHub account first.",
            409,
        ),
        (
            GitHubConnectError,
            "GITHUB_CONNECT_FAILED",
            "The GitHub connection could not be completed. Start it again.",
            400,
        ),
        (
            GitHubUnavailableError,
            "GITHUB_UNAVAILABLE",
            "GitHub could not be reached. Try again shortly.",
            503,
        ),
    ):
        app.register_error_handler(error_type, _handle_fixed(code, message, status))
    app.register_error_handler(
        IdempotencyConflictError,
        _handle_conflict(
            "IDEMPOTENCY_KEY_REUSED",
            "That idempotency key was already used for a different request.",
        ),
    )
    app.register_error_handler(
        ResourceBusyError,
        _handle_conflict(
            "RESOURCE_BUSY", "An analysis is still running. Let it finish or cancel it first."
        ),
    )
    app.register_error_handler(
        RetryNotAllowedError,
        _handle_conflict(
            "RETRY_NOT_ALLOWED", "Only an analysis that failed on our side can be retried."
        ),
    )
    app.register_error_handler(HTTPException, _handle_http_exception)
    app.register_error_handler(Exception, _handle_unexpected)
