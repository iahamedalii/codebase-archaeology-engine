"""Quota under real concurrent transactions (ADR-0005 clause 3)."""

import time
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from functools import partial
from threading import Barrier
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text

from app.application.analyses import RepositoryRef, SubmissionOutcome
from app.application.errors import QuotaExceededError, StoreUnavailableError
from app.application.quota import RefundOutcome
from conftest import Services, create_account, run_sql

WORKERS = 8


def _together[Result](calls: list[Callable[[], Result]]) -> list[Result | Exception]:
    """Start every call at the same moment, each on its own connection."""
    barrier = Barrier(len(calls), timeout=10)

    def run(call: Callable[[], Result]) -> Result | Exception:
        barrier.wait()
        try:
            return call()
        except Exception as error:  # returned, so the test can count outcomes
            return error

    with ThreadPoolExecutor(max_workers=len(calls)) as pool:
        return list(pool.map(run, calls))


def test_simultaneous_submissions_cannot_exceed_the_quota(services: Services) -> None:
    account = create_account(services.url)
    results = _together(
        [
            partial(services.analyses.submit, account, RepositoryRef("octo", f"repo-{n}"))
            for n in range(WORKERS)
        ]
    )
    refused = [r for r in results if isinstance(r, QuotaExceededError)]
    unexpected = [r for r in results if isinstance(r, Exception) and r not in refused]
    assert unexpected == []
    assert len(refused) == WORKERS - 2
    assert run_sql(services.url, "select count(*) from app.usage_events") == [(2,)]
    assert run_sql(services.url, "select count(*) from app.analysis_runs") == [(2,)]


@pytest.mark.parametrize(
    ("key", "others"),
    [(None, SubmissionOutcome.ALREADY_ACTIVE), ("key-00000001", SubmissionOutcome.REPLAYED)],
)
def test_simultaneous_identical_submissions_create_one_run(
    services: Services, key: str | None, others: SubmissionOutcome
) -> None:
    account = create_account(services.url)
    repository = RepositoryRef("octo", "widgets")
    results = _together(
        [
            partial(services.analyses.submit, account, repository, idempotency_key=key)
            for _ in range(WORKERS)
        ]
    )
    errors = [r for r in results if isinstance(r, Exception)]
    assert errors == []
    outcomes = sorted(r.outcome for r in results)  # type: ignore[union-attr]
    assert outcomes == sorted([SubmissionOutcome.CREATED] + [others] * (WORKERS - 1))
    assert run_sql(services.url, "select count(*) from app.usage_events") == [(1,)]


def test_simultaneous_refunds_return_one_unit(services: Services) -> None:
    account = create_account(services.url)
    run = services.analyses.submit(account, RepositoryRef("octo", "widgets")).run_id
    results = _together(
        [partial(services.quota.refund, run, "platform_failure") for _ in range(WORKERS)]
    )
    assert sorted(str(r) for r in results) == sorted(
        [RefundOutcome.REFUNDED] + [RefundOutcome.ALREADY_REFUNDED] * (WORKERS - 1)
    )


LOCK = "select 1 from app.users where id = :id for no key update"
SPEND = (
    "insert into app.usage_events (user_id, kind, reason, run_id, tier, limit_applied, "
    "window_seconds) values (:id, 'reservation', 'new_analysis', :run, 'free', 2, 86400)"
)
WAITING = (
    "select count(*) from pg_stat_activity "
    "where datname = current_database() and wait_event_type = 'Lock'"
)


def test_a_submission_counts_only_after_the_one_ahead_of_it_commits(services: Services) -> None:
    """A fixed interleaving, so this cannot pass by luck: while another transaction holds the
    account and spends the whole quota, a submission must wait, then see what was spent.
    """
    account = create_account(services.url)
    engine = create_engine(services.url)
    try:
        with ThreadPoolExecutor(max_workers=1) as pool, engine.connect() as holder:
            transaction = holder.begin()
            holder.execute(text(LOCK), {"id": account.id})
            pending = pool.submit(
                services.analyses.submit, account, RepositoryRef("octo", "widgets")
            )

            deadline = time.monotonic() + 2  # shorter than the lock timeout
            while run_sql(services.url, WAITING) == [(0,)]:
                assert not pending.done(), "the submission did not wait for the account lock"
                assert time.monotonic() < deadline, "the submission never reached the lock"
                time.sleep(0.02)

            for _ in range(2):
                holder.execute(text(SPEND), {"id": account.id, "run": uuid4()})
            transaction.commit()

            with pytest.raises(QuotaExceededError):
                pending.result(timeout=10)
    finally:
        engine.dispose()


def test_a_stuck_account_lock_fails_cleanly_instead_of_waiting_forever(
    services: Services,
) -> None:
    account = create_account(services.url)
    engine = create_engine(services.url)
    try:
        with engine.connect() as holder:
            holder.begin()
            holder.execute(text(LOCK), {"id": account.id})
            started = time.monotonic()
            with pytest.raises(StoreUnavailableError):
                services.analyses.submit(account, RepositoryRef("octo", "widgets"))
            assert time.monotonic() - started < 9
    finally:
        engine.dispose()
