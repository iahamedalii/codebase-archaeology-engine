"""The acquisition job end to end: real git, real database, the real job runner."""

import os
import random
import shutil
import uuid
from datetime import timedelta
from pathlib import Path
from typing import Any
from uuid import UUID

import pytest

from app.application.acquisition import AcquisitionHandler, AcquisitionLimits
from app.application.admission import Admission, AdmissionPolicy
from app.application.analyses import AnalysisService, RepositoryRef, Revision, RunSummary
from app.application.connections import ConnectionService
from app.application.errors import RepositoryCooldownError
from app.application.job_lifecycle import JobLifecycle
from app.application.job_runner import HandlerRegistry, JobRunner
from app.application.jobs import JobService
from app.composition import build_engine
from app.config import Settings
from app.config.process_env import inherited_process_environment
from app.integrations.git_client import GitClient
from app.integrations.workspace import WorkspaceCleaner
from conftest import Services, create_account, job_policy, run_sql
from git_fixtures import FILES, MAX_TEST_FILE_BYTES, Fixture, build_repository

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


@pytest.fixture
def repo(tmp_path: Path) -> Fixture:
    return build_repository(tmp_path / "remotes")


def _handler(
    services: Services, repo: Fixture, workspaces: Path, *, max_files: int = 1_000
) -> AcquisitionHandler:
    return AcquisitionHandler(
        services.database,
        GitClient(
            environment=inherited_process_environment(),
            base_url=repo.base_url,
            protocols=("file",),
        ),
        WorkspaceCleaner(workspaces),
        ConnectionService(services.database, None, max_repository_bytes=10_000_000),
        AcquisitionLimits(10_000_000, 10_000_000, max_files, MAX_TEST_FILE_BYTES, 100),
        build_engine(Settings(_env_file=None, env="test")),
    )


def _run(services: Services, handler: AcquisitionHandler, job_id: UUID) -> None:
    lifecycle = JobLifecycle(services.database, services.quota, job_policy(), rng=random.Random(1))  # noqa: S311
    JobRunner(lifecycle, HandlerRegistry({"analysis": handler}), job_policy(), worker_id="w1").run(
        job_id
    )


def _acquire(
    services: Services, repo: Fixture, workspaces: Path, revision: Revision | None = None,
    *, name: str = "demo", max_files: int = 1_000,
) -> tuple[Any, RunSummary, str | None]:  # fmt: skip
    """Submit, run and read back: (account, run, failure code)."""
    account = create_account(services.url)
    submission = services.analyses.submit(account, RepositoryRef("octo", name), revision)
    assert submission.job_id is not None
    _run(services, _handler(services, repo, workspaces, max_files=max_files), submission.job_id)
    status = JobService(services.database).get_status(account, submission.job_id)
    failure = None if status.failure is None else status.failure.code
    return account, services.analyses.get_run(account, submission.run_id), failure


def test_a_run_stores_the_inventory_and_removes_the_copy(
    services: Services, repo: Fixture, tmp_path: Path
) -> None:
    workspaces = tmp_path / "ws"

    account, run, failure = _acquire(services, repo, workspaces)

    assert failure is None
    assert (run.core_status, run.resolved_commit, run.repository) == (
        "core_completed", repo.head, "octo/demo",
    )  # fmt: skip
    page = services.analyses.list_files(account, run.id, limit=200)
    reasons = {item.path: item.exclusion_reason for item in page.items}
    assert {path: reasons[path] for path in FILES} == {p: why for p, (_, why) in FILES.items()}
    assert reasons["link.py"] == "symlink"
    assert reasons["libs/sub"] == "submodule"
    assert run.coverage is not None
    assert run.coverage["submodules"] == 1
    assert run.coverage["lfs_pointers"] == 1
    assert list(workspaces.iterdir()) == []
    first = services.analyses.list_files(account, run.id, limit=3, excluded=True)
    rest = services.analyses.list_files(account, run.id, after=first.next_after, excluded=True)
    assert len(first.items) == 3
    assert not {item.path for item in first.items} & {item.path for item in rest.items}


@pytest.mark.parametrize(
    ("name", "revision", "max_files", "code"),
    [
        ("ghost", None, 1_000, "REPOSITORY_NOT_ACCESSIBLE"),
        ("demo", Revision("branch", "nope"), 1_000, "REVISION_NOT_FOUND"),
        ("demo", None, 3, "TOO_MANY_FILES"),
    ],
)
def test_a_failure_is_explained_refunded_and_leaves_nothing_behind(
    services: Services, repo: Fixture, tmp_path: Path,
    name: str, revision: Revision | None, max_files: int, code: str,
) -> None:  # fmt: skip
    workspaces = tmp_path / "ws"

    _, run, failure = _acquire(services, repo, workspaces, revision, name=name, max_files=max_files)

    assert (run.core_status, failure) == ("core_failed", code)
    assert run_sql(services.url, "select count(*) from app.usage_events where kind = 'refund'") == [
        (1,)
    ]
    assert run_sql(services.url, "select count(*) from app.analysis_files") == [(0,)]
    assert not workspaces.exists() or list(workspaces.iterdir()) == []


def test_a_repository_that_keeps_failing_is_refused_for_a_while(
    services: Services, repo: Fixture, tmp_path: Path
) -> None:
    analyses = AnalysisService(
        services.database,
        services.quota,
        engine_version="test-1",
        admission=Admission(
            AdmissionPolicy(1, 100, 100, failure_limit=2, failure_window=timedelta(hours=1)), None
        ),
    )
    account = create_account(services.url)
    for _ in range(2):
        submission = analyses.submit(account, RepositoryRef("octo", "ghost"), reanalyze=True)
        assert submission.job_id is not None
        _run(services, _handler(services, repo, tmp_path / "ws"), submission.job_id)

    with pytest.raises(RepositoryCooldownError) as refused:
        analyses.submit(account, RepositoryRef("Octo", "Ghost"), reanalyze=True)

    assert 0 < refused.value.retry_after <= 3_600
    assert analyses.submit(account, RepositoryRef("octo", "demo")).job_id is not None


def test_the_sweeper_removes_old_run_directories_and_nothing_else(tmp_path: Path) -> None:
    root = tmp_path / "ws"
    stale, fresh = root / str(uuid.uuid4()), root / str(uuid.uuid4())
    other = root / "not-a-run"
    for directory in (stale, fresh, other):
        directory.mkdir(parents=True)
    locked = stale / "object"
    locked.write_text("x")
    locked.chmod(0o400)  # as git writes its objects
    for directory in (stale, other):
        os.utime(directory, (1, 1))

    assert WorkspaceCleaner(root).sweep(older_than_seconds=60) == 1
    assert sorted(path.name for path in root.iterdir()) == sorted([fresh.name, other.name])
