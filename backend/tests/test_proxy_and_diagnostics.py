"""Forwarded-header trust (ADR-0011): off by default, and exactly N hops when enabled."""

import json

import pytest
from flask import Flask, Response, jsonify, request
from flask.testing import FlaskClient
from pydantic import ValidationError

from app import create_app
from app.config import Settings

FORGED = "203.0.113.99, 198.51.100.7"  # a client-supplied chain, attacker address leftmost


def _app_with_echo(**overrides: object) -> Flask:
    app = create_app(Settings(_env_file=None, env="test", **overrides))  # type: ignore[arg-type]

    @app.get("/echo-ip")
    def echo_ip() -> Response:
        return jsonify({"remote_addr": request.remote_addr})

    return app


def _remote_addr(client: FlaskClient, forwarded: str | None) -> str:
    headers = {} if forwarded is None else {"X-Forwarded-For": forwarded}
    return str(client.get("/echo-ip", headers=headers).get_json()["remote_addr"])


def test_default_trusts_no_forwarded_header_at_all() -> None:
    client = _app_with_echo().test_client()
    assert Settings(_env_file=None).trusted_proxy_count == 0
    assert _remote_addr(client, FORGED) == "127.0.0.1"
    assert _remote_addr(client, None) == "127.0.0.1"


def test_one_trusted_proxy_uses_the_rightmost_entry_not_the_forged_leftmost_one() -> None:
    client = _app_with_echo(trusted_proxy_count=1).test_client()
    assert _remote_addr(client, FORGED) == "198.51.100.7"


def test_two_trusted_proxies_use_the_second_entry_from_the_right() -> None:
    client = _app_with_echo(trusted_proxy_count=2).test_client()
    assert _remote_addr(client, "203.0.113.99, 192.0.2.10, 198.51.100.7") == "192.0.2.10"


def test_more_trusted_hops_than_entries_falls_back_to_the_socket_peer_address() -> None:
    client = _app_with_echo(trusted_proxy_count=3).test_client()
    assert _remote_addr(client, "198.51.100.7") != "198.51.100.7"  # not enough hops to trust it


@pytest.mark.parametrize("value", ["-1", "6", "abc"])
def test_invalid_trusted_proxy_counts_fail_at_startup(
    monkeypatch: pytest.MonkeyPatch, value: str
) -> None:
    monkeypatch.setenv("CAE_TRUSTED_PROXY_COUNT", value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def _access_record(
    app: Flask, capsys: pytest.CaptureFixture[str], **headers: str
) -> dict[str, object]:
    app.test_client().get("/api/v1/health", headers=headers)
    lines = [json.loads(x) for x in capsys.readouterr().out.splitlines() if x.startswith("{")]
    return next(r for r in lines if r.get("logger") == "app.access")


def test_forwarding_diagnostics_are_off_by_default(capsys: pytest.CaptureFixture[str]) -> None:
    record = _access_record(
        create_app(Settings(_env_file=None, env="test", log_format="json")),
        capsys,
        **{"X-Forwarded-For": "203.0.113.5"},
    )
    assert not any(key.startswith("fwd_") for key in record)
    assert "socket_peer" not in record


def test_forwarding_diagnostics_log_raw_headers_and_the_socket_peer_when_enabled(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app(
        Settings(_env_file=None, env="test", log_format="json", log_forwarded_headers=True)
    )
    record = _access_record(
        app,
        capsys,
        **{"X-Forwarded-For": "203.0.113.5, 10.0.0.1", "CF-Connecting-IP": "203.0.113.5"},
    )
    assert record["fwd_x_forwarded_for"] == "203.0.113.5, 10.0.0.1"
    assert record["fwd_cf_connecting_ip"] == "203.0.113.5"
    assert record["fwd_x_real_ip"] is None
    assert record["socket_peer"] == "127.0.0.1"


def test_diagnostics_report_the_original_peer_even_when_proxyfix_rewrites_remote_addr(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app(
        Settings(
            _env_file=None,
            env="test",
            log_format="json",
            log_forwarded_headers=True,
            trusted_proxy_count=1,
        )
    )
    record = _access_record(app, capsys, **{"X-Forwarded-For": "198.51.100.7"})
    assert record["socket_peer"] == "127.0.0.1"
    assert record["flask_remote_addr"] == "198.51.100.7"


def test_a_very_long_forwarding_header_is_truncated_in_the_log(
    capsys: pytest.CaptureFixture[str],
) -> None:
    app = create_app(
        Settings(_env_file=None, env="test", log_format="json", log_forwarded_headers=True)
    )
    record = _access_record(app, capsys, **{"X-Forwarded-For": "1" * 5000})
    assert len(str(record["fwd_x_forwarded_for"])) == 256
