"""The git runner against real local repositories: resolution, bounds and what git is told."""

import shutil
from pathlib import Path

import pytest

from app.application.git import GitError
from app.config.process_env import inherited_process_environment
from app.integrations.git_client import GitClient
from git_fixtures import FILES, Fixture, build_repository

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")


def _nothing() -> None:
    return None


@pytest.fixture
def repo(tmp_path: Path) -> Fixture:
    return build_repository(tmp_path / "remotes")


def _client(repo: Fixture) -> GitClient:
    return GitClient(
        environment=inherited_process_environment(), base_url=repo.base_url, protocols=("file",)
    )


def test_revisions_resolve_to_commits(repo: Fixture) -> None:
    git = _client(repo)
    url = git.remote_url("octo", "demo")

    def resolve(kind: str, name: str | None) -> str:
        return git.resolve(url, kind, name, token=None, checkpoint=_nothing)

    assert resolve("default_branch", None) == repo.head
    assert resolve("branch", "feature/x") == repo.feature
    assert resolve("tag", "v1") == repo.tagged  # the commit, not the tag object
    for name in ("x", "nope"):  # "x" must not match the suffix of "feature/x"
        with pytest.raises(GitError) as failure:
            resolve("branch", name)
        assert failure.value.kind == "revision_not_found"


def test_a_bare_copy_lists_the_tree_without_checking_anything_out(
    repo: Fixture, tmp_path: Path
) -> None:
    git = _client(repo)
    work = tmp_path / "work"
    work.mkdir()

    fetched = git.fetch(
        git.remote_url("octo", "demo"), repo.head, work,
        depth=2, token=None, checkpoint=_nothing, max_bytes=10_000_000,
    )  # fmt: skip
    entries = git.tree(work, repo.head, max_entries=100, checkpoint=_nothing)
    by_path = {entry.path.decode(): entry for entry in entries}

    assert (fetched.history_commits, fetched.history_truncated) == (2, True)
    assert set(FILES) <= set(by_path)
    assert by_path["link.py"].mode == "120000"
    assert by_path["libs/sub"].type == "commit"
    assert [path.name for path in work.iterdir()] == ["repo.git"]
    readme = by_path["README.md"].object_id
    assert list(git.heads(work, [readme], limit=3, checkpoint=_nothing)) == [(readme, b"# d")]
    with pytest.raises(GitError, match="too_many_entries"):
        git.tree(work, repo.head, max_entries=3, checkpoint=_nothing)


@pytest.mark.parametrize(
    ("name", "commit", "max_bytes", "kind"),
    [
        ("ghost", "head", 10_000_000, "not_accessible"),
        ("demo", "2" * 40, 10_000_000, "revision_not_found"),
        ("demo", "head", 100, "too_large"),
    ],
)
def test_fetch_failures_are_classified(
    repo: Fixture, tmp_path: Path, name: str, commit: str, max_bytes: int, kind: str
) -> None:
    git = _client(repo)
    with pytest.raises(GitError) as failure:
        git.fetch(
            git.remote_url("octo", name), repo.head if commit == "head" else commit, tmp_path,
            depth=1, token=None, checkpoint=_nothing, max_bytes=max_bytes,
        )  # fmt: skip
    assert failure.value.kind == kind


def test_a_checkpoint_that_raises_stops_git(repo: Fixture, tmp_path: Path) -> None:
    class Stop(Exception):
        pass

    def stop() -> None:
        raise Stop

    git = _client(repo)
    # A command that outlives one poll, so the checkpoint is reached.
    git._executable, git._config = "sleep", lambda: []  # type: ignore[method-assign]
    if shutil.which("sleep") is None:
        pytest.skip("no sleep command")
    with pytest.raises(Stop):
        git._run(["30"], home=tmp_path, checkpoint=stop)


def test_the_default_client_allows_https_only_and_never_puts_a_token_in_an_argument(
    tmp_path: Path,
) -> None:
    git = GitClient(environment={})
    arguments = " ".join(git._config())
    env = git._env(tmp_path, "s3cret-token")

    assert "protocol.allow=never" in arguments
    assert "protocol.https.allow=always" in arguments
    assert "protocol.file" not in arguments
    assert "http.followRedirects=false" in arguments
    assert git.remote_url("o", "n") == "https://github.com/o/n.git"
    assert "s3cret-token" not in arguments
    assert env["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraheader"
    assert "s3cret-token" not in env["GIT_CONFIG_VALUE_0"]  # base64 inside the header
    assert env["GIT_TERMINAL_PROMPT"] == "0"
