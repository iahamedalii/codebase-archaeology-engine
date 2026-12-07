"""Typed, validated, immutable application settings.

All environment-specific values live here and come from ``CAE_*`` environment variables (or a local,
git-ignored ``.env`` file at the repository root). Nothing else reads ``os.environ``.
"""

import re
from pathlib import Path
from typing import Annotated, Literal, Self

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# backend/app/config/settings.py -> parents: config, app, backend, <repository root>
REPO_ROOT = Path(__file__).resolve().parents[3]

# An origin is scheme + host [+ port] and nothing else: no path, no trailing slash, no wildcard.
# Browsers send exactly this form in the ``Origin`` header, so the allowlist is compared verbatim.
_ORIGIN = re.compile(r"^https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d{1,5})?$")
_COMMIT = re.compile(r"^[0-9a-f]{7,64}$")
# Upper bound on how many proxies may sit in front of the API (see ADR-0011).
MAX_TRUSTED_PROXIES = 5


class Settings(BaseSettings):
    """Configuration for the API process. Safe defaults; override with ``CAE_<NAME>``."""

    model_config = SettingsConfigDict(
        env_prefix="CAE_",
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
    )

    env: Literal["development", "test", "production"] = "development"
    service_name: str = Field(default="cae-api", min_length=1, max_length=64)
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    log_format: Literal["json", "console"] = "json"
    # Resource bound (Doc 02 s13): the largest request body the API will read.
    max_request_bytes: int = Field(default=1_048_576, ge=1_024, le=16_777_216)

    # Cross-origin browser access (ADR-0011). Comma-separated exact origins, e.g.
    # "https://codeatlas.example.workers.dev". Empty (the default) disables CORS entirely. CORS only
    # tells a *browser* which sites may read responses; it is not authentication or access control.
    cors_allowed_origins: Annotated[tuple[str, ...], NoDecode] = ()

    # How many reverse proxies sit in front of the API and are trusted to set X-Forwarded-For.
    # 0 (the default) means forwarded headers are ignored. Raise it only after the real proxy chain
    # has been established with the procedure in docs/setup/DEPLOYMENT.md (ADR-0011).
    trusted_proxy_count: int = Field(default=0, ge=0, le=MAX_TRUSTED_PROXIES)

    # Temporary diagnostic for the proxy-chain procedure: also log the socket peer address and the
    # raw forwarding headers on every request. Off by default because they contain client IPs.
    log_forwarded_headers: bool = False

    # The Git commit this build was made from, so a deployment can prove what it is running.
    build_commit: str | None = None

    @field_validator("cors_allowed_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return tuple(part.strip() for part in value.split(",") if part.strip())
        return value

    @field_validator("cors_allowed_origins")
    @classmethod
    def _check_origins(cls, origins: tuple[str, ...]) -> tuple[str, ...]:
        for origin in origins:
            if not _ORIGIN.fullmatch(origin):
                raise ValueError(
                    f"invalid CORS origin {origin!r}: use scheme://host[:port] exactly, with no "
                    "path, trailing slash or wildcard"
                )
        return tuple(dict.fromkeys(origins))  # drop duplicates, keep order

    @field_validator("build_commit", mode="before")
    @classmethod
    def _check_commit(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        if not isinstance(value, str) or not _COMMIT.fullmatch(value.strip().lower()):
            raise ValueError("build_commit must be a hexadecimal Git commit hash (7 to 64 chars)")
        return value.strip().lower()

    @model_validator(mode="after")
    def _production_origins_use_https(self) -> Self:
        if self.env == "production":
            insecure = [o for o in self.cors_allowed_origins if not o.startswith("https://")]
            if insecure:
                raise ValueError(f"production CORS origins must use https: {insecure}")
        return self

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def load_settings() -> Settings:
    """Read settings from the process environment and the optional ``.env`` file."""
    return Settings()
