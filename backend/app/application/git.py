"""What acquisition needs from git and the filesystem. ``app.integrations`` implements it."""

from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol
from uuid import UUID

from app.analysis.inventory import TreeEntry

Checkpoint = Callable[[], None]  # raises to stop the work (cancel, shutdown, lost lease)

NOT_ACCESSIBLE = "not_accessible"
REVISION_NOT_FOUND = "revision_not_found"
NETWORK = "network"
TOO_LARGE = "too_large"
TOO_MANY_ENTRIES = "too_many_entries"
TIMEOUT = "timeout"
NOT_INSTALLED = "not_installed"
FAILED = "failed"


class GitError(Exception):
    """Carries a kind only: git's messages can name paths and addresses."""

    def __init__(self, kind: str) -> None:
        super().__init__(kind)
        self.kind = kind


@dataclass(frozen=True)
class FetchResult:
    history_commits: int
    history_truncated: bool
    bytes_on_disk: int


class Git(Protocol):
    def remote_url(self, owner: str, name: str) -> str: ...

    def resolve(
        self,
        url: str,
        revision_type: str,
        revision_name: str | None,
        *,
        token: str | None,
        checkpoint: Checkpoint,
    ) -> str:
        """The commit hash a branch, tag, default branch or commit names right now."""
        ...

    def fetch(
        self,
        url: str,
        commit: str,
        directory: Path,
        *,
        depth: int,
        token: str | None,
        checkpoint: Checkpoint,
        max_bytes: int,
    ) -> FetchResult:
        """A bare copy of ``commit`` and up to ``depth`` of its history. Nothing is checked out."""
        ...

    def tree(
        self, directory: Path, commit: str, *, max_entries: int, checkpoint: Checkpoint
    ) -> Sequence[TreeEntry]: ...

    def heads(
        self, directory: Path, object_ids: Sequence[str], *, limit: int, checkpoint: Checkpoint
    ) -> Iterator[tuple[str, bytes]]:
        """The first ``limit`` bytes of each object, one at a time."""
        ...


class Workspaces(Protocol):
    def create(self, run_id: UUID) -> Path:
        """An empty private directory for the run, replacing anything left from before."""
        ...

    def remove(self, run_id: UUID) -> None: ...
