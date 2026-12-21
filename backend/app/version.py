"""Single source of the API version string reported by /api/v1/health."""

__version__ = "0.1.0"

# Recorded on every analysis run. There is no analysis engine until Phase 7, so this identifies the
# platform's job handling only; Phase 7 gives it real meaning and a bump per behaviour change.
ENGINE_VERSION = "0.0.0"
