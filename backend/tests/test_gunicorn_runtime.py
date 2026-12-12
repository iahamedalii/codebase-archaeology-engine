"""Real gunicorn, started the way the container starts it: an unprivileged user with no home.

The image creates its user with ``useradd --no-create-home``, so ``$HOME`` points at a directory
that does not exist and cannot be created. Gunicorn 25.1+ tries to create ``$HOME/.gunicorn`` for
its control socket and logged ``Control server error: [Errno 13] Permission denied`` at every start
(found by the owner's Docker verification of Phase 2). These tests start real gunicorn processes.
"""

import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

pytest.importorskip("gunicorn", reason="gunicorn is not installed on Windows")

if sys.platform == "win32":  # pragma: no cover - the container runs Linux
    pytest.skip("gunicorn needs a POSIX system", allow_module_level=True)

BACKEND = Path(__file__).resolve().parent.parent
NOBODY = 65534


def _free_port() -> int:
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _run_gunicorn(args: list[str], home: Path, port: int, log: Path) -> tuple[int | None, str]:
    """Start gunicorn, wait for /health, stop it. Returns (health status or None, its log)."""
    env = {k: v for k, v in os.environ.items() if k != "XDG_RUNTIME_DIR"}
    env.update({"HOME": str(home), "PORT": str(port), "CAE_ENV": "production"})
    # Production requires these (ADR-0013). Nothing connects at start-up, so none has to exist.
    env["CAE_SUPABASE_URL"] = "https://project.example.invalid"
    env["CAE_DATABASE_URL"] = "postgresql://cae:unused@127.0.0.1:1/cae"
    # Root would be allowed to create the directory, so drop to an unprivileged user like the image.
    drop = os.geteuid() == 0
    status: int | None = None
    with log.open("wb") as sink:
        try:
            proc = subprocess.Popen(  # noqa: S603 - fixed arguments, test only
                [sys.executable, "-m", "gunicorn", *args],
                cwd=BACKEND,
                env=env,
                stdout=sink,
                stderr=subprocess.STDOUT,
                user=NOBODY if drop else None,
                group=NOBODY if drop else None,
                extra_groups=[] if drop else None,
            )
        except PermissionError:
            pytest.skip(
                "the unprivileged user cannot run this Python interpreter (installed under /root?)"
            )
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline and proc.poll() is None:
                try:
                    url = f"http://127.0.0.1:{port}/api/v1/health"
                    with urllib.request.urlopen(url, timeout=2) as resp:
                        status = int(resp.status)
                        break
                except (urllib.error.URLError, OSError):
                    time.sleep(0.2)
            time.sleep(0.5)  # give a background thread time to log a startup error
        finally:
            proc.terminate()
            proc.wait(timeout=15)
    return status, log.read_text(encoding="utf-8", errors="replace")


def test_gunicorn_starts_cleanly_for_a_user_with_no_usable_home() -> None:
    # A dedicated directory the dropped (unprivileged) user can traverse, unlike pytest's 0700 root.
    base = Path(tempfile.mkdtemp(prefix="cae-gunicorn-"))
    base.chmod(0o755)
    readonly = base / "home"
    readonly.mkdir()
    readonly.chmod(0o555)
    home = readonly / "cae"  # missing, and its parent is not writable: like /home/cae
    try:
        if os.geteuid() != 0:
            with pytest.raises(PermissionError):  # confirm this environment really cannot create it
                home.mkdir()

        # Control: gunicorn's own defaults (control socket on) must reproduce the failure here, or
        # the check below would prove nothing. Gunicorn auto-loads ./gunicorn.conf.py, so an empty
        # config file is passed explicitly to keep the project's settings out of this run.
        empty_conf = base / "empty_gunicorn_conf.py"
        empty_conf.write_text("", encoding="utf-8")
        empty_conf.chmod(0o644)
        port = _free_port()
        _, baseline = _run_gunicorn(
            ["--config", str(empty_conf), "--bind", f"127.0.0.1:{port}", "app.wsgi:app"],
            home,
            port,
            base / "baseline.log",
        )
        if "Control server error" not in baseline:
            pytest.skip(
                "this environment does not reproduce the control-socket failure:\n"
                + baseline[-800:]
            )

        # Treatment: the project's configuration, exactly as the container uses it.
        port = _free_port()
        status, log = _run_gunicorn(
            ["--config", "gunicorn.conf.py", "app.wsgi:app"], home, port, base / "project.log"
        )
        created = home.exists()
    finally:
        readonly.chmod(0o755)
        shutil.rmtree(base, ignore_errors=True)

    assert status == 200, log
    assert "Control server error" not in log
    assert "Control socket" not in log
    assert "[ERROR]" not in log, log
    assert not created, "gunicorn must not need (or create) a home directory"
