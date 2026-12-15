"""How use cases report an unreachable or overloaded database."""

from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy.exc import InterfaceError, OperationalError
from sqlalchemy.exc import TimeoutError as PoolTimeoutError

from app.application.errors import StoreUnavailableError


@contextmanager
def store_errors() -> Iterator[None]:
    """Lost connections, pool exhaustion and lock or statement timeouts become one failure."""
    try:
        yield
    except (OperationalError, InterfaceError, PoolTimeoutError) as error:
        raise StoreUnavailableError from error
