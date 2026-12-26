"""KI-36: on Windows an idle worker must look up from Redis often enough to notice Ctrl+C."""

from typing import Any

import pytest
from rq.worker import SimpleWorker

from app.workers.__main__ import _graceful, idle_wait_seconds


@pytest.mark.parametrize(
    ("configured", "platform", "expected"),
    [(None, "win32", 5), (None, "linux", None), (None, "darwin", None), (30, "win32", 30)],
)
def test_the_idle_wait_is_short_only_on_windows(
    configured: int | None, platform: str, expected: int | None
) -> None:
    assert idle_wait_seconds(configured, platform) == expected


def test_the_wait_is_applied_to_the_queue_read_and_otherwise_left_alone() -> None:
    runtime: Any = None

    short = _graceful(SimpleWorker, runtime, 5)
    default = _graceful(SimpleWorker, runtime, None)

    assert short.dequeue_timeout.__get__(object()) == 5
    assert default.dequeue_timeout is SimpleWorker.dequeue_timeout
