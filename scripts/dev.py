#!/usr/bin/env python3
"""Cross-platform developer commands (Windows, macOS, Linux). Standard library only.

  python scripts/dev.py doctor   Check tool versions against the supported ranges.
  python scripts/dev.py setup    Create .venv, install backend and frontend dependencies from the locks.
  python scripts/dev.py api      Run the Flask API on http://127.0.0.1:5000 (auto-reload).
  python scripts/dev.py web      Run the Vite dev server on http://127.0.0.1:5173 (proxies /api).
  python scripts/dev.py db       Start the local PostgreSQL (Docker Compose, port 54329 by default).
  python scripts/dev.py migrate  Apply database migrations to the database in your .env.
  python scripts/dev.py redis    Start the local Redis (Docker Compose, port 16379 by default).
  python scripts/dev.py graph    Start the local Neo4j (port 17687) and create its constraints.
  python scripts/dev.py worker   Run the background worker on this machine (needs db and redis).
  python scripts/dev.py worker-docker  Run the worker in Docker (Linux: real process isolation).
  python scripts/dev.py rehearse [--outcome ...]  Submit a development-only rehearsal job and
                                 follow it (a worker must be running).
  python scripts/dev.py check    Run every lint, type, format and test check for both halves.

Run `setup` once; use `api` and `web` in two terminals. Nothing here needs bash.

CAE_DATABASE_URL, CAE_REDIS_URL and CAE_NEO4J_URI (in your shell or in .env) choose where the
services are. For one on this machine, `db`, `redis` and `graph` publish on that URL's port. The
graph is optional: without CAE_NEO4J_URI analyses complete and no graph is built.
"""

import argparse
import os
import shutil
import signal
import socket
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent.parent
BACKEND = ROOT / "backend"
FRONTEND = ROOT / "frontend"
VENV = ROOT / ".venv"
PY_MIN, PY_MAX_EXCL = (3, 12), (3, 14)
NODE_OK_MAJORS = {22: (22, 13), 24: (24, 0)}  # major -> minimum (major, minor)
LOCAL_DB_PORT = 54329
# Below 49152: Windows (Hyper-V, WinNAT) can reserve ports in the range above it (KI-44).
LOCAL_REDIS_PORT = 16379
LOCAL_NEO4J_PORT = 17687
LOCAL_HOSTS = {"127.0.0.1", "localhost", "::1"}
ENV_FILE = ROOT / ".env"


def setting(name: str) -> str:
    """A variable from the shell, else from .env (read as the application reads it)."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        lines = ENV_FILE.read_text(encoding="utf-8-sig").splitlines()
    except OSError:
        return ""
    value = ""
    for line in lines:
        key, separator, rest = line.strip().removeprefix("export ").partition("=")
        if separator and key.strip() == name:
            rest = rest.strip()
            if rest[:1] in ("'", '"'):
                value = rest[1:].split(rest[0])[0]
            else:
                value = rest.split(" #")[0].strip()
    return value


def local_port(variable: str, default: int) -> int | None:
    """The port of a service on this machine; None when the variable points somewhere else."""
    url = setting(variable)
    if not url:
        return default
    try:
        parts = urlsplit(url)
        return (parts.port or default) if parts.hostname in LOCAL_HOSTS else None
    except ValueError:
        sys.exit(f"{variable} is not a valid URL.")


def test_database_url() -> str:
    # Only the port comes from your settings: tests empty this database, so it is always the
    # local Compose one, with its owner role.
    port = local_port("CAE_DATABASE_URL", LOCAL_DB_PORT) or LOCAL_DB_PORT
    return f"postgresql://cae:cae-local-only@127.0.0.1:{port}/cae_test"


def test_redis_url() -> str:
    # Database 15 is the tests': they empty it. Development uses database 0.
    port = local_port("CAE_REDIS_URL", LOCAL_REDIS_PORT) or LOCAL_REDIS_PORT
    return f"redis://127.0.0.1:{port}/15"


def test_neo4j_uri() -> str:
    # Graph tests add and remove only their own runs, so the development database is safe to use.
    port = local_port("CAE_NEO4J_URI", LOCAL_NEO4J_PORT) or LOCAL_NEO4J_PORT
    return f"bolt://127.0.0.1:{port}"


def venv_python() -> Path:
    return VENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def run(cmd: list[str], cwd: Path, env: dict[str, str] | None = None) -> None:
    print(f"\n> ({cwd.relative_to(ROOT) or '.'}) {' '.join(cmd)}", flush=True)
    merged = {**os.environ, **(env or {})}
    result = subprocess.run(cmd, cwd=cwd, env=merged, check=False)
    if result.returncode != 0:
        sys.exit(result.returncode)


def npm() -> str:
    found = shutil.which("npm")  # resolves npm.cmd on Windows
    if found is None:
        sys.exit("npm was not found. Install Node.js (see README).")
    return found


def node_version() -> tuple[int, int, int] | None:
    node = shutil.which("node")
    if node is None:
        return None
    out = subprocess.run([node, "--version"], capture_output=True, text=True, check=False).stdout
    try:
        major, minor, patch = (int(p) for p in out.strip().lstrip("v").split("."))
    except ValueError:
        return None
    return major, minor, patch


def doctor() -> int:
    problems = 0
    py = sys.version_info[:2]
    ok = PY_MIN <= py < PY_MAX_EXCL
    print(f"[{'ok' if ok else 'FAIL'}] Python {sys.version.split()[0]} (supported: 3.12 and 3.13)")
    problems += not ok
    node = node_version()
    if node is None:
        print("[FAIL] Node.js not found (need 22.13+ or 24+)")
        problems += 1
    else:
        minimum = NODE_OK_MAJORS.get(node[0])
        ok = minimum is not None and node[:2] >= minimum
        print(f"[{'ok' if ok else 'FAIL'}] Node.js {'.'.join(map(str, node))} (supported: 22.13+ or 24+)")
        problems += not ok
    for tool in ("npm", "git", "docker"):
        path = shutil.which(tool)
        print(f"[{'ok' if path else 'info'}] {tool}: {path or 'not found' + (' (optional)' if tool == 'docker' else '')}")
        problems += path is None and tool != "docker"
    print(f"[{'ok' if venv_python().exists() else 'info'}] virtual environment: {VENV}")
    return 1 if problems else 0


def setup() -> None:
    if doctor() != 0:
        sys.exit("Fix the problems above, then run setup again.")
    if not venv_python().exists():
        run([sys.executable, "-m", "venv", str(VENV)], ROOT)
    py = str(venv_python())
    run([py, "-m", "pip", "install", "--upgrade", "pip"], ROOT)
    run([py, "-m", "pip", "install", "-r", "backend/requirements-dev.txt"], ROOT)
    run([npm(), "ci"], FRONTEND)
    print("\nSetup complete. Next: `python scripts/dev.py api` and `python scripts/dev.py web`.")


def require_venv() -> str:
    if not venv_python().exists():
        sys.exit("No virtual environment yet. Run: python scripts/dev.py setup")
    return str(venv_python())


def api() -> None:
    py = require_venv()
    env = {"CAE_ENV": "development", "CAE_LOG_FORMAT": "console", "FLASK_DEBUG": "1"}
    run([py, "-m", "flask", "--app", "app.wsgi", "run", "--host", "127.0.0.1", "--port", "5000"], BACKEND, env)


def web() -> None:
    if not (FRONTEND / "node_modules").exists():
        sys.exit("Frontend dependencies are missing. Run: python scripts/dev.py setup")
    run([npm(), "run", "dev"], FRONTEND)


def _start_service(service: str, variable: str, default: int, port_variable: str) -> None:
    port = local_port(variable, default)
    if port is None:
        sys.exit(f"{variable} points to another machine, so there is nothing to start here.")
    docker = shutil.which("docker")
    if docker is None:
        sys.exit(f"Docker not found. Install Docker Desktop, or point {variable} elsewhere.")
    command = [docker, "compose", "up", "-d", "--wait", service]
    run(command, ROOT, {port_variable: str(port)})


def db() -> None:
    _start_service("db", "CAE_DATABASE_URL", LOCAL_DB_PORT, "CAE_LOCAL_DB_PORT")


def redis() -> None:
    _start_service("redis", "CAE_REDIS_URL", LOCAL_REDIS_PORT, "CAE_LOCAL_REDIS_PORT")


def graph() -> None:
    py = require_venv()
    if not setting("CAE_NEO4J_URI") or len(setting("CAE_NEO4J_PASSWORD")) < 8:
        sys.exit(
            "Add these to .env first (the password is yours to choose, at least 8 characters):\n"
            f"  CAE_NEO4J_URI=bolt://127.0.0.1:{LOCAL_NEO4J_PORT}\n"
            "  CAE_NEO4J_PASSWORD=..."
        )
    _start_service("neo4j", "CAE_NEO4J_URI", LOCAL_NEO4J_PORT, "CAE_LOCAL_NEO4J_PORT")
    run([py, "-m", "app.workers.graph", "setup"], BACKEND, _local_service_env())


def _local_service_env() -> dict[str, str]:
    """Defaults that point a development process at the Compose services, unless .env says more."""
    env = {"CAE_ENV": "development", "CAE_LOG_FORMAT": "console"}
    if not setting("CAE_REDIS_URL"):  # a shell variable would override what .env says
        env["CAE_REDIS_URL"] = f"redis://127.0.0.1:{LOCAL_REDIS_PORT}/0"
    return env


def _run_stoppable(cmd: list[str], cwd: Path, env: dict[str, str]) -> None:
    """Windows: pass Ctrl+C on to the worker as Ctrl+Break, which always reaches it (KI-36).

    The worker gets its own process group, and this script turns a key press into the event RQ
    listens for. First press: hand the job back and exit. Second: force. Third: kill.
    """
    if sys.platform != "win32":  # also tells the type checker which names below exist
        return
    import ctypes

    ctypes.windll.kernel32.SetConsoleCtrlHandler(None, False)  # undo an inherited "ignore Ctrl+C"
    presses: list[int] = []

    def pressed(signum: int, _frame: object) -> None:
        presses.append(signum)

    signal.signal(signal.SIGINT, pressed)
    signal.signal(signal.SIGBREAK, pressed)
    print(f"\n> ({cwd.relative_to(ROOT)}) {' '.join(cmd)}", flush=True)
    process = subprocess.Popen(
        cmd, cwd=cwd, env={**os.environ, **env}, creationflags=subprocess.CREATE_NEW_PROCESS_GROUP
    )
    handled = 0
    while process.poll() is None:
        time.sleep(0.2)
        if len(presses) > handled:
            handled = len(presses)
            if handled >= 3:
                process.kill()
            else:
                print("stopping the worker (press Ctrl+C again to force)", flush=True)
                process.send_signal(signal.CTRL_BREAK_EVENT)
    if process.returncode not in (0, None) and not presses:
        sys.exit(process.returncode)


def worker() -> None:
    """On Windows RQ cannot fork, so jobs run inside this process (SimpleWorker); in Docker or on
    Linux and macOS the worker forks a child per job. The job code is the same either way."""
    py = require_venv()
    port = local_port("CAE_REDIS_URL", LOCAL_REDIS_PORT)
    if port is not None and not local_port_is_up(port):
        sys.exit(f"Redis is not answering on port {port}. Start it: python scripts/dev.py redis")
    if setting("CAE_NEO4J_URI"):
        port = local_port("CAE_NEO4J_URI", LOCAL_NEO4J_PORT)
        if port is not None and not local_port_is_up(port):
            print(
                f"NOTE: Neo4j is not answering on port {port}. Analyses will complete; graphs are "
                "built once it is up (python scripts/dev.py graph)."
            )
    command = [py, "-m", "app.workers"]
    if sys.platform == "win32":
        _run_stoppable(command, BACKEND, _local_service_env())
    else:
        run(command, BACKEND, _local_service_env())


def worker_docker() -> None:
    docker = shutil.which("docker")
    if docker is None:
        sys.exit("Docker not found. Install Docker Desktop.")
    run([docker, "compose", "--profile", "worker", "up", "--build", "worker"], ROOT)


def rehearse(arguments: list[str]) -> None:
    py = require_venv()
    run([py, "-m", "app.workers.rehearse", *arguments], BACKEND, _local_service_env())


def migrate() -> None:
    run([require_venv(), "-m", "alembic", "upgrade", "head"], BACKEND)


def local_port_is_up(port: int) -> bool:
    try:
        with socket.create_connection(("127.0.0.1", port), timeout=1):
            return True
    except OSError:
        return False


def check() -> None:
    py = require_venv()
    if not os.environ.get("CAE_TEST_DATABASE_URL"):
        database_url = test_database_url()
        port = urlsplit(database_url).port
        if port is not None and local_port_is_up(port):
            os.environ["CAE_TEST_DATABASE_URL"] = database_url
            print(f"Database tests will use the local test database on port {port}.")
        else:
            print("WARNING: database tests will be SKIPPED. Run `python scripts/dev.py db` first.")
    if not os.environ.get("CAE_TEST_REDIS_URL"):
        redis_url = test_redis_url()
        port = urlsplit(redis_url).port
        if port is not None and local_port_is_up(port):
            os.environ["CAE_TEST_REDIS_URL"] = redis_url
            print(f"Queue tests will use the local Redis on port {port} (database 15).")
        else:
            print("WARNING: queue tests will be SKIPPED. Run `python scripts/dev.py redis` first.")
    if not os.environ.get("CAE_TEST_NEO4J_URI"):
        uri = test_neo4j_uri()
        password = setting("CAE_NEO4J_PASSWORD")
        if password and local_port_is_up(urlsplit(uri).port or LOCAL_NEO4J_PORT):
            os.environ["CAE_TEST_NEO4J_URI"] = uri
            os.environ["CAE_TEST_NEO4J_PASSWORD"] = password
            print(f"Graph tests will use the local Neo4j at {uri}.")
        else:
            print("WARNING: graph tests will be SKIPPED. Run `python scripts/dev.py graph` first.")
    run([py, "-m", "ruff", "check", "."], BACKEND)
    run([py, "-m", "ruff", "format", "--check", "."], BACKEND)
    run([py, "-m", "mypy"], BACKEND)
    run([py, "-m", "pytest"], BACKEND)
    run([npm(), "run", "check"], FRONTEND)
    run([npm(), "run", "build"], FRONTEND)
    print("\nAll checks passed.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "command",
        choices=[
            "doctor", "setup", "api", "web", "db", "redis", "graph", "migrate",
            "worker", "worker-docker", "rehearse", "check",
        ],
    )
    args, extra = parser.parse_known_args()
    command = args.command
    if command == "doctor":
        sys.exit(doctor())
    if command == "rehearse":
        rehearse(extra)
        return
    if extra:
        parser.error(f"unrecognized arguments: {' '.join(extra)}")
    commands = {"setup": setup, "api": api, "web": web, "check": check}
    commands |= {"db": db, "redis": redis, "graph": graph, "migrate": migrate}
    commands |= {"worker": worker, "worker-docker": worker_docker}
    commands[command]()


if __name__ == "__main__":
    main()
