"""Typed accessors for objects the application factory attaches to the Flask app."""

from flask import current_app

from app.application.accounts import AccountService
from app.application.services import ApiServices
from app.auth import TokenVerifier
from app.config import Settings
from app.observability.readiness import ReadinessRegistry

SETTINGS_KEY = "cae.settings"
READINESS_KEY = "cae.readiness"
VERIFIER_KEY = "cae.token_verifier"
ACCOUNTS_KEY = "cae.accounts"
SERVICES_KEY = "cae.services"


def get_settings() -> Settings:
    settings: Settings = current_app.extensions[SETTINGS_KEY]
    return settings


def get_readiness() -> ReadinessRegistry:
    registry: ReadinessRegistry = current_app.extensions[READINESS_KEY]
    return registry


def get_token_verifier() -> TokenVerifier | None:
    """None when this process has no identity provider configured."""
    verifier: TokenVerifier | None = current_app.extensions[VERIFIER_KEY]
    return verifier


def get_accounts() -> AccountService | None:
    """None when this process has no database configured."""
    accounts: AccountService | None = current_app.extensions[ACCOUNTS_KEY]
    return accounts


def get_services() -> ApiServices | None:
    """None when this process has no database configured."""
    services: ApiServices | None = current_app.extensions[SERVICES_KEY]
    return services
