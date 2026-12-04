"""Request-scoped correlation ID, stored in a ContextVar so any log line can include it."""

import re
import uuid
from contextvars import ContextVar

correlation_id_var: ContextVar[str | None] = ContextVar("correlation_id", default=None)

# Only accept caller-supplied IDs that are short and made of safe characters. Anything else is
# replaced, so a client cannot inject newlines or huge values into logs.
_SAFE_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")


def new_correlation_id() -> str:
    return uuid.uuid4().hex


def accept_or_create_correlation_id(candidate: str | None) -> str:
    if candidate is not None and _SAFE_ID.fullmatch(candidate):
        return candidate
    return new_correlation_id()
