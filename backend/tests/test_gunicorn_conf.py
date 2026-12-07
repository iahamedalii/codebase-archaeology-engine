"""The container's gunicorn settings (ADR-0010): port binding and commit mapping."""

import importlib.util
from pathlib import Path
from types import ModuleType

import pytest

CONF = Path(__file__).resolve().parent.parent / "gunicorn.conf.py"


def _load(monkeypatch: pytest.MonkeyPatch, **env: str) -> ModuleType:
    for name in ("PORT", "CAE_WEB_WORKERS", "CAE_BUILD_COMMIT", "RENDER_GIT_COMMIT"):
        # setenv then delenv, so monkeypatch records the original state and restores it even when
        # the module under test sets a variable directly (the commit mapping does).
        monkeypatch.setenv(name, "")
        monkeypatch.delenv(name)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    spec = importlib.util.spec_from_file_location("gunicorn_conf_under_test", CONF)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_defaults_bind_all_interfaces_on_8000_with_two_workers(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    conf = _load(monkeypatch)
    assert conf.bind == "0.0.0.0:8000"
    assert conf.workers == 2
    assert conf.accesslog == "-"


def test_the_unused_control_socket_is_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    # Otherwise gunicorn 25.1+ tries to create $HOME/.gunicorn, which the container's non-root
    # user (no home directory) cannot, and logs an ERROR at every start.
    assert _load(monkeypatch).control_socket_disable is True


def test_the_platform_port_is_used_when_given(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _load(monkeypatch, PORT="10000").bind == "0.0.0.0:10000"


def test_worker_count_is_configurable(monkeypatch: pytest.MonkeyPatch) -> None:
    assert _load(monkeypatch, CAE_WEB_WORKERS="1").workers == 1


def test_render_commit_becomes_the_build_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    _load(monkeypatch, RENDER_GIT_COMMIT="0123456789abcdef0123456789abcdef01234567")
    import os

    assert os.environ["CAE_BUILD_COMMIT"] == "0123456789abcdef0123456789abcdef01234567"


def test_an_explicit_build_commit_wins_over_the_platform_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _load(monkeypatch, CAE_BUILD_COMMIT="aaaaaaa", RENDER_GIT_COMMIT="bbbbbbb")
    import os

    assert os.environ["CAE_BUILD_COMMIT"] == "aaaaaaa"


def test_no_commit_is_invented_when_the_platform_gives_none(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _load(monkeypatch)
    import os

    assert "CAE_BUILD_COMMIT" not in os.environ
