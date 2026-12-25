"""Runs the parser in a child process and speaks to it (ADR-0018).

Tree-sitter is native code and cannot report running out of memory: it ends the process. So it is
never loaded into the worker. A child that dies or overruns costs one file, and the next file gets
a new child. Memory is not returned between files, so a child that dies after earlier work is given
the same file once more while fresh: a file fails only for what it needs itself. The child gets
only the environment it needs to start, so it holds no credential.
"""

import contextlib
import json
import logging
import queue
import subprocess
import sys
import threading
import time
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import IO, Any

from app.analysis import ir
from app.application.parsing import ParserFailureError, ParserUnavailableError

logger = logging.getLogger(__name__)

_CHILD = Path(__file__).with_name("parser_child.py")
_APP_ROOT = Path(__file__).resolve().parents[2]
_STARTUP_SECONDS = 60.0
_POLL_SECONDS = 0.2


def _read_lines(stream: IO[bytes], lines: "queue.Queue[bytes]") -> None:
    # A thread, because Windows cannot wait on a pipe with a timeout. b"" marks the end.
    with contextlib.suppress(OSError, ValueError):
        for line in iter(stream.readline, b""):
            lines.put(line)
    lines.put(b"")
    stream.close()  # by the thread that reads it, so it is never closed under a read


class ParserProcess:
    def __init__(
        self,
        *,
        memory_mb: int,
        timeout_seconds: float,
        environment: Mapping[str, str],
    ) -> None:
        self._memory_mb = memory_mb
        self._timeout = timeout_seconds
        self._environment = dict(environment)
        self._process: subprocess.Popen[bytes] | None = None
        self._lines: queue.Queue[bytes] = queue.Queue()
        self._limited = False
        self._served = 0  # files the current child has answered
        self._reader: threading.Thread | None = None

    def __enter__(self) -> "ParserProcess":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()

    @property
    def memory_limited(self) -> bool:
        return self._limited

    def parse(self, grammar: str, source: bytes, checkpoint: Callable[[], None]) -> ir.ParsedFile:
        used = self._process is not None and self._served > 0
        try:
            return self._parse(grammar, source, checkpoint)
        except ParserFailureError as failure:
            if failure.note != ir.NOTE_RESOURCE_LIMIT or not used:
                raise
        return self._parse(grammar, source, checkpoint)  # the failed child is gone: a new one

    def _parse(self, grammar: str, source: bytes, checkpoint: Callable[[], None]) -> ir.ParsedFile:
        process = self._process or self._start(checkpoint)
        if process.stdin is None:  # not reachable: stdin is a pipe
            raise ParserUnavailableError("the parser process has no input")
        header = json.dumps({"language": grammar, "size": len(source)}).encode("ascii")
        try:
            process.stdin.write(header + b"\n" + source)
            process.stdin.flush()
        except OSError as error:
            self.close()
            raise ParserFailureError(ir.NOTE_RESOURCE_LIMIT) from error
        answer = self._answer(self._timeout, checkpoint)
        if answer is None:
            self.close()
            raise ParserFailureError(ir.NOTE_TIMEOUT)
        if not answer:
            self.close()
            raise ParserFailureError(ir.NOTE_RESOURCE_LIMIT)
        try:
            message = json.loads(answer)
            self._served += 1
            if "error" in message:
                raise ParserFailureError(ir.NOTE_EXTRACTOR)
            return ir.from_wire(message["result"])
        except (ValueError, KeyError, TypeError) as error:
            self.close()
            raise ParserFailureError(ir.NOTE_EXTRACTOR) from error

    def close(self) -> None:
        process, self._process = self._process, None
        if process is None:
            return
        with contextlib.suppress(OSError):
            if process.stdin is not None:
                process.stdin.close()  # an idle child leaves when its input ends
        try:
            process.wait(timeout=1)
        except subprocess.TimeoutExpired:
            process.kill()
            with contextlib.suppress(subprocess.TimeoutExpired):
                process.wait(timeout=10)
        if self._reader is not None:
            self._reader.join(timeout=5)
            self._reader = None

    def _start(self, checkpoint: Callable[[], None]) -> "subprocess.Popen[bytes]":
        isolation: dict[str, Any] = {}
        if sys.platform == "win32":  # a Ctrl+C at the console is the worker's to handle
            isolation["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
        else:
            isolation["start_new_session"] = True
        command = [sys.executable, "-I", "-B", str(_CHILD), str(_APP_ROOT), str(self._memory_mb)]
        try:
            process = subprocess.Popen(  # noqa: S603 - our own script, no repository input
                command,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,  # never let parser output reach the logs
                env=self._environment,
                **isolation,
            )
        except OSError as error:
            raise ParserUnavailableError("the parser process did not start") from error
        if process.stdout is None:  # not reachable: stdout is a pipe
            raise ParserUnavailableError("the parser process has no output")
        self._process = process
        self._served = 0
        self._lines = queue.Queue()
        self._reader = threading.Thread(
            target=_read_lines, args=(process.stdout, self._lines), daemon=True
        )
        self._reader.start()
        ready = self._answer(_STARTUP_SECONDS, checkpoint)
        try:
            message = json.loads(ready or b"")
            self._limited = bool(message["memory_limited"])
        except (ValueError, KeyError, TypeError) as error:
            self.close()
            raise ParserUnavailableError("the parser process did not become ready") from error
        if not self._limited:
            logger.warning("the parser runs without an enforced memory limit on this system")
        return process

    def _answer(self, seconds: float, checkpoint: Callable[[], None]) -> bytes | None:
        """The next line, ``b""`` if the child ended, ``None`` if it took too long."""
        deadline = time.monotonic() + seconds
        while True:
            try:
                checkpoint()  # before waiting, so a quick file cannot slip past a cancel
            except BaseException:
                self.close()  # cancelled or stopping: the child's work is no longer wanted
                raise
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return None
            with contextlib.suppress(queue.Empty):
                return self._lines.get(timeout=min(_POLL_SECONDS, remaining))
