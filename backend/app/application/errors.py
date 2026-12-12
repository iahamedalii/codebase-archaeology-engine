"""Failures a use case can report. ``app.api.errors`` maps each to a safe HTTP response."""


class AccountSuspendedError(Exception):
    pass


class ResourceNotFoundError(Exception):
    """Missing, or not the caller's: deliberately indistinguishable."""


class StoreUnavailableError(Exception):
    pass
