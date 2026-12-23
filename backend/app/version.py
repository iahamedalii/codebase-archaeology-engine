"""Single source of the API version string reported by /api/v1/health."""

__version__ = "0.1.0"

# Recorded on every analysis run. There is no analysis engine until Phase 7; 0.6.0 identifies the
# acquisition and inventory rules. Bump it whenever what a run records can change.
ENGINE_VERSION = "0.6.0"
