"""Submitting, retrying and reading analyses: what is written, what is reused, who may see it."""

from uuid import UUID, uuid4

import pytest

from app.application.accounts import Account
from app.application.analyses import (
    AnalysisService,
    RepositoryRef,
    Revision,
    SubmissionOutcome,
)
from app.application.errors import (
    AccountSuspendedError,
    IdempotencyConflictError,
    InvalidRequestError,
    ResourceNotFoundError,
    RetryNotAllowedError,
)
from conftest import Services, create_account, finish_jobs, run_sql

REPOSITORY = RepositoryRef("Octo", "Widgets")


def _complete(url: str, run_id: UUID) -> None:
    run_sql(
        url,
        "update app.analysis_runs set core_status = 'core_completed', completed_at = now(), "
        "resolved_commit = :commit where id = :run",
        commit="a" * 40,
        run=run_id,
    )
    finish_jobs(url, run_id)


def _fail(services: Services, run_id: UUID, reason: str | None = "platform_failure") -> None:
    run_sql(
        services.url,
        "update app.analysis_runs set core_status = 'core_failed' where id = :run",
        run=run_id,
    )
    finish_jobs(services.url, run_id, "failed")
    if reason is not None:
        services.quota.refund(run_id, reason)


def _used(services: Services, account: Account) -> int:
    return services.quota.status(account).used


def test_a_submission_writes_the_run_its_job_the_dispatch_record_and_the_charge(
    services: Services,
) -> None:
    account = create_account(services.url)
    result = services.analyses.submit(account, REPOSITORY, Revision("branch", "main"))

    assert result.outcome is SubmissionOutcome.CREATED
    rows = run_sql(
        services.url,
        "select s.full_name_key, r.revision_type, r.revision_name, r.core_status, j.state, "
        "j.stage, o.published_at, u.reason "
        "from app.analysis_runs r "
        "join app.repository_sources s on s.id = r.source_id "
        "join app.jobs j on j.run_id = r.id "
        "join app.dispatch_outbox o on o.job_id = j.id "
        "join app.usage_events u on u.id = r.reservation_id and u.run_id = r.id "
        "where r.id = :run",
        run=result.run_id,
    )
    expected = ("octo/widgets", "branch", "main", "pending", "queued", "queued", None)
    assert rows == [(*expected, "new_analysis")]


def test_a_repeated_idempotency_key_returns_the_same_run_without_a_second_charge(
    services: Services,
) -> None:
    account = create_account(services.url)
    first = services.analyses.submit(account, REPOSITORY, idempotency_key="key-00000001")
    second = services.analyses.submit(account, REPOSITORY, idempotency_key="key-00000001")
    assert (second.outcome, second.run_id) == (SubmissionOutcome.REPLAYED, first.run_id)
    assert _used(services, account) == 1


def test_an_idempotency_key_cannot_be_reused_for_something_else(services: Services) -> None:
    account = create_account(services.url)
    services.analyses.submit(account, REPOSITORY, idempotency_key="key-00000001")
    with pytest.raises(IdempotencyConflictError):
        services.analyses.submit(
            account, RepositoryRef("octo", "other"), idempotency_key="key-00000001"
        )


def test_two_accounts_may_use_the_same_key(services: Services) -> None:
    for account in (create_account(services.url), create_account(services.url)):
        result = services.analyses.submit(account, REPOSITORY, idempotency_key="key-00000001")
        assert result.outcome is SubmissionOutcome.CREATED


def test_a_key_stays_spent_after_its_run_is_deleted(services: Services) -> None:
    account = create_account(services.url)
    run = services.analyses.submit(account, REPOSITORY, idempotency_key="key-00000001").run_id
    finish_jobs(services.url, run)
    services.deletion.delete_run(account, run)
    with pytest.raises(ResourceNotFoundError):
        services.analyses.submit(account, REPOSITORY, idempotency_key="key-00000001")
    assert _used(services, account) == 1


def test_an_identical_request_in_progress_is_not_charged_twice(services: Services) -> None:
    account = create_account(services.url)
    first = services.analyses.submit(account, REPOSITORY)
    second = services.analyses.submit(account, RepositoryRef("octo", "widgets"))  # same, any case
    assert (second.outcome, second.run_id) == (SubmissionOutcome.ALREADY_ACTIVE, first.run_id)
    assert _used(services, account) == 1


def test_a_different_revision_is_a_different_request(services: Services) -> None:
    account = create_account(services.url)
    first = services.analyses.submit(account, REPOSITORY)
    second = services.analyses.submit(account, REPOSITORY, Revision("tag", "v1"))
    assert second.outcome is SubmissionOutcome.CREATED
    assert second.run_id != first.run_id
    assert run_sql(services.url, "select count(*) from app.repository_sources") == [(1,)]


def test_a_completed_analysis_is_repeated_only_on_confirmation(services: Services) -> None:
    account = create_account(services.url)
    first = services.analyses.submit(account, REPOSITORY)
    _complete(services.url, first.run_id)

    offered = services.analyses.submit(account, REPOSITORY)
    assert (offered.outcome, offered.run_id) == (
        SubmissionOutcome.ALREADY_COMPLETED,
        first.run_id,
    )
    assert _used(services, account) == 1

    again = services.analyses.submit(account, REPOSITORY, reanalyze=True)
    assert again.outcome is SubmissionOutcome.CREATED
    assert again.run_id != first.run_id  # the earlier result is never overwritten
    assert services.analyses.get_run(account, first.run_id).core_status == "core_completed"
    reasons = run_sql(services.url, "select reason from app.usage_events order by created_at")
    assert reasons == [("new_analysis",), ("reanalysis",)]


def test_a_platform_failure_can_be_retried_as_a_new_linked_run(services: Services) -> None:
    account = create_account(services.url)
    failed = services.analyses.submit(account, REPOSITORY, Revision("branch", "main")).run_id
    _fail(services, failed)

    retry = services.analyses.retry(account, failed)

    assert retry.outcome is SubmissionOutcome.CREATED
    new = services.analyses.get_run(account, retry.run_id)
    assert (new.retry_of_run_id, new.revision_name) == (failed, "main")
    assert services.analyses.get_run(account, failed).core_status == "core_failed"
    assert _used(services, account) == 1


def test_a_second_click_on_retry_does_not_start_a_second_run(services: Services) -> None:
    account = create_account(services.url)
    failed = services.analyses.submit(account, REPOSITORY).run_id
    _fail(services, failed)
    first = services.analyses.retry(account, failed)
    second = services.analyses.retry(account, failed)
    assert (second.outcome, second.run_id) == (SubmissionOutcome.ALREADY_ACTIVE, first.run_id)

    _fail(services, first.run_id)
    with pytest.raises(RetryNotAllowedError):  # retry the newest failure instead
        services.analyses.retry(account, failed)
    assert services.analyses.retry(account, first.run_id).outcome is SubmissionOutcome.CREATED


def test_a_retry_is_recognised_as_the_same_request_after_an_engine_upgrade(
    services: Services,
) -> None:
    account = create_account(services.url)
    failed = services.analyses.submit(account, REPOSITORY).run_id
    _fail(services, failed)
    upgraded = AnalysisService(services.database, services.quota, engine_version="test-2")

    retry = upgraded.retry(account, failed)
    same = upgraded.submit(account, REPOSITORY)

    assert (same.outcome, same.run_id) == (SubmissionOutcome.ALREADY_ACTIVE, retry.run_id)
    assert upgraded.get_run(account, retry.run_id).engine_version == "test-2"
    assert upgraded.get_run(account, failed).engine_version == "test-1"


@pytest.mark.parametrize("reason", [None, "failed_before_parsing"])
def test_other_failures_get_no_retry(services: Services, reason: str | None) -> None:
    account = create_account(services.url)
    failed = services.analyses.submit(account, REPOSITORY).run_id
    _fail(services, failed, reason)
    with pytest.raises(RetryNotAllowedError):
        services.analyses.retry(account, failed)


def test_a_run_that_has_not_failed_cannot_be_retried(services: Services) -> None:
    account = create_account(services.url)
    run = services.analyses.submit(account, REPOSITORY).run_id
    _complete(services.url, run)
    with pytest.raises(RetryNotAllowedError):
        services.analyses.retry(account, run)


def test_nobody_else_can_see_retry_or_delete_a_run(services: Services) -> None:
    owner, other = create_account(services.url), create_account(services.url)
    run = services.analyses.submit(owner, REPOSITORY).run_id
    source = services.analyses.get_run(owner, run).source_id
    _fail(services, run)

    assert services.analyses.list_runs(other) == []
    for attempt in (
        lambda: services.analyses.get_run(other, run),
        lambda: services.analyses.get_run(other, uuid4()),  # missing looks the same
        lambda: services.analyses.retry(other, run),
        lambda: services.deletion.delete_run(other, run),
        lambda: services.deletion.delete_source(other, source),
    ):
        with pytest.raises(ResourceNotFoundError):
            attempt()
    assert [r.id for r in services.analyses.list_runs(owner)] == [run]


def test_the_same_repository_is_private_to_each_account(services: Services) -> None:
    first, second = create_account(services.url), create_account(services.url)
    a = services.analyses.submit(first, REPOSITORY).run_id
    b = services.analyses.submit(second, REPOSITORY).run_id
    assert (
        services.analyses.get_run(first, a).source_id
        != services.analyses.get_run(second, b).source_id
    )


def test_an_account_suspended_after_signing_in_cannot_start_work(services: Services) -> None:
    account = create_account(services.url)
    run_sql(services.url, "update app.users set status = 'suspended' where id = :id", id=account.id)
    with pytest.raises(AccountSuspendedError):
        services.analyses.submit(account, REPOSITORY)
    assert run_sql(services.url, "select count(*) from app.repository_sources") == [(0,)]


@pytest.mark.parametrize(
    ("owner", "name"),
    [("", "a"), ("a", ""), ("a/b", "c"), ("a", ".."), ("a b", "c"), ("a", "c?x"), ("a" * 40, "c")],
)
def test_impossible_repository_names_are_rejected(owner: str, name: str) -> None:
    with pytest.raises(InvalidRequestError):
        RepositoryRef(owner, name)


@pytest.mark.parametrize(
    ("kind", "name"),
    [
        ("default_branch", "main"),
        ("branch", None),
        ("branch", "--upload-pack=x"),  # would be read as a git option
        ("branch", "two words"),
        ("branch", "new\nline"),
        ("commit", "HEAD"),
        ("commit", "abc"),
        ("head", "main"),
    ],
)
def test_impossible_revisions_are_rejected(kind: str, name: str | None) -> None:
    with pytest.raises(InvalidRequestError):
        Revision(kind, name)


def test_a_malformed_idempotency_key_is_rejected(services: Services) -> None:
    account = create_account(services.url)
    with pytest.raises(InvalidRequestError):
        services.analyses.submit(account, REPOSITORY, idempotency_key="short")
