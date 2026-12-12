"""Engine and session lifecycle."""

import logging
from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import create_engine, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from app.persistence.models import User

logger = logging.getLogger(__name__)


class Database:
    """One per process. Connections are opened lazily, so creating it never touches the network."""

    def __init__(self, url: str) -> None:
        self._engine = create_engine(
            url,
            pool_size=3,  # free-tier pooler: connections are scarce
            max_overflow=2,
            pool_timeout=5,
            pool_pre_ping=True,  # a paused or restarted database leaves dead connections behind
            pool_recycle=1800,
            hide_parameters=True,  # bound parameters (emails) must not reach logs through errors
            connect_args={"connect_timeout": 5},
        )
        self._sessions = sessionmaker(self._engine, expire_on_commit=False)

    @contextmanager
    def transaction(self) -> Iterator[Session]:
        """A session that commits on success and rolls back on any exception."""
        with self._sessions.begin() as session:
            yield session

    def ping(self) -> bool:
        """Readiness: reachable, migrated, and this role may read the table."""
        try:
            with self._sessions() as session:
                session.execute(select(User.id).limit(1))
        except SQLAlchemyError as error:
            logger.warning("database check failed", extra={"error": type(error).__name__})
            return False
        return True

    def dispose(self) -> None:
        self._engine.dispose()
