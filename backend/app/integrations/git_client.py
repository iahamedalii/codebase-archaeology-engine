"""Running git on untrusted repositories (ADR-0017).

What keeps it safe:

* The address is built here from a checked owner and name; only the listed protocols are allowed
  and redirects are not followed.
* The copy is **bare**: nothing is checked out, so no hook, filter, symlink or path from the
  repository ever reaches the filesystem. Files are read from git's object store.
* git sees none of the machine's configuration, cannot prompt, and inherits a minimal environment.
* A token travels in an environment variable, never in an argument or an address.
* Every command is polled: a cancel, a time limit or a size limit kills the whole process tree.
* git's own messages are classified and dropped; they are never logged or stored.
"""

import base64
import contextlib
import logging
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from collections.abc import Iterator, Sequence
from pathlib import Path
from typing import IO

from app.analysis.inventory import TreeEntry
from app.application.git import (
    FAILED,
    NETWORK,
    NOT_ACCESSIBLE,
    NOT_INSTALLED,
    REVISION_NOT_FOUND,
    TIMEOUT,
    TOO_LARGE,
    TOO_MANY_ENTRIES,
    Checkpoint,
    FetchResult,
    GitError,
)

logger = logging.getLogger(__name__)

POLL_SECONDS = 0.2
_DISK_CHECK_SECONDS = 1.0
_CHUNK = 65_536
_ERROR_TAIL = 4_096
_HASH = re.compile(r"[0-9a-f]{40}|[0-9a-f]{64}")

_MESSAGES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (REVISION_NOT_FOUND, ("couldn't find remote ref", "not our ref", "unadvertised object")),
    (
        NETWORK,
        (
            "could not resolve host",
            "failed to connect",
            "couldn't connect",
            "timed out",
            "connection reset",
            "early eof",
            "rpc failed",
            "returned error: 5",
            "returned error: 429",
            "ssl",
            "transfer closed",
            "operation too slow",
        ),
    ),
    (
        NOT_ACCESSIBLE,
        (
            "repository not found",
            "not found",
            "authentication failed",
            "could not read username",
            "terminal prompts disabled",
            "returned error: 401",
            "returned error: 403",
            "access denied",
            "does not appear to be a git repository",
            "redirect",
        ),
    ),
)


def _classify(message: str) -> str:
    lowered = message.lower()
    for kind, needles in _MESSAGES:
        if any(needle in lowered for needle in needles):
            return kind
    return FAILED


def _directory_size(directory: Path) -> int:
    total = 0
    for current, _, names in os.walk(directory):
        for name in names:
            try:
                total += os.lstat(os.path.join(current, name)).st_size
            except OSError:
                continue  # git renames its temporary files while we look
    return total


def _kill_tree(process: "subprocess.Popen[bytes]") -> None:
    """git starts helpers (transport, index-pack); they must go with it."""
    if process.poll() is not None:
        return
    if sys.platform == "win32":
        subprocess.run(  # noqa: S603
            ["taskkill", "/T", "/F", "/PID", str(process.pid)],  # noqa: S607
            capture_output=True,
            check=False,
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)
    try:
        process.wait(timeout=10)
    except subprocess.TimeoutExpired:  # pragma: no cover - the kernel did not deliver
        process.kill()


class GitClient:
    def __init__(
        self,
        executable: str = "git",
        *,
        environment: dict[str, str],
        base_url: str = "https://github.com",
        protocols: Sequence[str] = ("https",),
        timeout_seconds: int = 300,
    ) -> None:
        self._executable = executable
        self._environment = dict(environment)
        # Fixed in production. Tests point these at local repositories; no setting can.
        self._base_url = base_url.rstrip("/")
        self._protocols = tuple(protocols)
        self._timeout = timeout_seconds

    def remote_url(self, owner: str, name: str) -> str:
        return f"{self._base_url}/{owner}/{name}.git"

    # --- remote operations -------------------------------------------------------------------

    def resolve(
        self,
        url: str,
        revision_type: str,
        revision_name: str | None,
        *,
        token: str | None,
        checkpoint: Checkpoint,
    ) -> str:
        if revision_type == "commit":
            return revision_name or ""
        if revision_type == "default_branch":
            wanted = ["HEAD"]
        elif revision_type == "branch":
            wanted = [f"refs/heads/{revision_name}"]
        else:  # tag: an annotated tag lists the commit it points to with a ^{} suffix
            wanted = [f"refs/tags/{revision_name}^{{}}", f"refs/tags/{revision_name}"]
        with tempfile.TemporaryDirectory(prefix="cae-git-") as scratch:
            output = self._run(
                ["ls-remote", "--", url, *wanted],
                home=Path(scratch),
                token=token,
                checkpoint=checkpoint,
            )
        found: dict[str, str] = {}
        for line in output.decode("utf-8", "replace").splitlines():
            object_id, _, reference = line.partition("\t")
            if _HASH.fullmatch(object_id):
                found[reference] = object_id
        for reference in wanted:  # exact names only: git's patterns also match suffixes
            if reference in found:
                return found[reference]
        raise GitError(REVISION_NOT_FOUND)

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
        repository = directory / "repo.git"
        initialise = ["init", "--bare", "--quiet", "--template=", str(repository)]
        self._run(initialise, home=directory, checkpoint=checkpoint)
        self._run(
            [
                "-C",
                str(repository),
                "fetch",
                "--quiet",
                "--no-tags",
                "--no-recurse-submodules",
                f"--depth={depth}",
                "--",
                url,
                commit,
            ],
            home=directory,
            checkpoint=checkpoint,
            token=token,
            watch=directory,
            max_bytes=max_bytes,
        )
        kind = self._local(repository, ["cat-file", "-t", commit], directory, checkpoint)
        if kind.strip() != b"commit":
            raise GitError(REVISION_NOT_FOUND)
        count = self._local(repository, ["rev-list", "--count", commit], directory, checkpoint)
        shallow = self._local(
            repository, ["rev-parse", "--is-shallow-repository"], directory, checkpoint
        )
        size = _directory_size(repository)
        if size > max_bytes:
            raise GitError(TOO_LARGE)
        return FetchResult(int(count), shallow.strip() == b"true", size)

    # --- reading the copy --------------------------------------------------------------------

    def tree(
        self, directory: Path, commit: str, *, max_entries: int, checkpoint: Checkpoint
    ) -> Sequence[TreeEntry]:
        output = self._local(
            directory / "repo.git",
            ["ls-tree", "-r", "-l", "-z", "--full-tree", commit],
            directory,
            checkpoint,
        )
        records = output.split(b"\0")
        records.pop()  # the output ends with a terminator
        if len(records) > max_entries:
            raise GitError(TOO_MANY_ENTRIES)
        entries = []
        for record in records:
            header, _, path = record.partition(b"\t")
            mode, kind, object_id, size = header.split()
            entries.append(
                TreeEntry(
                    mode.decode(),
                    kind.decode(),
                    object_id.decode(),
                    None if size == b"-" else int(size),
                    path,
                )
            )
        return entries

    def heads(
        self, directory: Path, object_ids: Sequence[str], *, limit: int, checkpoint: Checkpoint
    ) -> Iterator[tuple[str, bytes]]:
        if not object_ids:
            return
        repository = directory / "repo.git"
        with tempfile.TemporaryFile() as wanted:
            wanted.write("".join(f"{object_id}\n" for object_id in object_ids).encode())
            wanted.seek(0)
            process = self._start(
                ["-C", str(repository), "cat-file", "--batch"],
                home=directory,
                stdin=wanted,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
            )
            try:
                if process.stdout is None:  # not reachable: stdout is a pipe
                    raise GitError(FAILED)
                deadline = time.monotonic() + self._timeout
                for object_id in object_ids:
                    checkpoint()
                    if time.monotonic() > deadline:
                        raise GitError(TIMEOUT)
                    yield object_id, self._read_object(process.stdout, limit)
            finally:
                _kill_tree(process)
                if process.stdout is not None:
                    process.stdout.close()

    @staticmethod
    def _read_object(stream: IO[bytes], limit: int) -> bytes:
        header = stream.readline().split()
        if len(header) != 3:
            raise GitError(FAILED)
        remaining = int(header[2])
        head = b""
        while remaining:
            chunk = stream.read(min(remaining, _CHUNK))
            if not chunk:
                raise GitError(FAILED)
            remaining -= len(chunk)
            if len(head) < limit:
                head += chunk[: limit - len(head)]
        stream.read(1)  # the newline after each object
        return head

    # --- running -----------------------------------------------------------------------------

    def _local(
        self, repository: Path, arguments: list[str], home: Path, checkpoint: Checkpoint
    ) -> bytes:
        return self._run(["-C", str(repository), *arguments], home=home, checkpoint=checkpoint)

    def _config(self) -> list[str]:
        settings = [
            "protocol.allow=never",
            *(f"protocol.{name}.allow=always" for name in self._protocols),
            "http.followRedirects=false",
            "http.lowSpeedLimit=1000",
            "http.lowSpeedTime=60",
            f"core.hooksPath={os.devnull}",
            "core.symlinks=false",
            "core.autocrlf=false",
            "core.fsmonitor=false",
            "core.longpaths=true",
            "credential.helper=",
            "fetch.recurseSubmodules=false",
            "gc.auto=0",
            "maintenance.auto=false",
            "pack.threads=1",
            "index.threads=1",
        ]
        if sys.platform == "win32":
            # Git for Windows keeps its certificate settings in the system file we ignore; the
            # Windows certificate store needs none.
            settings.append("http.sslBackend=schannel")
        return [part for setting in settings for part in ("-c", setting)]

    def _env(self, home: Path, token: str | None) -> dict[str, str]:
        env = {
            **self._environment,
            "HOME": str(home),
            "USERPROFILE": str(home),
            "XDG_CONFIG_HOME": str(home),
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_TERMINAL_PROMPT": "0",
            "GCM_INTERACTIVE": "never",
            "GIT_LFS_SKIP_SMUDGE": "1",
            "LC_ALL": "C",
        }
        if token is not None:
            credential = base64.b64encode(f"x-access-token:{token}".encode()).decode()
            env["GIT_CONFIG_COUNT"] = "1"
            env["GIT_CONFIG_KEY_0"] = f"http.{self._base_url}/.extraheader"
            env["GIT_CONFIG_VALUE_0"] = f"AUTHORIZATION: basic {credential}"
        return env

    def _start(
        self,
        arguments: list[str],
        *,
        home: Path,
        stdin: IO[bytes] | int,
        stdout: IO[bytes] | int,
        stderr: IO[bytes] | int,
        token: str | None = None,
    ) -> "subprocess.Popen[bytes]":
        command = [self._executable, *self._config(), *arguments]
        # Its own group, so it can be killed as a whole and does not receive the console's Ctrl+C.
        flags = 0
        if sys.platform == "win32":
            flags = subprocess.CREATE_NEW_PROCESS_GROUP
        try:
            return subprocess.Popen(  # noqa: S603 - a fixed program and checked arguments
                command,
                stdin=stdin,
                stdout=stdout,
                stderr=stderr,
                env=self._env(home, token),
                start_new_session=sys.platform != "win32",
                creationflags=flags,
            )
        except FileNotFoundError as error:
            raise GitError(NOT_INSTALLED) from error

    def _run(
        self,
        arguments: list[str],
        *,
        home: Path,
        checkpoint: Checkpoint,
        token: str | None = None,
        watch: Path | None = None,
        max_bytes: int | None = None,
    ) -> bytes:
        with tempfile.TemporaryFile() as out, tempfile.TemporaryFile() as err:
            process = self._start(
                arguments,
                home=home,
                stdin=subprocess.DEVNULL,
                stdout=out,
                stderr=err,
                token=token,
            )
            try:
                self._wait(process, checkpoint, watch, max_bytes)
            finally:
                _kill_tree(process)
            if process.returncode != 0:
                err.seek(max(0, err.seek(0, os.SEEK_END) - _ERROR_TAIL))
                kind = _classify(err.read().decode("utf-8", "replace"))
                logger.info("git failed", extra={"kind": kind, "status": process.returncode})
                raise GitError(kind)
            out.seek(0)
            return out.read()

    def _wait(
        self,
        process: "subprocess.Popen[bytes]",
        checkpoint: Checkpoint,
        watch: Path | None,
        max_bytes: int | None,
    ) -> None:
        deadline = time.monotonic() + self._timeout
        next_size_check = 0.0
        while True:
            try:
                process.wait(timeout=POLL_SECONDS)
                return
            except subprocess.TimeoutExpired:
                pass
            checkpoint()
            now = time.monotonic()
            if now > deadline:
                raise GitError(TIMEOUT)
            if watch is not None and max_bytes is not None and now >= next_size_check:
                next_size_check = now + _DISK_CHECK_SECONDS
                if _directory_size(watch) > max_bytes:
                    raise GitError(TOO_LARGE)
