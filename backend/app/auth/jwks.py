"""The identity provider's public signing keys (a JWKS document), fetched and cached.

Why not ``jwt.PyJWKClient``: it refetches on every unknown key id, so anyone could make this API
call the provider once per request by sending random ``kid`` values. Here a refetch happens at most
once per ``min_refresh_seconds``, whatever callers send.
"""

import json
import logging
import threading
import time
import urllib.request
from collections.abc import Callable

from jwt import PyJWK, PyJWTError

logger = logging.getLogger(__name__)

# Asymmetric only. A symmetric ("oct", HS256) key can never be accepted from a public document.
ALLOWED_ALGORITHMS = frozenset({"ES256", "RS256", "EdDSA"})
# Cloudflare, which fronts Supabase, rejects Python's default "Python-urllib/x" signature (KI-16).
USER_AGENT = "cae-api/1.0 (+https://github.com/iahamedalii/codebase-archaeology-engine)"
_MAX_DOCUMENT_BYTES = 65_536
_FETCH_TIMEOUT_SECONDS = 5.0


class KeysUnavailableError(Exception):
    """No signing keys can be obtained, so no token can be judged either way."""


def _http_get(url: str) -> bytes:
    request = urllib.request.Request(  # noqa: S310 - scheme is validated by Settings
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=_FETCH_TIMEOUT_SECONDS) as response:  # noqa: S310
        body: bytes = response.read(_MAX_DOCUMENT_BYTES + 1)
    if len(body) > _MAX_DOCUMENT_BYTES:
        raise ValueError("the key document is too large")
    return body


def _parse(document: bytes) -> dict[str, PyJWK]:
    keys: dict[str, PyJWK] = {}
    for entry in json.loads(document)["keys"]:
        if not isinstance(entry, dict) or entry.get("kty") == "oct" or entry.get("use") == "enc":
            continue
        kid = entry.get("kid")
        if not isinstance(kid, str):
            continue
        try:
            key = PyJWK(entry)
        except PyJWTError:
            continue  # a key type we do not support must not hide the ones we do
        if key.algorithm_name in ALLOWED_ALGORITHMS:
            keys[kid] = key
    return keys


class SigningKeys:
    def __init__(
        self,
        url: str,
        *,
        fetch: Callable[[str], bytes] = _http_get,
        ttl_seconds: float = 600.0,
        min_refresh_seconds: float = 30.0,
        max_stale_seconds: float = 3600.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._url = url
        self._fetch = fetch
        self._ttl = ttl_seconds
        self._min_refresh = min_refresh_seconds
        self._max_stale = max_stale_seconds
        self._clock = clock
        self._lock = threading.Lock()
        self._keys: dict[str, PyJWK] = {}
        self._fetched_at: float | None = None
        self._attempted_at: float | None = None

    def get(self, kid: str) -> PyJWK | None:
        """The key with this id, or None if the provider has no such key."""
        with self._lock:
            self._refresh_if_needed(wanted=kid)
            return self._usable().get(kid)

    def available(self) -> bool:
        """For readiness: is at least one usable key obtainable?"""
        with self._lock:
            self._refresh_if_needed(wanted=None)
            try:
                return bool(self._usable())
            except KeysUnavailableError:
                return False

    def _usable(self) -> dict[str, PyJWK]:
        now = self._clock()
        if self._fetched_at is None or now - self._fetched_at > self._max_stale:
            raise KeysUnavailableError
        if not self._keys:
            raise KeysUnavailableError  # e.g. a project still signing with a shared secret
        return self._keys

    def _refresh_if_needed(self, *, wanted: str | None) -> None:
        now = self._clock()
        fresh = self._fetched_at is not None and now - self._fetched_at <= self._ttl
        if fresh and (wanted is None or wanted in self._keys):
            return
        if self._attempted_at is not None and now - self._attempted_at < self._min_refresh:
            return
        self._attempted_at = now
        try:
            self._keys = _parse(self._fetch(self._url))
            self._fetched_at = now
        except (OSError, ValueError, KeyError, TypeError) as error:
            # Keep the previous keys (bounded by max_stale). Log the class only, no traceback.
            logger.warning(
                "signing keys could not be fetched", extra={"error": type(error).__name__}
            )
