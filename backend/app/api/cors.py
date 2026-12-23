"""Cross-origin resource sharing (CORS) for browser clients on another origin (ADR-0011).

What this is: a rule that tells a *browser* which web origins may read the API's responses.
What this is not: authentication or access control. ``curl``, scripts and other servers ignore CORS
entirely, and a disallowed origin's request is still processed (only the browser withholds the
response from page JavaScript). Authentication, authorization and rate limits are enforced
separately, by the API, on every request that needs them.

Policy (deliberately narrow):
* Exact origins only (``CAE_CORS_ALLOWED_ORIGINS``); no wildcard, no pattern, never ``null``.
* No credentials: ``Access-Control-Allow-Credentials`` is never sent. Clients authenticate with a
  bearer token in the ``Authorization`` header, not with cookies.
* With no origins configured the module does nothing, so local development (which uses the Vite
  proxy and a single origin) needs no CORS at all.
"""

from flask import Flask, Response, request

from app.api.context import get_settings
from app.api.errors import error_response

ALLOWED_METHODS = "GET, HEAD, POST, DELETE, OPTIONS"
ALLOWED_HEADERS = "Authorization, Content-Type, Idempotency-Key, X-Correlation-ID"
EXPOSED_HEADERS = "X-Correlation-ID"
PREFLIGHT_MAX_AGE_SECONDS = "600"


def _is_preflight() -> bool:
    return (
        request.method == "OPTIONS"
        and "Origin" in request.headers
        and "Access-Control-Request-Method" in request.headers
    )


def _allowed_origin() -> str | None:
    origin = request.headers.get("Origin")
    if origin is not None and origin in get_settings().cors_allowed_origins:
        return origin
    return None


def _handle_preflight() -> Response | None:
    if not get_settings().cors_allowed_origins or not _is_preflight():
        return None
    origin = _allowed_origin()
    if origin is None:
        return error_response(
            "CORS_ORIGIN_NOT_ALLOWED", "This origin is not allowed to call the API.", 403
        )
    response = Response(status=204)
    response.headers["Access-Control-Allow-Origin"] = origin
    response.headers["Access-Control-Allow-Methods"] = ALLOWED_METHODS
    response.headers["Access-Control-Allow-Headers"] = ALLOWED_HEADERS
    response.headers["Access-Control-Max-Age"] = PREFLIGHT_MAX_AGE_SECONDS
    return response


def _add_cors_headers(response: Response) -> Response:
    if not get_settings().cors_allowed_origins:
        return response
    # The response depends on the Origin header, so shared caches must key on it (even when we add
    # no CORS header, otherwise a cached answer for one origin could be replayed to another).
    response.vary.add("Origin")
    origin = _allowed_origin()
    if origin is not None:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Expose-Headers"] = EXPOSED_HEADERS
    return response


def register_cors(app: Flask) -> None:
    app.before_request(_handle_preflight)
    app.after_request(_add_cors_headers)
