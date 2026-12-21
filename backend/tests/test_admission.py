"""Limits on how much work is taken on: request rate, active runs per account, and the backlog."""

import threading

import pytest

from app.application.admission import (
    Admission,
    AdmissionPolicy,
    RateDecision,
    RateLimiterUnavailableError,
)
from app.application.analyses import AnalysisService, RepositoryRef, SubmissionOutcome
from app.application.errors import (
    BacklogFullError,
    RateLimitedError,
    StoreUnavailableError,
    TooManyActiveRunsError,
)
from conftest import Services, create_account, finish_jobs, run_sql

POLICY = AdmissionPolicy(max_active_runs_per_user=1, max_backlog=3, submit_rate_limit=2)


class _Limiter:
    def __init__(self, decision: RateDecision | None = None, *, down: bool = False) -> None:
        self.decision = decision or RateDecision(True, 0)
        self.down = down
        self.keys: list[str] = []

    def hit(self, key: str, *, limit: int, window_seconds: int) -> RateDecision:
        self.keys.append(key)
        if self.down:
            raise RateLimiterUnavailableError
        return self.decision


def _service(
    services: Services, policy: AdmissionPolicy = POLICY, limiter: _Limiter | None = None
) -> AnalysisService:
    return AnalysisService(
        services.database,
        services.quota,
        engine_version="test-1",
        admission=Admission(policy, limiter),
    )


def _run_count(url: str) -> int:
    ((count,),) = run_sql(url, "select count(*) from app.analysis_runs")
    return int(str(count))


def test_a_request_over_the_rate_limit_is_refused_before_anything_is_recorded(
    services: Services,
) -> None:
    account = create_account(services.url)
    limiter = _Limiter(RateDecision(False, 42))

    with pytest.raises(RateLimitedError) as refused:
        _service(services, limiter=limiter).submit(account, RepositoryRef("octo", "one"))

    assert refused.value.retry_after == 42
    assert limiter.keys == [f"submit:{account.id}"]  # counted per account
    assert _run_count(services.url) == 0


def test_when_the_limiters_store_is_down_submission_is_refused_not_unlimited(
    services: Services,
) -> None:
    account = create_account(services.url)

    with pytest.raises(StoreUnavailableError):
        _service(services, limiter=_Limiter(down=True)).submit(account, RepositoryRef("o", "r"))

    assert _run_count(services.url) == 0


def test_without_a_limiter_the_other_limits_still_apply(services: Services) -> None:
    account = create_account(services.url)
    service = _service(services, limiter=None)

    assert (
        service.submit(account, RepositoryRef("octo", "one")).outcome is SubmissionOutcome.CREATED
    )
    with pytest.raises(TooManyActiveRunsError):
        service.submit(account, RepositoryRef("octo", "two"))


def test_an_account_may_start_another_once_its_job_has_ended(services: Services) -> None:
    account = create_account(services.url)
    service = _service(services)
    first = service.submit(account, RepositoryRef("octo", "one"))
    finish_jobs(services.url, first.run_id)

    second = service.submit(account, RepositoryRef("octo", "two"))

    assert second.outcome is SubmissionOutcome.CREATED


def test_a_refusal_for_too_many_active_runs_costs_no_quota(services: Services) -> None:
    account = create_account(services.url)
    service = _service(services)
    service.submit(account, RepositoryRef("octo", "one"))
    used = services.quota.status(account).used

    with pytest.raises(TooManyActiveRunsError):
        service.submit(account, RepositoryRef("octo", "two"))

    assert services.quota.status(account).used == used


def test_the_platform_stops_taking_work_when_the_backlog_is_full(services: Services) -> None:
    service = _service(services, AdmissionPolicy(1, 2, 100))
    for name in ("a", "b"):
        service.submit(create_account(services.url), RepositoryRef("octo", name))

    with pytest.raises(BacklogFullError):
        service.submit(create_account(services.url), RepositoryRef("octo", "c"))


def test_simultaneous_submissions_by_one_account_start_only_as_many_as_allowed(
    services: Services,
) -> None:
    account = create_account(services.url)
    service = _service(services)
    results: list[object] = []
    barrier = threading.Barrier(5)

    def submit(name: str) -> None:
        barrier.wait()
        try:
            results.append(service.submit(account, RepositoryRef("octo", name)).outcome)
        except TooManyActiveRunsError as refused:
            results.append(refused)

    threads = [threading.Thread(target=submit, args=(f"repo{n}",)) for n in range(5)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    created = [r for r in results if r is SubmissionOutcome.CREATED]
    refused_count = [r for r in results if isinstance(r, TooManyActiveRunsError)]
    assert len(created) == 1 and len(refused_count) == 4
    assert _run_count(services.url) == 1
