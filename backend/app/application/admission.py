"""Limits on how much work one account, and the platform, will take on (ADR-0005 clauses 11 to 15).

Three different limits, checked in this order and reported differently so a person knows what to do:

* a request **rate** per account (a burst of submissions, however many succeed),
* **active runs** per account (one analysis at a time, by default),
* the platform's **backlog** (how many analyses may be waiting or running at all).

The daily quota is separate and lives in ``QuotaService``. Numbers come from configuration.
"""

import logging
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from sqlalchemy.orm import Session

from app.application.errors import (
    BacklogFullError,
    RateLimitedError,
    StoreUnavailableError,
    TooManyActiveRunsError,
)
from app.persistence import jobs

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class RateDecision:
    allowed: bool
    retry_after: int  # seconds, meaningful when not allowed


class RateLimiterUnavailableError(Exception):
    """The limiter's store could not be asked. Submission refuses rather than skip the limit."""


class RateLimiter(Protocol):
    def hit(self, key: str, *, limit: int, window_seconds: int) -> RateDecision:
        """Count one request against ``key`` and say whether it is within ``limit`` per window.

        Implementations decide what an unreachable store means; the submission path does not
        proceed on an unknown answer (see ``Admission.limit_rate``).
        """
        ...


@dataclass(frozen=True)
class AdmissionPolicy:
    max_active_runs_per_user: int
    max_backlog: int
    submit_rate_limit: int
    rate_window_seconds: int = 60


class Admission:
    def __init__(self, policy: AdmissionPolicy, limiter: RateLimiter | None) -> None:
        self._policy = policy
        self._limiter = limiter

    def limit_rate(self, user_id: UUID) -> None:
        """Before any work: refuse a burst. Without a limiter there is no burst protection."""
        if self._limiter is None:
            return
        try:
            decision = self._limiter.hit(
                f"submit:{user_id}",
                limit=self._policy.submit_rate_limit,
                window_seconds=self._policy.rate_window_seconds,
            )
        except RateLimiterUnavailableError as error:
            raise StoreUnavailableError from error
        if not decision.allowed:
            raise RateLimitedError(retry_after=decision.retry_after)

    def check_capacity(self, session: Session, user_id: UUID) -> None:
        """Inside the submission transaction, after the account lock."""
        if (
            jobs.count_active_jobs_of_owner(session, user_id)
            >= self._policy.max_active_runs_per_user
        ):
            raise TooManyActiveRunsError(limit=self._policy.max_active_runs_per_user)
        if jobs.count_active_jobs(session) >= self._policy.max_backlog:
            raise BacklogFullError
