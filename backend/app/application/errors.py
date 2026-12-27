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


class RateLimitedError(Exception):
    """Too many requests from this account in a short time (not the same as the daily quota)."""

    def __init__(self, *, retry_after: int) -> None:
        super().__init__("rate limited")
        self.retry_after = max(1, retry_after)


class TooManyActiveRunsError(Exception):
    """The account already has as many analyses waiting or running as it may."""

    def __init__(self, *, limit: int) -> None:
        super().__init__("too many active analyses")
        self.limit = limit


class BacklogFullError(Exception):
    """The platform as a whole has as many analyses waiting as it will take."""


class SubmissionUnavailableError(Exception):
    """Submitting analyses is switched off in this deployment (CAE_ANALYSIS_SUBMISSION_ENABLED)."""


class RepositoryRejectedError(Exception):
    """The repository cannot be accepted. ``code`` and the message are safe to show."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class RepositoryCooldownError(Exception):
    """This repository failed several times in a row for reasons of its own (ADR-0005)."""

    def __init__(self, *, retry_after: int) -> None:
        super().__init__("repository in cooldown")
        self.retry_after = max(1, retry_after)


class GraphNotAvailableError(Exception):
    """The graph cannot be read now. ``reason`` and ``graph_status`` are short codes."""

    def __init__(self, reason: str, graph_status: str) -> None:
        super().__init__(reason)
        self.reason = reason
        self.graph_status = graph_status


class GraphAlreadyBuiltError(Exception):
    """A rebuild was asked for a graph that is validated and present."""


class GitHubNotConfiguredError(Exception):
    pass


class GitHubNotConnectedError(Exception):
    pass


class GitHubConnectError(Exception):
    """The connection attempt cannot be trusted or completed. Start it again."""


class GitHubUnavailableError(Exception):
    pass
