"""PostgreSQL: the authoritative application store (Doc 04). No Flask, no configuration."""

from app.persistence.database import Database

__all__ = ["Database"]
