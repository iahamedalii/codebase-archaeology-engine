"""``scripts/dev.py``: ports come from your settings, and the snapshot leaves editor files out."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"scripts_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture
def dev(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ModuleType:
    module = _load("dev")
    monkeypatch.setattr(module, "ENV_FILE", tmp_path / ".env")
    for name in ("CAE_DATABASE_URL", "CAE_REDIS_URL"):
        monkeypatch.delenv(name, raising=False)
    return module


def test_without_settings_the_defaults_apply(dev: ModuleType) -> None:
    assert dev.local_port("CAE_DATABASE_URL", dev.LOCAL_DB_PORT) == 54329
    assert dev.local_port("CAE_REDIS_URL", dev.LOCAL_REDIS_PORT) == 16379
    assert dev.test_redis_url() == "redis://127.0.0.1:16379/15"
    # Below the range Windows reserves from.
    assert dev.LOCAL_REDIS_PORT < 49_152


def test_a_url_in_dot_env_is_honoured_and_not_overridden(dev: ModuleType) -> None:
    dev.ENV_FILE.write_text(
        '# comment\nCAE_REDIS_URL="redis://127.0.0.1:17000/0"\n'
        "CAE_DATABASE_URL=postgresql://cae_app:x@localhost:15432/cae  # mine\n",
        encoding="utf-8",
    )

    assert dev.local_port("CAE_REDIS_URL", dev.LOCAL_REDIS_PORT) == 17000
    assert "CAE_REDIS_URL" not in dev._local_service_env()
    # Only the port is taken for the tests: never your user or your database.
    assert dev.test_database_url() == "postgresql://cae:cae-local-only@127.0.0.1:15432/cae_test"
    assert dev.test_redis_url() == "redis://127.0.0.1:17000/15"


def test_the_shell_wins_over_dot_env(dev: ModuleType, monkeypatch: pytest.MonkeyPatch) -> None:
    dev.ENV_FILE.write_text("CAE_REDIS_URL=redis://127.0.0.1:17000/0\n", encoding="utf-8")
    monkeypatch.setenv("CAE_REDIS_URL", "redis://127.0.0.1:18000/0")

    assert dev.local_port("CAE_REDIS_URL", dev.LOCAL_REDIS_PORT) == 18000


def test_tests_are_never_pointed_at_a_remote_database(
    dev: ModuleType, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("CAE_DATABASE_URL", "postgresql://u:p@db.example.com:6543/postgres")

    assert dev.local_port("CAE_DATABASE_URL", dev.LOCAL_DB_PORT) is None
    assert "@127.0.0.1:54329/cae_test" in dev.test_database_url()


def test_the_snapshot_leaves_out_editor_extension_files() -> None:
    snapshot = _load("snapshot")

    assert snapshot.excluded(Path(".github/modernize/.runtime/agent-hooks/telemetrySender.path"))
    assert not snapshot.excluded(Path(".github/workflows/ci.yml"))
    assert not snapshot.excluded(Path("backend/app/version.py"))
