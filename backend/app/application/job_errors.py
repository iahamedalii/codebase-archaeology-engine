"""How a piece of work tells the job system what went wrong (Doc 03 s13.1).

A handler raises one of these; the lifecycle decides what each means for the job, the run and the
quota. Codes are short, stable, upper-case identifiers: they are stored and shown, never free text,
so they cannot carry repository content or secrets.
"""

import re

_CODE = re.compile(r"[A-Z][A-Z0-9_]{1,63}")


def _checked(code: str) -> str:
    if not _CODE.fullmatch(code):
        raise ValueError("a failure code is 2 to 64 upper-case letters, digits and '_'")
    return code


class TransientJobError(Exception):
    """Something outside the job failed for a while (GitHub, the network). Worth trying again."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = _checked(code)


class PermanentJobError(Exception):
    """Trying again would give the same result.

    ``user_caused`` says whose doing it is: an unreachable repository or a limit the repository
    exceeds is the user's, a missing capability is the platform's. It decides whether the failure
    is refunded (ADR-0005).
    """

    def __init__(self, code: str, *, user_caused: bool = True) -> None:
        super().__init__(code)
        self.code = _checked(code)
        self.user_caused = user_caused


class JobCancelled(Exception):
    """The user asked for the job to stop and the handler noticed at a checkpoint."""


class ShutdownRequested(Exception):
    """The worker was told to stop. The job goes back to the queue without using an attempt."""


class LeaseLostError(Exception):
    """This worker no longer owns the attempt. It must stop and write nothing more."""
