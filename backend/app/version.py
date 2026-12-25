"""Single source of the API version string reported by /api/v1/health."""

__version__ = "0.1.0"

# Recorded on every analysis run. 0.7.0 is the first with parsing: symbols, imports and excerpts
# (ADR-0018). Bump it whenever what a run records can change, including a parser upgrade.
ENGINE_VERSION = "0.7.0"
