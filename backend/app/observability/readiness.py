"""Readiness registry.

*Health* answers "is this process alive?" and never touches a dependency. *Readiness* answers "can
this process do useful work right now?" by running the checks registered here. Phase 1 has no
dependencies, so no checks are registered; later phases register PostgreSQL, Redis and Neo4j checks.
"""

import logging
from collections.abc import Callable

ReadinessCheck = Callable[[], bool]

logger = logging.getLogger(__name__)


class ReadinessRegistry:
    def __init__(self) -> None:
        self._checks: dict[str, ReadinessCheck] = {}
        self._advisory: set[str] = set()

    def register(self, name: str, check: ReadinessCheck, *, critical: bool = True) -> None:
        """Add a check. An advisory (non-critical) one is reported but never makes the process
        not-ready: use it for a dependency whose loss degrades a feature without stopping the rest.
        """
        if name in self._checks:
            raise ValueError(f"readiness check already registered: {name}")
        self._checks[name] = check
        if not critical:
            self._advisory.add(name)

    @property
    def advisory(self) -> frozenset[str]:
        return frozenset(self._advisory)

    def run(self) -> dict[str, bool]:
        """Run every check. A check that raises counts as failed; its error is not exposed."""
        results: dict[str, bool] = {}
        for name, check in self._checks.items():
            try:
                results[name] = bool(check())
            except Exception:
                logger.exception("readiness check raised", extra={"check": name})
                results[name] = False
        return results
