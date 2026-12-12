"""The signing-key cache: refresh limits, failures and what is never accepted."""

import json

import pytest

from app.auth import KeysUnavailableError, SigningKeys
from identity_provider import SigningKey


class _Source:
    """The fetch function and the clock, both under the test's control."""

    def __init__(self, *keys: SigningKey) -> None:
        self.document = json.dumps({"keys": [k.public_jwk() for k in keys]}).encode()
        self.calls = 0
        self.failing = False
        self.now = 1000.0

    def fetch(self, _url: str) -> bytes:
        self.calls += 1
        if self.failing:
            raise OSError("unreachable")
        return self.document

    def keys(self) -> SigningKeys:
        return SigningKeys("https://x.invalid/jwks", fetch=self.fetch, clock=lambda: self.now)


def test_keys_are_fetched_once_and_cached() -> None:
    key = SigningKey()
    source = _Source(key)
    keys = source.keys()
    for _ in range(5):
        assert keys.get(key.kid) is not None
    assert source.calls == 1


def test_random_key_ids_cannot_make_the_api_hammer_the_provider() -> None:
    source = _Source(SigningKey())
    keys = source.keys()
    for n in range(50):
        assert keys.get(f"made-up-{n}") is None
    assert source.calls == 1
    source.now += 31
    keys.get("made-up-again")
    assert source.calls == 2


def test_a_rotated_key_is_picked_up_after_the_refresh_interval() -> None:
    old, new = SigningKey(), SigningKey()
    source = _Source(old)
    keys = source.keys()
    assert keys.get(old.kid) is not None
    source.document = json.dumps({"keys": [new.public_jwk()]}).encode()
    source.now += 31
    assert keys.get(new.kid) is not None
    assert keys.get(old.kid) is None


def test_cached_keys_survive_a_provider_outage_for_a_bounded_time() -> None:
    key = SigningKey()
    source = _Source(key)
    keys = source.keys()
    assert keys.get(key.kid) is not None
    source.failing = True
    source.now += 900  # past the 10 minute freshness, within the 1 hour limit
    assert keys.get(key.kid) is not None
    source.now += 3600
    with pytest.raises(KeysUnavailableError):
        keys.get(key.kid)


def test_no_keys_at_all_is_unavailable_and_recovers() -> None:
    key = SigningKey()
    source = _Source(key)
    source.failing = True
    keys = source.keys()
    assert keys.available() is False
    with pytest.raises(KeysUnavailableError):
        keys.get(key.kid)
    assert source.calls == 1  # the second question did not refetch immediately
    source.failing = False
    source.now += 31
    assert keys.available() is True


@pytest.mark.parametrize(
    "document",
    [
        b'{"keys": []}',  # a project still signing with a shared secret publishes nothing
        b'{"keys": [{"kty": "oct", "kid": "shared", "k": "c2VjcmV0"}]}',
        b"<html>not json</html>",
        b"[]",
    ],
)
def test_documents_without_a_usable_public_key_give_nothing(document: bytes) -> None:
    source = _Source()
    source.document = document
    assert source.keys().available() is False
