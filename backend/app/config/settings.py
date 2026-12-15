"""Typed, validated, immutable application settings.

All environment-specific values live here and come from ``CAE_*`` environment variables (or a local,
git-ignored ``.env`` file at the repository root). Nothing else reads ``os.environ``.
"""

import re
from pathlib import Path
from typing import Annotated, Literal, Self
from urllib.parse import parse_qs, urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict

# backend/app/config/settings.py -> parents: config, app, backend, <repository root>
REPO_ROOT = Path(__file__).resolve().parents[3]

# An origin is scheme + host [+ port] and nothing else: no path, no trailing slash, no wildcard.
# Browsers send exactly this form in the ``Origin`` header, so the allowlist is compared verbatim.
_ORIGIN = re.compile(r"^https?://[A-Za-z0-9](?:[A-Za-z0-9.-]*[A-Za-z0-9])?(?::\d{1,5})?$")
_COMMIT = re.compile(r"^[0-9a-f]{7,64}$")
# Upper bound on how many proxies may sit in front of the API (see ADR-0011).
MAX_TRUSTED_PROXIES = 5
# The SQLAlchemy driver this project uses (psycopg 3). Dashboards hand out "postgresql://" URLs.
_DB_DRIVER = "postgresql+psycopg"
_DB_SCHEMES = ("postgres", "postgresql", _DB_DRIVER)
# Hosts reached without leaving the machine (or the local Compose network).
_LOCAL_DB_HOSTS = ("localhost", "127.0.0.1", "::1", "db")
# sslmode values that actually encrypt. "prefer", "allow" and "disable" can send data in clear text.
_ENCRYPTED_SSLMODES = ("require", "verify-ca", "verify-full")


_TIER_NAME = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
DEFAULT_QUOTA_TIER = "free"


class QuotaTier(BaseModel):
    """One tier's analysis quota (ADR-0005). Defaults are the approved values."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    analyses: int = Field(default=2, ge=0, le=1_000)
    window_hours: int = Field(default=24, ge=1, le=720)
    # Refunds for cancellations and early failures the user caused, per window.
    user_refunds: int = Field(default=4, ge=0, le=1_000)


class Settings(BaseSettings):
    """Configuration for the API process. Safe defaults; override with ``CAE_<NAME>``."""

    model_config = SettingsConfigDict(
        env_prefix="CAE_",
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
        frozen=True,
        # A rejected value may be a database URL with its password: never echo input in errors.
        hide_input_in_errors=True,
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

    # --- Phase 3: identity and account data (ADR-0013) -------------------------------------------

    # The Supabase project URL, e.g. https://abcdefgh.supabase.co. Public (the browser uses it too).
    # The API reads the project's public signing keys from it; no Supabase secret is ever needed.
    supabase_url: str | None = None

    # PostgreSQL connection of the running API (secret). On Render + Supabase this must be the
    # *session pooler* string: the direct database host is IPv6-only on the free plan.
    database_url: SecretStr | None = None

    # Connection used only by `alembic upgrade` (it may change the schema). Falls back to
    # database_url. In deployments it is a different, more privileged role than the API's.
    migration_database_url: SecretStr | None = None

    # --- Phase 4: analysis quota (ADR-0005) ------------------------------------------------------

    # JSON keyed by tier name. The one place quota numbers are configured.
    quota_tiers: dict[str, QuotaTier] = Field(
        default_factory=lambda: {DEFAULT_QUOTA_TIER: QuotaTier()}
    )

    @field_validator("quota_tiers")
    @classmethod
    def _check_tiers(cls, tiers: dict[str, QuotaTier]) -> dict[str, QuotaTier]:
        if DEFAULT_QUOTA_TIER not in tiers:
            raise ValueError(f"quota_tiers must define the {DEFAULT_QUOTA_TIER!r} tier")
        if not all(_TIER_NAME.fullmatch(name) for name in tiers):
            raise ValueError("quota tier names are lower-case letters, digits, '-' and '_'")
        return tiers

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

    @field_validator("supabase_url", mode="before")
    @classmethod
    def _check_supabase_url(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        cleaned = str(value).strip().rstrip("/")
        if not _ORIGIN.fullmatch(cleaned):
            raise ValueError("supabase_url must be scheme://host[:port] with no path")
        return cleaned

    @field_validator("database_url", "migration_database_url", mode="before")
    @classmethod
    def _check_database_url(cls, value: object) -> object:
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        parts = urlsplit(str(value).strip())
        if parts.scheme not in _DB_SCHEMES or not parts.hostname or len(parts.path) < 2:
            # Deliberately no echo of the value: it contains the password.
            raise ValueError("database URLs look like postgresql://user:password@host:5432/name")
        return urlunsplit(parts._replace(scheme=_DB_DRIVER))

    @model_validator(mode="after")
    def _production_origins_use_https(self) -> Self:
        if self.env == "production":
            insecure = [o for o in self.cors_allowed_origins if not o.startswith("https://")]
            if insecure:
                raise ValueError(f"production CORS origins must use https: {insecure}")
        return self

    @model_validator(mode="after")
    def _production_requirements(self) -> Self:
        if self.env != "production":
            return self
        if self.supabase_url is not None and not self.supabase_url.startswith("https://"):
            raise ValueError("production supabase_url must use https")
        # Fail at start-up, not on the first sign-in: a host such as Render then keeps the previous
        # working deployment running instead of replacing it with a broken one.
        missing = [
            f"CAE_{name.upper()}"
            for name in ("supabase_url", "database_url")
            if getattr(self, name) is None
        ]
        if missing:
            raise ValueError(f"production requires {', '.join(missing)}")
        for secret in (self.database_url, self.migration_database_url):
            if secret is None:
                continue
            mode = _sslmode(secret.get_secret_value())
            if mode is not None and mode not in _ENCRYPTED_SSLMODES:
                raise ValueError(f"production database URLs need sslmode in {_ENCRYPTED_SSLMODES}")
        return self

    @property
    def runtime_database_url(self) -> str | None:
        """The API's connection string, with TLS demanded for any remote host."""
        return None if self.database_url is None else _demand_tls(self.database_url)

    @property
    def schema_database_url(self) -> str | None:
        """The connection string migrations use."""
        secret = self.migration_database_url or self.database_url
        return None if secret is None else _demand_tls(secret)

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def _sslmode(url: str) -> str | None:
    return parse_qs(urlsplit(url).query).get("sslmode", [None])[-1]


def _demand_tls(secret: SecretStr) -> str:
    """libpq's default ("prefer") silently falls back to clear text; do not allow that remotely."""
    url = secret.get_secret_value()
    parts = urlsplit(url)
    if parts.hostname in _LOCAL_DB_HOSTS or _sslmode(url) is not None:
        return url
    query = f"{parts.query}&sslmode=require" if parts.query else "sslmode=require"
    return urlunsplit(parts._replace(query=query))


def load_settings() -> Settings:
    """Read settings from the process environment and the optional ``.env`` file."""
    return Settings()
