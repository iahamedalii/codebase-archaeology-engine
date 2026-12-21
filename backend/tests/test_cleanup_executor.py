"""Carrying out recorded deletions: each store on its own, retried, and never claimed falsely."""

from pathlib import Path
from uuid import UUID, uuid4

import pytest

from app.application.cleanup_executor import POSTGRES, CleanupExecutor
from app.integrations.workspace import WorkspaceCleaner
from conftest import Services, create_account, finish_jobs, queue_job, run_sql


class _Cleaner:
    def __init__(self, *, fails: bool = False) -> None:
        self.fails = fails
        self.removed: list[UUID] = []

    def remove(self, namespace_id: UUID) -> None:
        if self.fails:
            raise RuntimeError("store is down")
        self.removed.append(namespace_id)


def _deleted_run(services: Services) -> tuple[UUID, UUID]:
    account = create_account(services.url)
    job_id, run_id = queue_job(services, account)
    finish_jobs(services.url, run_id)
    services.deletion.delete_run(account, run_id)
    return job_id, run_id


def _steps(url: str) -> dict[str, str]:
    return {
        str(store): str(status)
        for store, status in run_sql(url, "select store, status from app.cleanup_steps")
    }


def _run_count(url: str, run_id: UUID) -> int:
    ((count,),) = run_sql(url, "select count(*) from app.analysis_runs where id = :r", r=run_id)
    return int(str(count))


def test_a_deleted_run_is_removed_from_postgres_and_each_handled_store(
    services: Services,
) -> None:
    _, run_id = _deleted_run(services)
    redis, workspace = _Cleaner(), _Cleaner()
    executor = CleanupExecutor(services.database, {"redis": redis, "workspace": workspace})

    finished = executor.run_due()

    assert finished == 3  # postgres, redis and workspace
    assert _run_count(services.url, run_id) == 0
    assert redis.removed == [run_id] and workspace.removed == [run_id]
    steps = _steps(services.url)
    assert steps[POSTGRES] == "done" and steps["redis"] == "done" and steps["workspace"] == "done"


def test_a_store_nobody_can_clean_yet_is_left_pending_and_the_deletion_is_not_complete(
    services: Services,
) -> None:
    _deleted_run(services)
    executor = CleanupExecutor(services.database, {"redis": _Cleaner(), "workspace": _Cleaner()})

    executor.run_due()

    assert _steps(services.url)["neo4j"] == "pending"  # nothing here may say it is done
    ((incomplete,),) = run_sql(
        services.url, "select count(*) from app.cleanup_intents where completed_at is null"
    )
    assert incomplete == 1


def test_all_steps_done_completes_the_intent(services: Services) -> None:
    _deleted_run(services)
    run_sql(
        services.url,
        "update app.cleanup_steps set status = 'done', completed_at = now() where store = 'neo4j'",
    )
    executor = CleanupExecutor(services.database, {"redis": _Cleaner(), "workspace": _Cleaner()})

    executor.run_due()

    ((open_intents,),) = run_sql(
        services.url, "select count(*) from app.cleanup_intents where completed_at is null"
    )
    assert open_intents == 0


def test_a_failing_store_is_retried_later_and_does_not_block_the_others(
    services: Services,
) -> None:
    _, run_id = _deleted_run(services)
    executor = CleanupExecutor(
        services.database, {"redis": _Cleaner(fails=True), "workspace": _Cleaner()}
    )

    assert executor.run_due() == 2  # postgres and workspace finished; redis did not

    assert _run_count(services.url, run_id) == 0
    ((attempts, code, waiting),) = run_sql(
        services.url,
        "select attempts, last_error_code, next_attempt_at > now() from app.cleanup_steps "
        "where store = 'redis'",
    )
    assert (attempts, code, waiting) == (1, "CLEANUP_FAILED", True)
    assert executor.run_due() == 0  # backing off


def test_a_step_that_keeps_failing_stops_being_retried(services: Services) -> None:
    _deleted_run(services)
    executor = CleanupExecutor(
        services.database, {"redis": _Cleaner(fails=True), "workspace": _Cleaner()}
    )
    run_sql(services.url, "update app.cleanup_steps set attempts = 9 where store = 'redis'")

    executor.run_due()

    assert _steps(services.url)["redis"] == "failed"  # left for a person to look at


def test_a_run_that_is_not_hidden_is_never_deleted(services: Services) -> None:
    account = create_account(services.url)
    _, run_id = queue_job(services, account)
    finish_jobs(services.url, run_id)
    services.deletion.delete_run(account, run_id)
    run_sql(services.url, "update app.analysis_runs set deleted_at = null where id = :r", r=run_id)

    CleanupExecutor(services.database, {}).run_due()

    assert _run_count(services.url, run_id) == 1  # the row says it is live: it stays


def test_a_run_with_an_active_job_is_never_deleted(services: Services) -> None:
    account = create_account(services.url)
    _, run_id = queue_job(services, account)
    finish_jobs(services.url, run_id)
    services.deletion.delete_run(account, run_id)
    run_sql(
        services.url,
        "update app.jobs set state = 'running', finished_at = null where run_id = :r",
        r=run_id,
    )

    CleanupExecutor(services.database, {}).run_due()

    assert _run_count(services.url, run_id) == 1


def test_deleting_a_source_removes_it_and_its_runs(services: Services) -> None:
    account = create_account(services.url)
    _, run_id = queue_job(services, account)
    finish_jobs(services.url, run_id)
    source_id = services.analyses.get_run(account, run_id).source_id
    services.deletion.delete_source(account, source_id)

    CleanupExecutor(services.database, {"redis": _Cleaner(), "workspace": _Cleaner()}).run_due()

    assert _run_count(services.url, run_id) == 0
    ((sources,),) = run_sql(
        services.url, "select count(*) from app.repository_sources where id = :s", s=source_id
    )
    assert sources == 0


# --- the workspace cleaner -----------------------------------------------------------------------


def test_the_workspace_cleaner_removes_only_the_runs_directory(tmp_path: Path) -> None:
    run_id = uuid4()
    mine, theirs = tmp_path / str(run_id), tmp_path / str(uuid4())
    for directory in (mine, theirs):
        (directory / "src").mkdir(parents=True)
        (directory / "src" / "a.py").write_text("x")

    WorkspaceCleaner(tmp_path).remove(run_id)

    assert not mine.exists() and theirs.exists()


def test_the_workspace_cleaner_treats_a_missing_root_or_directory_as_done(
    tmp_path: Path,
) -> None:
    WorkspaceCleaner(tmp_path / "nowhere").remove(uuid4())
    WorkspaceCleaner(tmp_path).remove(uuid4())


def test_the_workspace_cleaner_never_follows_a_link_out_of_the_root(tmp_path: Path) -> None:
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "keep.txt").write_text("precious")
    root = tmp_path / "root"
    root.mkdir()
    run_id = uuid4()
    try:
        (root / str(run_id)).symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("this system does not allow creating symbolic links")

    WorkspaceCleaner(root).remove(run_id)

    assert (outside / "keep.txt").read_text() == "precious"  # the target was not touched
    assert not (root / str(run_id)).exists()  # the link itself is gone
