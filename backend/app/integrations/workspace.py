"""A run's temporary directory: creating it, and removing it on every path (Doc 03 s8, ADR-0006).

One directory per run id under the workspace root. Removal is deliberately paranoid: the target
must be directly inside the root, must be a real directory and not a link, and is never followed
through links. ``sweep`` removes directories a killed process left behind.
"""

import logging
import os
import shutil
import stat
import time
from collections.abc import Callable
from pathlib import Path
from uuid import UUID

logger = logging.getLogger(__name__)

_REMOVAL_ATTEMPTS = 5


def _make_writable(function: Callable[[str], object], path: str, _error: BaseException) -> None:
    """git writes its object files read-only, which Windows refuses to delete as they are."""
    os.chmod(path, stat.S_IRWXU)
    function(path)


def remove_tree(target: Path) -> None:
    """``rmtree`` that copes with read-only files and a just-killed process still letting go."""
    for attempt in range(1, _REMOVAL_ATTEMPTS + 1):
        try:
            shutil.rmtree(target, onexc=_make_writable)
            return
        except FileNotFoundError:
            return
        except OSError:
            if attempt == _REMOVAL_ATTEMPTS:
                raise
            time.sleep(0.2 * attempt)


class WorkspaceCleaner:
    def __init__(self, root: Path) -> None:
        self._root = root

    def create(self, run_id: UUID) -> Path:
        """An empty directory for the run, readable by this user only."""
        self.remove(run_id)  # whatever an earlier attempt left
        self._root.mkdir(mode=0o700, parents=True, exist_ok=True)
        target = self._root.resolve() / str(run_id)
        target.mkdir(mode=0o700)
        return target

    def remove(self, namespace_id: UUID) -> None:
        if not self._root.is_dir():
            return  # nothing was ever created here
        root = self._root.resolve()
        target = root / str(namespace_id)
        if target.is_symlink():
            # Remove the link itself, never what it points to.
            target.unlink()
            return
        if not target.exists():
            return
        if target.resolve().parent != root or not target.is_dir():
            raise ValueError("refusing to remove a path outside the workspace root")
        remove_tree(target)
        logger.info("removed workspace", extra={"run_id": str(namespace_id)})

    def sweep(self, *, older_than_seconds: float) -> int:
        """Remove run directories nobody has touched for longer than any job may run."""
        if not self._root.is_dir():
            return 0
        oldest_allowed = time.time() - older_than_seconds
        removed = 0
        for entry in self._root.iterdir():
            try:
                run_id = UUID(entry.name)
            except ValueError:
                continue  # not ours: never touched
            try:
                if entry.lstat().st_mtime < oldest_allowed:
                    self.remove(run_id)
                    removed += 1
            except (OSError, ValueError):
                logger.warning("could not sweep a workspace", extra={"run_id": entry.name})
        return removed
