"""Environment-driven configuration. Must not import Flask or any other ``app`` package."""

from app.config.settings import Settings, load_settings

__all__ = ["Settings", "load_settings"]
