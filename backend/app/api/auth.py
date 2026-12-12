"""Authentication for routes: ``@require_account``.

The only credential is ``Authorization: Bearer <access token>``. No cookie is read (so there is
no cross-site request forgery surface), and no user id from the request ever picks an account.
"""

import logging
from collections.abc import Callable
from functools import wraps

from flask import Response, g, request

from app.api.context import get_accounts, get_token_verifier
from app.api.errors import ApiError
from app.application.accounts import Account
from app.auth import InvalidTokenError, KeysUnavailableError

logger = logging.getLogger(__name__)

_CHALLENGE = {"WWW-Authenticate": "Bearer"}


def _bearer_token() -> str:
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise ApiError("UNAUTHENTICATED", "Authentication is required.", 401, headers=_CHALLENGE)
    return token.strip()


def _not_configured() -> ApiError:
    return ApiError("AUTH_NOT_CONFIGURED", "Sign-in is not configured on this server.", 503)


def _authenticate() -> Account:
    token = _bearer_token()
    verifier = get_token_verifier()
    if verifier is None:
        raise _not_configured()
    try:
        identity = verifier.verify(token)
    except InvalidTokenError as error:
        # The reason (an error class or a short phrase) helps operators; the token is never logged.
        logger.info("token rejected", extra={"reason": str(error)})
        raise ApiError(
            "INVALID_TOKEN",
            "Your sign-in has expired or is not valid. Sign in again.",
            401,
            headers={"WWW-Authenticate": 'Bearer error="invalid_token"'},
        ) from error
    except KeysUnavailableError as error:
        raise ApiError(
            "AUTH_UNAVAILABLE", "Sign-in cannot be checked right now. Try again shortly.", 503
        ) from error
    accounts = get_accounts()
    if accounts is None:
        raise _not_configured()
    return accounts.resolve(identity)


def require_account[**P](view: Callable[P, Response]) -> Callable[P, Response]:
    """Authenticate before the view runs; the account is then ``current_account()``."""

    @wraps(view)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> Response:
        g.account = _authenticate()
        response = view(*args, **kwargs)
        # Account data must not be stored by any cache between the API and the browser.
        response.headers["Cache-Control"] = "no-store"
        return response

    return wrapper


def current_account() -> Account:
    account: Account = g.account
    return account
