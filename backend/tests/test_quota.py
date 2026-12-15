"""The quota rules of ADR-0005, against a real database."""

from datetime import timedelta
from uuid import UUID, uuid4

import pytest
from pydantic import ValidationError

from app.application.accounts import Account
from app.application.analyses import RepositoryRef
from app.application.errors import (
    InvalidRequestError,
    QuotaExceededError,
    ResourceNotFoundError,
)
from app.application.quota import QuotaPolicy, RefundOutcome
from app.config import Settings
from app.persistence import ledger
from conftest import Services, build_services, create_account, finish_jobs, run_sql

DAY = timedelta(hours=24)


def _submit(services: Services, account: Account, name: str) -> UUID:
    return services.analyses.submit(account, RepositoryRef("octo", name)).run_id


def _age(url: str, run_id: UUID, interval: str) -> None:
    """Move a ledger entry into the past (the test connects as the owner; the API cannot)."""
    run_sql(
        url,
        "update app.usage_events set created_at = now() - cast(:interval as interval) "
        "where run_id = :run",
        interval=interval,
        run=run_id,
    )


def test_the_approved_default_is_two_per_day(services: Services) -> None:
    account = create_account(services.url)
    status = services.quota.status(account)
    assert (status.limit, status.used, status.remaining, status.next_available_at) == (
        2,
        0,
        2,
        None,
    )


def test_the_third_analysis_is_refused_and_says_when_to_return(services: Services) -> None:
    account = create_account(services.url)
    first = _submit(services, account, "one")
    _age(services.url, first, "1 hour")
    _submit(services, account, "two")

    with pytest.raises(QuotaExceededError) as refused:
        _submit(services, account, "three")

    status = services.quota.status(account)
    assert refused.value.limit == 2
    assert refused.value.retry_at == status.next_available_at
    ((first_made,),) = run_sql(
        services.url, "select created_at from app.usage_events where run_id = :run", run=first
    )
    assert refused.value.retry_at == first_made + DAY  # type: ignore[operator]


def test_a_refused_request_writes_nothing(services: Services) -> None:
    account = create_account(services.url)
    _submit(services, account, "one")
    _submit(services, account, "two")
    with pytest.raises(QuotaExceededError):
        _submit(services, account, "three")

    for table in ("repository_sources", "analysis_runs", "jobs", "dispatch_outbox", "usage_events"):
        assert run_sql(services.url, f"select count(*) from app.{table}") == [(2,)], table


def test_an_entry_stops_counting_after_the_window(services: Services) -> None:
    account = create_account(services.url)
    first, second = _submit(services, account, "one"), _submit(services, account, "two")
    _age(services.url, first, "23 hours 59 minutes")
    assert services.quota.status(account).used == 2
    _age(services.url, first, "24 hours 1 minute")
    _age(services.url, second, "24 hours 1 minute")
    assert services.quota.status(account).used == 0


def test_the_window_edge_itself_has_expired(services: Services) -> None:
    account = create_account(services.url)
    run = _submit(services, account, "one")
    with services.database.transaction() as session:
        entry = ledger.find_reservation_for_run(session, run)
        assert entry is not None
        made = entry.created_at
        assert ledger.count_reservations(session, account.id, after=made) == 0
        just_before = made - timedelta(microseconds=1)
        assert ledger.count_reservations(session, account.id, after=just_before) == 1


def test_a_lowered_limit_waits_for_enough_entries_to_expire(services: Services) -> None:
    account = create_account(services.url)
    runs = [_submit(services, account, name) for name in ("one", "two")]
    _age(services.url, runs[0], "2 hours")
    _age(services.url, runs[1], "1 hour")
    lowered = build_services(services.url, {"free": QuotaPolicy(1, DAY, 4)})
    try:
        status = lowered.quota.status(account)
    finally:
        lowered.database.dispose()
    ((second_made,),) = run_sql(
        services.url, "select created_at from app.usage_events where run_id = :run", run=runs[1]
    )
    assert status.remaining == 0
    assert status.next_available_at == second_made + DAY  # type: ignore[operator]


def test_a_tier_that_allows_nothing_has_no_return_time(services: Services) -> None:
    account = create_account(services.url, tier="blocked")
    built = build_services(
        services.url,
        {"free": QuotaPolicy(2, DAY, 4), "blocked": QuotaPolicy(0, DAY, 0)},
    )
    try:
        with pytest.raises(QuotaExceededError) as refused:
            _submit(built, account, "one")
    finally:
        built.database.dispose()
    assert refused.value.retry_at is None


def test_an_unknown_tier_gets_the_default_policy(services: Services) -> None:
    account = create_account(services.url, tier="retired-tier")
    assert services.quota.status(account).limit == 2


def test_each_entry_records_the_policy_that_applied(services: Services) -> None:
    account = create_account(services.url)
    _submit(services, account, "one")
    rows = run_sql(services.url, "select tier, limit_applied, window_seconds from app.usage_events")
    assert rows == [("free", 2, 86400)]


def test_a_refund_returns_one_unit_exactly_once(services: Services) -> None:
    account = create_account(services.url)
    run = _submit(services, account, "one")
    _submit(services, account, "two")

    assert services.quota.refund(run, "platform_failure") is RefundOutcome.REFUNDED
    assert services.quota.refund(run, "platform_failure") is RefundOutcome.ALREADY_REFUNDED
    assert services.quota.refund(run, "cancelled_before_parsing") is RefundOutcome.ALREADY_REFUNDED

    assert services.quota.status(account).used == 1
    _submit(services, account, "three")


def test_refunding_an_expired_entry_gives_no_extra_unit(services: Services) -> None:
    account = create_account(services.url)
    old = _submit(services, account, "old")
    _age(services.url, old, "25 hours")
    _submit(services, account, "one")
    _submit(services, account, "two")
    assert services.quota.refund(old, "platform_failure") is RefundOutcome.REFUNDED
    assert services.quota.status(account).remaining == 0


def test_user_caused_refunds_are_capped_and_platform_ones_are_not(services: Services) -> None:
    account = create_account(services.url)
    generous = build_services(services.url, {"free": QuotaPolicy(10, DAY, 2)})
    try:
        runs = [_submit(generous, account, f"repo-{n}") for n in range(4)]
        refund = generous.quota.refund
        assert refund(runs[0], "cancelled_before_parsing") is RefundOutcome.REFUNDED
        assert refund(runs[1], "failed_before_parsing") is RefundOutcome.REFUNDED
        assert refund(runs[2], "cancelled_before_parsing") is RefundOutcome.CAP_REACHED
        assert refund(runs[3], "platform_failure") is RefundOutcome.REFUNDED
        assert generous.quota.status(account).used == 1  # the capped one stays charged
    finally:
        generous.database.dispose()


def test_refunds_are_only_for_known_runs_and_reasons(services: Services) -> None:
    with pytest.raises(ResourceNotFoundError):
        services.quota.refund(uuid4(), "platform_failure")
    with pytest.raises(InvalidRequestError):
        services.quota.refund(uuid4(), "because")


def test_deleting_does_not_give_the_unit_back(services: Services) -> None:
    account = create_account(services.url)
    run = _submit(services, account, "one")
    finish_jobs(services.url, run)
    services.deletion.delete_run(account, run)
    assert services.quota.status(account).used == 1


def test_quota_is_configured_in_one_place(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "CAE_QUOTA_TIERS", '{"free": {"analyses": 5, "window_hours": 12, "user_refunds": 1}}'
    )
    free = Settings(_env_file=None).quota_tiers["free"]
    assert (free.analyses, free.window_hours, free.user_refunds) == (5, 12, 1)


@pytest.mark.parametrize(
    "value",
    [
        '{"pro": {}}',  # the default tier is required
        '{"free": {"analyses": -1}}',
        '{"free": {"window_hours": 0}}',
        '{"free": {"limit": 2}}',  # unknown field: a typo must not silently mean the default
        '{"free": {}, "Not A Name": {}}',
    ],
)
def test_bad_quota_configuration_is_rejected(monkeypatch: pytest.MonkeyPatch, value: str) -> None:
    monkeypatch.setenv("CAE_QUOTA_TIERS", value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)
