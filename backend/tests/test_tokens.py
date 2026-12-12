"""Access-token verification against a real local JWKS endpoint (ADR-0013)."""

import base64
import json
import time
import uuid
from typing import Any

import jwt
import pytest

from app.auth import InvalidTokenError, TokenVerifier
from identity_provider import LocalIdentityProvider, SigningKey


def _verifier(idp: LocalIdentityProvider) -> TokenVerifier:
    return TokenVerifier.for_supabase(idp.url)


def test_a_valid_token_proves_the_identity(idp: LocalIdentityProvider) -> None:
    subject = uuid.uuid4()
    identity = _verifier(idp).verify(idp.token(sub=str(subject)))
    assert identity.subject == subject
    assert identity.provider == "google"
    assert identity.email == "person@example.test"
    assert identity.display_name == "Test Person"


@pytest.mark.parametrize("algorithm", ["ES256", "RS256", "EdDSA"])
def test_every_asymmetric_algorithm_supabase_uses_is_accepted(
    idp: LocalIdentityProvider, algorithm: str
) -> None:
    idp.keys = [SigningKey(algorithm)]
    assert _verifier(idp).verify(idp.token()).provider == "google"


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": int(time.time()) - 120},
        {"iss": "https://another-project.supabase.co/auth/v1"},
        {"aud": "something-else"},
        {"role": "anon"},
        {"role": "service_role"},
        {"is_anonymous": True},
        {"sub": "not-a-uuid"},
        {"app_metadata": {"provider": "email", "providers": ["email"]}},
        {"app_metadata": None},
    ],
    ids=[
        "expired",
        "other-issuer",
        "other-audience",
        "anon-key-role",
        "service-role",
        "anonymous-session",
        "bad-subject",
        "password-sign-up",
        "no-provider",
    ],
)
def test_a_token_that_fails_any_check_is_rejected(
    idp: LocalIdentityProvider, overrides: dict[str, Any]
) -> None:
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(idp.token(**overrides))


@pytest.mark.parametrize("claim", ["exp", "iat", "sub", "aud", "iss"])
def test_required_claims_cannot_be_left_out(idp: LocalIdentityProvider, claim: str) -> None:
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(idp.token(**{claim: None}))


def test_a_user_editable_claim_cannot_grant_a_provider(idp: LocalIdentityProvider) -> None:
    token = idp.token(app_metadata={"provider": "email"}, user_metadata={"provider": "google"})
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(token)


def test_a_signature_by_another_key_with_the_same_id_is_rejected(
    idp: LocalIdentityProvider,
) -> None:
    impostor = SigningKey("ES256", kid=idp.keys[0].kid)
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(idp.token(key=impostor))


def test_an_unknown_key_id_is_rejected(idp: LocalIdentityProvider) -> None:
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(idp.token(key=SigningKey("ES256")))


def test_a_shared_secret_token_is_never_accepted(idp: LocalIdentityProvider) -> None:
    forged = jwt.encode(idp.claims(), "s" * 64, algorithm="HS256", headers={"kid": idp.keys[0].kid})
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(forged)


def test_an_unsigned_token_is_rejected(idp: LocalIdentityProvider) -> None:
    def part(value: dict[str, Any]) -> str:
        return base64.urlsafe_b64encode(json.dumps(value).encode()).decode().rstrip("=")

    unsigned = f"{part({'alg': 'none', 'kid': idp.keys[0].kid})}.{part(idp.claims())}."
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(unsigned)


def test_a_tampered_payload_is_rejected(idp: LocalIdentityProvider) -> None:
    header, _, signature = idp.token().split(".")
    _, other_payload, _ = idp.token(email="someone-else@example.test").split(".")
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(f"{header}.{other_payload}.{signature}")


@pytest.mark.parametrize("token", ["", "garbage", "a.b.c", "x" * 9000])
def test_garbage_is_rejected_without_fetching_keys(idp: LocalIdentityProvider, token: str) -> None:
    with pytest.raises(InvalidTokenError):
        _verifier(idp).verify(token)
    assert idp.requests == 0


def test_the_display_name_is_cleaned_and_bounded(idp: LocalIdentityProvider) -> None:
    token = idp.token(user_metadata={"name": "a\x00b\n" + "c" * 500})
    name = _verifier(idp).verify(token).display_name
    assert name is not None
    assert name.startswith("abc")
    assert len(name) == 200
