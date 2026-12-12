"""Verification of Supabase access tokens (JWT).

Everything is checked: signature (asymmetric keys only), algorithm pinned to the key, expiry,
issuer, audience, role, that the session is not anonymous and that it came from an allowed provider.

Known limit (ADR-0013): verification is local, so a token stays valid until it expires (one hour by
default) even after sign-out. Suspending an account takes effect immediately regardless, because
the account's status is read from the database on every request.
"""

import re
from typing import Any
from uuid import UUID

import jwt

from app.auth.identity import Identity
from app.auth.jwks import ALLOWED_ALGORITHMS, SigningKeys

ALLOWED_PROVIDERS = ("google", "github")
AUDIENCE = "authenticated"
LEEWAY_SECONDS = 30
MAX_TOKEN_CHARS = 8192
_MAX_EMAIL_CHARS = 320
_MAX_NAME_CHARS = 200
_CONTROL_CHARS = re.compile(r"[\x00-\x1f\x7f]")


class InvalidTokenError(Exception):
    """The token does not prove an identity. The reason is for logs, never for the client."""


def _text(value: object, limit: int) -> str | None:
    if not isinstance(value, str):
        return None
    cleaned = _CONTROL_CHARS.sub("", value).strip()[:limit]
    return cleaned or None


def _provider(claims: dict[str, Any]) -> str:
    # app_metadata is written by the identity service; the user cannot edit it.
    metadata = claims.get("app_metadata")
    if isinstance(metadata, dict):
        listed = metadata.get("providers")
        candidates = [metadata.get("provider"), *(listed if isinstance(listed, list) else [])]
        for candidate in candidates:
            if candidate in ALLOWED_PROVIDERS:
                return str(candidate)
    raise InvalidTokenError("sign-in provider is not allowed")


class TokenVerifier:
    def __init__(self, *, issuer: str, keys: SigningKeys) -> None:
        self._issuer = issuer
        self._keys = keys

    @classmethod
    def for_supabase(cls, project_url: str) -> "TokenVerifier":
        issuer = f"{project_url}/auth/v1"
        return cls(issuer=issuer, keys=SigningKeys(f"{issuer}/.well-known/jwks.json"))

    def keys_available(self) -> bool:
        return self._keys.available()

    def verify(self, token: str) -> Identity:
        """Return the proven identity, or raise InvalidTokenError / KeysUnavailableError."""
        if not token or len(token) > MAX_TOKEN_CHARS:
            raise InvalidTokenError("empty or oversized token")
        claims = self._claims(token)
        if claims.get("role") != AUDIENCE or claims.get("is_anonymous") is True:
            raise InvalidTokenError("not a signed-in user")
        try:
            subject = UUID(str(claims["sub"]))
        except ValueError as error:
            raise InvalidTokenError("subject is not a UUID") from error
        profile = claims.get("user_metadata")
        profile = profile if isinstance(profile, dict) else {}
        name = next(
            (
                text
                for key in ("full_name", "name", "user_name")
                if (text := _text(profile.get(key), _MAX_NAME_CHARS))
            ),
            None,
        )
        return Identity(
            subject=subject,
            provider=_provider(claims),
            email=_text(claims.get("email"), _MAX_EMAIL_CHARS),
            display_name=name,
        )

    def _claims(self, token: str) -> dict[str, Any]:
        try:
            header = jwt.get_unverified_header(token)
            algorithm, kid = header.get("alg"), header.get("kid")
            if algorithm not in ALLOWED_ALGORITHMS or not isinstance(kid, str):
                raise InvalidTokenError("unsupported algorithm or missing key id")
            key = self._keys.get(kid)
            if key is None or key.algorithm_name != algorithm:
                raise InvalidTokenError("unknown signing key")
            claims: dict[str, Any] = jwt.decode(
                token,
                key.key,
                algorithms=[algorithm],
                audience=AUDIENCE,
                issuer=self._issuer,
                leeway=LEEWAY_SECONDS,
                options={"require": ["exp", "iat", "sub", "aud", "iss"]},
            )
        except jwt.PyJWTError as error:
            raise InvalidTokenError(type(error).__name__) from error
        return claims
