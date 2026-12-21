"""Removing a run's temporary checkout (Doc 03 s8, ADR-0006).

The workspace root is where acquisition (Phase 6) puts each run's files, one directory per run id.
Removal is deliberately paranoid: the target must be directly inside the root, must be a real
directory and not a link, and is never followed through links.
"""

import logging
import shutil
from pathlib import Path
from uuid import UUID

logger = logging.getLogger(__name__)


class WorkspaceCleaner:
    def __init__(self, root: Path) -> None:
        self._root = root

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
        shutil.rmtree(target)
        logger.info("removed workspace", extra={"run_id": str(namespace_id)})
