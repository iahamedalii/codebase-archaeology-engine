"""Identity: verifying Supabase access tokens (ADR-0013).

Pure library code: no Flask, no database, no configuration. It answers one question, "who does this
bearer token prove the caller to be?". What that identity may do is decided in ``app.application``.
"""

from app.auth.identity import Identity
from app.auth.jwks import KeysUnavailableError, SigningKeys
from app.auth.tokens import InvalidTokenError, TokenVerifier

__all__ = ["Identity", "InvalidTokenError", "KeysUnavailableError", "SigningKeys", "TokenVerifier"]
