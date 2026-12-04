"""Typed, validated, immutable application settings.

All environment-specific values live here and come from ``CAE_*`` environment variables (or a local,
git-ignored ``.env`` file at the repository root). Nothing else reads ``os.environ``.
"""

from pathlib import Path
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/app/config/settings.py -> parents: config, app, backend, <repository root>
REPO_ROOT = Path(__file__).resolve().parents[3]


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

    @property
    def is_production(self) -> bool:
        return self.env == "production"


def load_settings() -> Settings:
    """Read settings from the process environment and the optional ``.env`` file."""
    return Settings()
