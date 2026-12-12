"""A local identity provider for tests: real key pairs, a real JWKS document served over HTTP, real
signed tokens. It stands where Supabase Auth stands, so the API under test runs unmodified."""

import json
import threading
import time
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa

JWKS_PATH = "/auth/v1/.well-known/jwks.json"


class SigningKey:
    def __init__(self, algorithm: str = "ES256", kid: str | None = None) -> None:
        self.algorithm = algorithm
        self.kid = kid or str(uuid.uuid4())
        self.private: Any
        if algorithm == "ES256":
            self.private = ec.generate_private_key(ec.SECP256R1())
        elif algorithm == "RS256":
            self.private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        else:
            self.private = ed25519.Ed25519PrivateKey.generate()

    def public_jwk(self) -> dict[str, Any]:
        implementation = jwt.get_algorithm_by_name(self.algorithm)
        jwk = json.loads(implementation.to_jwk(self.private.public_key()))
        return {**jwk, "kid": self.kid, "alg": self.algorithm, "use": "sig"}


class LocalIdentityProvider:
    def __init__(self, url: str) -> None:
        self.url = url
        self.keys = [SigningKey("ES256")]
        self.requests = 0

    @property
    def issuer(self) -> str:
        return f"{self.url}/auth/v1"

    def claims(self, **overrides: Any) -> dict[str, Any]:
        """The shape of a Supabase access token. Pass a claim as None to leave it out."""
        now = int(time.time())
        claims: dict[str, Any] = {
            "iss": self.issuer,
            "aud": "authenticated",
            "role": "authenticated",
            "sub": str(uuid.uuid4()),
            "iat": now,
            "exp": now + 3600,
            "email": "person@example.test",
            "is_anonymous": False,
            "app_metadata": {"provider": "google", "providers": ["google"]},
            "user_metadata": {"full_name": "Test Person"},
        }
        claims.update(overrides)
        return {name: value for name, value in claims.items() if value is not None}

    def token(self, *, key: SigningKey | None = None, **overrides: Any) -> str:
        key = key or self.keys[0]
        return jwt.encode(
            self.claims(**overrides),
            key.private,
            algorithm=key.algorithm,
            headers={"kid": key.kid},
        )


@contextmanager
def running_identity_provider() -> Iterator[LocalIdentityProvider]:
    provider: LocalIdentityProvider

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            provider.requests += 1
            if self.path != JWKS_PATH:
                self.send_error(404)
                return
            body = json.dumps({"keys": [k.public_jwk() for k in provider.keys]}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    provider = LocalIdentityProvider(f"http://127.0.0.1:{server.server_port}")
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield provider
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)
