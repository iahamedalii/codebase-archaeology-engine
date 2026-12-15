"""Failures a use case can report. ``app.api.errors`` maps those an endpoint can raise to safe HTTP
responses; Phase 4's quota, analysis and deletion failures get theirs with their endpoints.
"""

from datetime import datetime


class AccountSuspendedError(Exception):
    pass


class ResourceNotFoundError(Exception):
    """Missing, or not the caller's: deliberately indistinguishable."""


class StoreUnavailableError(Exception):
    pass


class InvalidRequestError(Exception):
    """A value a caller supplied is not acceptable. The message is safe to show."""


class QuotaExceededError(Exception):
    def __init__(self, *, limit: int, retry_at: datetime | None) -> None:
        super().__init__("the analysis quota is used up")
        self.limit = limit
        self.retry_at = retry_at  # None when the tier allows no analyses at all


class IdempotencyConflictError(Exception):
    """An idempotency key was reused for a different request."""


class ResourceBusyError(Exception):
    """A job is still active; it must finish or be cancelled first."""


class RetryNotAllowedError(Exception):
    """Only a run that failed because of the platform, and was refunded, can be retried."""
