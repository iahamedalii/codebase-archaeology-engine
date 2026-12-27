"""Typed, validated, immutable application settings.

All environment-specific values live here and come from ``CAE_*`` environment variables (or a local,
git-ignored ``.env`` file at the repository root). Nothing else reads ``os.environ``.
"""

import base64
import binascii
import re
import tempfile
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
_REDIS_SCHEMES = ("redis", "rediss")
_LOCAL_REDIS_HOSTS = ("localhost", "127.0.0.1", "::1", "redis")
_NEO4J_SCHEMES = ("bolt", "bolt+s", "bolt+ssc", "neo4j", "neo4j+s", "neo4j+ssc")
_LOCAL_NEO4J_HOSTS = ("localhost", "127.0.0.1", "::1", "neo4j")
_KEY_PREFIX = re.compile(r"^[a-z][a-z0-9_-]{0,31}$")
_APP_SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,63}$")
_CLIENT_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
CALLBACK_PATH = "/github/callback"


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

    # --- Phase 5: queue, workers and job lifecycle (ADR-0015) --------------------------------

    # Redis connection (secret). Redis carries only queue messages and short-lived keys;
    # PostgreSQL stays the record of every job (Doc 04 s5). Use rediss:// for any remote host.
    redis_url: SecretStr | None = None
    # Every Redis key starts with "<prefix>:<env>:" so environments sharing one instance never mix.
    redis_key_prefix: str = "cae"
    queue_name: str = Field(default="analysis", pattern=r"^[a-z][a-z0-9_-]{0,31}$")

    # Submitting an analysis is off unless switched on. Production refuses it (below) until a
    # worker is hosted; local development switches it on in .env.
    analysis_submission_enabled: bool = False

    # Where acquisition puts temporary repository copies, one directory per run.
    workspace_root: Path | None = None

    # --- Phase 6: repository acquisition (ADR-0016, ADR-0017) ------------------------------------

    # The GitHub App that grants repository access. Separate from the GitHub sign-in (Doc 03 s4).
    # The API needs all five; a worker needs only the client id and the private key.
    github_app_client_id: str | None = None
    github_app_client_secret: SecretStr | None = None
    # The App's .pem private key, base64-encoded so that it fits one environment variable.
    github_app_private_key_base64: SecretStr | None = None
    github_app_slug: str | None = None  # the last part of https://github.com/apps/<slug>
    github_app_callback_url: str | None = None  # https://<web origin>/github/callback

    git_executable: str = Field(default="git", min_length=1)
    # Limits approved for Phase 6. A repository over one of the first four is refused or, for one
    # file, that file is left out and listed with the reason.
    acquire_max_repository_mb: int = Field(default=200, ge=1, le=10_000)
    acquire_max_disk_mb: int = Field(default=500, ge=10, le=20_000)
    acquire_max_files: int = Field(default=20_000, ge=1, le=200_000)
    acquire_max_file_bytes: int = Field(default=1_048_576, ge=1_024, le=16_777_216)
    acquire_timeout_seconds: int = Field(default=300, ge=10, le=3_600)
    acquire_history_depth: int = Field(default=100, ge=1, le=1_000)
    # The analysis engine (ADR-0018). The parser runs in its own process: this is what it may use
    # on top of what it needs to start, and how long one file may take.
    parse_memory_mb: int = Field(default=256, ge=64, le=4_096)
    parse_timeout_seconds: int = Field(default=10, ge=1, le=120)
    parse_max_failures: int = Field(default=25, ge=0, le=1_000)
    analysis_max_symbols: int = Field(default=50_000, ge=100, le=500_000)
    analysis_max_imports: int = Field(default=50_000, ge=100, le=500_000)
    # Excerpts of definitions (ADR-0003): per excerpt, per run and per account.
    snippet_max_lines: int = Field(default=40, ge=1, le=200)
    snippet_max_bytes: int = Field(default=4_096, ge=256, le=16_384)
    snippet_max_per_run: int = Field(default=2_000, ge=0, le=20_000)
    snippet_max_run_mb: int = Field(default=2, ge=0, le=50)
    snippet_max_user_mb: int = Field(default=20, ge=0, le=500)
    # Excerpts of configuration, build and documentation files (AM-15): per file and per run. They
    # count towards the account limit above.
    document_max_bytes: int = Field(default=8_192, ge=256, le=8_192)
    document_max_run_mb: int = Field(default=1, ge=0, le=20)

    # How long an idle worker waits on Redis before looking again. Unset: RQ's default (minutes),
    # except on Windows, where a Ctrl+C is only noticed between waits and this is 5 (KI-36).
    worker_idle_wait_seconds: int | None = Field(default=None, ge=1, le=300)

    # --- Phase 8: the graph (ADR-0019) -----------------------------------------------------------

    # Neo4j holds a second, rebuildable copy of a run's structure. Unset (the default, and in
    # production): no graph is built and results are complete without it. The URL carries no
    # credentials; the password is a secret of its own.
    neo4j_uri: str | None = None
    neo4j_user: str = Field(default="neo4j", min_length=1)
    neo4j_password: SecretStr | None = None
    # One run's graph may not be larger than this. Above what the analysis caps can produce.
    graph_max_nodes: int = Field(default=100_000, ge=100, le=1_000_000)
    graph_max_edges: int = Field(default=150_000, ge=100, le=2_000_000)
    graph_query_timeout_seconds: float = Field(default=5.0, ge=0.5, le=60.0)
    # How often the sweeper may queue another attempt for a graph that failed.
    graph_max_auto_repairs: int = Field(default=3, ge=0, le=10)

    # ADR-0005 clause 16: after this many failures caused by the repository or the request, the
    # same repository is refused for a while.
    failure_cooldown_limit: int = Field(default=3, ge=1, le=100)
    failure_cooldown_seconds: int = Field(default=3_600, ge=0, le=86_400)

    # A job is tried at most this many times (transient failures and lost workers only).
    job_max_attempts: int = Field(default=3, ge=1, le=10)
    # A worker must renew its lease to keep a job; a silent one loses it (crash recovery).
    job_lease_seconds: int = Field(default=60, ge=10, le=3_600)
    job_heartbeat_seconds: int = Field(default=15, ge=2, le=600)
    # Hard ceiling on one attempt. Provisional: measured in Phases 6 and 7 (ADR-0015).
    job_max_runtime_seconds: int = Field(default=1_800, ge=30, le=14_400)
    job_retry_base_seconds: int = Field(default=10, ge=1, le=3_600)
    job_retry_max_seconds: int = Field(default=300, ge=1, le=86_400)
    # How often the worker publishes due dispatch records and sweeps for lost workers.
    dispatch_poll_seconds: float = Field(default=2.0, ge=0.2, le=60.0)
    # A queued job with no claim for this long is published again (a Redis that lost its data).
    redelivery_after_seconds: int = Field(default=300, ge=10, le=86_400)
    # After a stop signal the worker lets the running job reach a checkpoint for this long.
    shutdown_grace_seconds: int = Field(default=25, ge=1, le=600)

    # Admission limits (ADR-0005 clauses 11 to 15). Provisional values, revisited with measurements.
    max_active_runs_per_user: int = Field(default=1, ge=1, le=20)
    max_backlog: int = Field(default=20, ge=1, le=10_000)
    submit_rate_limit_per_minute: int = Field(default=6, ge=1, le=600)

    @field_validator(
        "github_app_client_id",
        "github_app_client_secret",
        "github_app_private_key_base64",
        "github_app_slug",
        "github_app_callback_url",
        mode="before",
    )
    @classmethod
    def _blank_is_unset(cls, value: object) -> object:
        return None if isinstance(value, str) and not value.strip() else value

    @model_validator(mode="after")
    def _github_app_is_complete(self) -> Self:
        client_id, key = self.github_app_client_id, self.github_app_private_key_base64
        others = (self.github_app_client_secret, self.github_app_slug, self.github_app_callback_url)
        if client_id is None and key is None and all(value is None for value in others):
            return self
        if client_id is None or key is None:
            raise ValueError("a GitHub App needs both its client id and its private key")
        if not _CLIENT_ID.fullmatch(client_id):
            raise ValueError("github_app_client_id does not look like a GitHub App client id")
        if _decode_private_key(key.get_secret_value()) is None:
            # No echo: it is a private key.
            raise ValueError("github_app_private_key_base64 must be a base64-encoded PEM key")
        if any(value is None for value in others) and any(value is not None for value in others):
            raise ValueError("connecting needs the client secret, slug and callback URL together")
        if self.github_app_slug is not None and not _APP_SLUG.fullmatch(self.github_app_slug):
            raise ValueError("github_app_slug is the last part of https://github.com/apps/<slug>")
        if self.github_app_callback_url is not None:
            parts = urlsplit(self.github_app_callback_url)
            local = parts.scheme == "http" and parts.hostname in ("localhost", "127.0.0.1")
            if (
                parts.path != CALLBACK_PATH
                or parts.query
                or parts.fragment
                or not (parts.scheme == "https" or (local and self.env != "production"))
            ):
                raise ValueError(f"github_app_callback_url is https://<web origin>{CALLBACK_PATH}")
        return self

    @property
    def github_app_configured(self) -> bool:
        return self.github_app_client_id is not None

    @property
    def github_connect_configured(self) -> bool:
        return self.github_app_configured and self.github_app_client_secret is not None

    @property
    def github_private_key(self) -> str | None:
        secret = self.github_app_private_key_base64
        return None if secret is None else _decode_private_key(secret.get_secret_value())

    @property
    def workspace_directory(self) -> Path:
        return self.workspace_root or Path(tempfile.gettempdir()) / "cae-workspaces"

    @model_validator(mode="after")
    def _no_production_submission_before_analysis_exists(self) -> Self:
        # No worker is hosted (D-060), so a production submission would spend quota and wait
        # forever. Remove this together with hosting a worker.
        if self.env == "production" and self.analysis_submission_enabled:
            raise ValueError(
                "analysis_submission_enabled stays off in production until a worker is hosted"
            )
        return self

    @field_validator("redis_key_prefix")
    @classmethod
    def _check_key_prefix(cls, value: str) -> str:
        if not _KEY_PREFIX.fullmatch(value):
            raise ValueError("redis_key_prefix is lower-case letters, digits, '-' and '_'")
        return value

    @field_validator("neo4j_uri", "neo4j_password", mode="before")
    @classmethod
    def _blank_graph_setting_is_unset(cls, value: object) -> object:
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        return None if isinstance(value, str) and not value.strip() else value

    @field_validator("neo4j_uri")
    @classmethod
    def _check_neo4j_uri(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        parts = urlsplit(value)
        if parts.scheme not in _NEO4J_SCHEMES or not parts.hostname:
            raise ValueError("the Neo4j URL looks like bolt://127.0.0.1:17687")
        if parts.username is not None or parts.password is not None:
            raise ValueError("give the Neo4j password in CAE_NEO4J_PASSWORD, not in the URL")
        return value

    @model_validator(mode="after")
    def _neo4j_is_complete_and_encrypted_when_remote(self) -> Self:
        # A password alone is allowed: Compose reads it to start the local database.
        if self.neo4j_uri is None:
            return self
        if self.neo4j_password is None:
            raise ValueError("CAE_NEO4J_URI requires CAE_NEO4J_PASSWORD")
        parts = urlsplit(self.neo4j_uri)
        encrypted = parts.scheme.endswith(("+s", "+ssc"))
        if self.env == "production" and not encrypted and parts.hostname not in _LOCAL_NEO4J_HOSTS:
            raise ValueError("a remote Neo4j in production needs a neo4j+s:// or bolt+s:// URL")
        return self

    @field_validator("redis_url", mode="before")
    @classmethod
    def _check_redis_url(cls, value: object) -> object:
        if isinstance(value, SecretStr):
            value = value.get_secret_value()
        if value is None or (isinstance(value, str) and not value.strip()):
            return None
        parts = urlsplit(str(value).strip())
        if parts.scheme not in _REDIS_SCHEMES or not parts.hostname:
            # No echo of the value: it contains the password.
            raise ValueError("the Redis URL looks like redis://[:password@]host:6379/0")
        return str(value).strip()

    @model_validator(mode="after")
    def _job_timing_is_consistent(self) -> Self:
        if self.job_heartbeat_seconds * 2 > self.job_lease_seconds:
            raise ValueError("job_lease_seconds must be at least twice job_heartbeat_seconds")
        if self.job_retry_max_seconds < self.job_retry_base_seconds:
            raise ValueError("job_retry_max_seconds must not be below job_retry_base_seconds")
        return self

    @model_validator(mode="after")
    def _redis_is_encrypted_when_remote(self) -> Self:
        if self.env != "production" or self.redis_url is None:
            return self
        parts = urlsplit(self.redis_url.get_secret_value())
        if parts.scheme != "rediss" and parts.hostname not in _LOCAL_REDIS_HOSTS:
            raise ValueError("a remote Redis in production needs a rediss:// (TLS) URL")
        return self

    @model_validator(mode="after")
    def _submission_needs_a_queue(self) -> Self:
        if self.analysis_submission_enabled and self.redis_url is None:
            raise ValueError("analysis_submission_enabled requires CAE_REDIS_URL")
        return self

    @property
    def rehearsal_allowed(self) -> bool:
        """The development-only rehearsal handler may be registered (never in production)."""
        return self.env == "development"

    @property
    def redis_namespace(self) -> str:
        return f"{self.redis_key_prefix}:{self.env}"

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


def _decode_private_key(encoded: str) -> str | None:
    try:
        text = base64.b64decode("".join(encoded.split()), validate=True).decode("ascii")
    except (binascii.Error, UnicodeDecodeError, ValueError):
        return None
    return text if "PRIVATE KEY-----" in text else None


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
