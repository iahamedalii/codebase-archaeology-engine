"""Typed accessors for objects the application factory attaches to the Flask app."""

from flask import current_app

from app.config import Settings
from app.observability.readiness import ReadinessRegistry

SETTINGS_KEY = "cae.settings"
READINESS_KEY = "cae.readiness"


def get_settings() -> Settings:
    settings: Settings = current_app.extensions[SETTINGS_KEY]
    return settings


def get_readiness() -> ReadinessRegistry:
    registry: ReadinessRegistry = current_app.extensions[READINESS_KEY]
    return registry
