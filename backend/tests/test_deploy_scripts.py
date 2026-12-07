"""Deployment scripts (ADR-0010 to ADR-0012), exercised against real local servers.

``smoke_test.py`` runs over real HTTP against this project's Flask app and a small static server
that mimics the deployed frontend. ``probe_proxy_chain.py`` and ``analyze_proxy_logs.py`` are
checked with the API's own log output and with synthetic logs, including every way the analysis
must refuse to call a proxy chain "established".
"""

import importlib.util
import json
import sys
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from werkzeug.serving import make_server

from app import create_app
from app.config import Settings

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
COMMIT = "0123456789abcdef0123456789abcdef01234567"


def _load(name: str) -> ModuleType:
    spec = importlib.util.spec_from_file_location(f"scripts_{name}", SCRIPTS / f"{name}.py")
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


smoke = _load("smoke_test")
probe = _load("probe_proxy_chain")
analyze = _load("analyze_proxy_logs")


# --- local servers ------------------------------------------------------------------------------


class _Site:
    """Mutable facts the stand-in frontend serves: which API origin its bundle was built for."""

    def __init__(self) -> None:
        self.bundle_api = "http://elsewhere.invalid"


@contextmanager
def _static_web(site: _Site) -> Iterator[str]:
    """A stand-in for the deployed frontend: SPA fallback, security headers, one JS bundle."""
    index = (
        b'<!doctype html><html><body><div id="root"></div>'
        b'<script type="module" src="/assets/index-abc123.js"></script></body></html>'
    )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            if self.path == "/assets/index-abc123.js":
                body, ctype = f'const api="{site.bundle_api}";'.encode(), "text/javascript"
            else:  # every other path, /status included, gets the app (SPA fallback)
                body, ctype = index, "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *_args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@contextmanager
def _api(**settings: Any) -> Iterator[str]:
    app = create_app(Settings(_env_file=None, env="test", log_format="json", **settings))
    server = make_server("127.0.0.1", 0, app, threaded=True)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


@contextmanager
def _deployment(
    *, bundle_matches_api: bool = True, **api_settings: Any
) -> Iterator[tuple[str, str]]:
    """A local 'deployment': (api_origin, web_origin). The API allows the web origin, and the
    web bundle contains the API origin, exactly as a correct production build would."""
    site = _Site()
    with _static_web(site) as web, _api(cors_allowed_origins=web, **api_settings) as api:
        if bundle_matches_api:
            site.bundle_api = api
        yield api, web


def _options(api: str, web: str, **overrides: Any) -> Any:
    values: dict[str, Any] = {
        "api_origin": api,
        "web_origin": web,
        "cold_start_timeout": 3.0,
        "deploy_timeout": 1.0,
        "request_timeout": 3.0,
    }
    values.update(overrides)
    return smoke.Options(**values)


def _failed(report: Any) -> set[str]:
    return {name for name, passed, _ in report.results if not passed}


def _short_sleep(_seconds: float) -> None:
    time.sleep(0.05)


# --- smoke_test.py ------------------------------------------------------------------------------


def test_smoke_test_passes_against_a_correctly_configured_deployment() -> None:
    with _deployment(build_commit=COMMIT) as (api, web):
        report = smoke.run_checks(_options(api, web, expect_commit=COMMIT[:12]), sleep=_short_sleep)
    names = [name for name, _, _ in report.results]
    assert report.ok, report.results
    assert "api_health_runs_expected_commit" in names
    assert "cors_preflight_rejected_for_other_origins" in names
    assert "web_deep_link_serves_the_app" in names
    assert "web_bundle_points_at_the_api" in names


def test_smoke_test_without_an_expected_commit_only_needs_a_healthy_api() -> None:
    with _deployment() as (api, web):
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    assert report.ok, report.results
    assert "api_health" in [name for name, _, _ in report.results]


def test_smoke_test_fails_when_the_api_has_no_cors_configuration() -> None:
    site = _Site()
    with _static_web(site) as web, _api() as api:
        site.bundle_api = api
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    failed = _failed(report)
    assert {"cors_allows_the_web_origin", "cors_preflight_allowed"} <= failed
    assert not report.ok


def test_smoke_test_fails_when_the_api_allows_a_different_origin() -> None:
    site = _Site()
    with _static_web(site) as web, _api(cors_allowed_origins="http://127.0.0.1:1") as api:
        site.bundle_api = api
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    assert "cors_allows_the_web_origin" in _failed(report)
    assert "cors_preflight_allowed" in _failed(report)


def test_smoke_test_fails_when_the_api_runs_a_different_commit() -> None:
    with _deployment(build_commit=COMMIT) as (api, web):
        report = smoke.run_checks(_options(api, web, expect_commit="ffffffff"), sleep=_short_sleep)
    assert _failed(report) == {"api_health_runs_expected_commit"}
    assert len(report.results) == 1  # nothing else is judged against the wrong code


def test_smoke_test_stops_after_one_failure_when_the_api_is_unreachable() -> None:
    site = _Site()
    with _static_web(site) as web:
        report = smoke.run_checks(
            _options("http://127.0.0.1:9", web, cold_start_timeout=0.5), sleep=_short_sleep
        )
    assert _failed(report) == {"api_health"}
    assert len(report.results) == 1


def test_smoke_test_reports_a_bundle_built_for_the_wrong_api() -> None:
    with _deployment(bundle_matches_api=False) as (api, web):
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    detail = {name: d for name, _, d in report.results}["web_bundle_points_at_the_api"]
    assert _failed(report) == {"web_bundle_points_at_the_api"}
    assert "VITE_API_BASE_URL" in detail


def test_smoke_test_origin_arguments_must_be_origins() -> None:
    with pytest.raises(SystemExit):
        smoke.main(
            ["--api-origin", "https://x.example/api/v1", "--web-origin", "https://y.example"]
        )


# --- probe + analyzer ----------------------------------------------------------------------------


def test_probe_sends_every_scenario_with_a_unique_correlation_id(
    capsys: pytest.CaptureFixture[str],
) -> None:
    with _api(log_forwarded_headers=True) as api:
        manifest = probe.run(api, repeat=2, run_id="t1", timeout=5.0)
    logged = analyze.parse_log_records(capsys.readouterr().out)
    ids = [r["correlation_id"] for r in manifest["requests"]]
    assert len(ids) == len(set(ids)) == 2 * len(probe.SCENARIOS)
    assert set(ids) == set(logged)  # every probe request reached the API and was logged
    xff2 = logged["probe-t1-xff2-1"]
    assert xff2["fwd_x_forwarded_for"] == "203.0.113.10, 203.0.113.20"
    assert logged["probe-t1-clean-1"]["fwd_x_forwarded_for"] is None
    assert logged["probe-t1-cfip-1"]["fwd_cf_connecting_ip"] == "203.0.113.50"


def test_analyzer_refuses_to_conclude_anything_from_a_direct_local_run(
    capsys: pytest.CaptureFixture[str], tmp_path: Path
) -> None:
    # No proxy here, so the client IP never appears in X-Forwarded-For: nothing is established.
    with _api(log_forwarded_headers=True) as api:
        manifest = probe.run(api, repeat=3, run_id="t2", timeout=5.0)
    records = analyze.parse_log_records(capsys.readouterr().out)
    result = analyze.analyse_run(manifest, "127.0.0.1", records)
    candidate, reasons = analyze.verdict([result])
    assert candidate is None
    assert any("2 runs" in r for r in reasons)
    assert any("absent from X-Forwarded-For" in r for r in reasons)
    # The forged headers a client can set are visible as client-controllable.
    assert {"fwd_x_real_ip", "fwd_cf_connecting_ip"} <= set(result.echoed_headers)


# Synthetic logs: the shape a platform that APPENDS the client IP would produce.


def _synthetic(
    run_id: str,
    client_ip: str,
    *,
    repeat: int = 3,
    clean_chain: str | None = None,
    forged_prefix: bool = True,
    drop: set[str] | None = None,
) -> tuple[dict[str, Any], dict[str, dict[str, Any]]]:
    manifest: dict[str, Any] = {"run_id": run_id, "forged": probe.FORGED_VALUES, "requests": []}
    logs: dict[str, dict[str, Any]] = {}
    for scenario, headers in probe.SCENARIOS.items():
        for n in range(1, repeat + 1):
            cid = f"probe-{run_id}-{scenario}-{n}"
            manifest["requests"].append({"scenario": scenario, "correlation_id": cid})
            if drop and cid in drop:
                continue
            platform = clean_chain if clean_chain is not None else client_ip
            xff = headers.get("X-Forwarded-For")
            chain = f"{xff}, {platform}" if (xff and forged_prefix) else platform
            rec: dict[str, Any] = {
                "logger": "app.access",
                "correlation_id": cid,
                "fwd_x_forwarded_for": chain,
                "fwd_x_real_ip": None,
                "fwd_forwarded": None,
                "fwd_cf_connecting_ip": None,
                "fwd_true_client_ip": None,
            }
            logs[cid] = rec
    return manifest, logs


def _analyse(
    *runs: tuple[dict[str, Any], str, dict[str, dict[str, Any]]],
) -> tuple[int | None, list[str]]:
    all_logs: dict[str, dict[str, Any]] = {}
    results = []
    for manifest, client_ip, logs in runs:
        all_logs.update(logs)
        results.append((manifest, client_ip))
    analysed = [analyze.analyse_run(m, ip, all_logs) for m, ip in results]
    candidate, reasons = analyze.verdict(analysed)
    return candidate, list(reasons)


def test_analyzer_names_a_candidate_only_with_two_networks_and_consistent_evidence() -> None:
    m1, l1 = _synthetic("home", "198.51.100.23")
    m2, l2 = _synthetic("mobile", "192.0.2.77")
    candidate, reasons = _analyse((m1, "198.51.100.23", l1), (m2, "192.0.2.77", l2))
    assert candidate == 1
    assert reasons == []


def test_analyzer_does_not_accept_a_single_network() -> None:
    m1, l1 = _synthetic("home", "198.51.100.23")
    candidate, reasons = _analyse((m1, "198.51.100.23", l1))
    assert candidate is None
    assert any("different client IPs" in r for r in reasons)


def test_analyzer_does_not_accept_two_runs_from_the_same_ip() -> None:
    m1, l1 = _synthetic("a", "198.51.100.23")
    m2, l2 = _synthetic("b", "198.51.100.23")
    candidate, _ = _analyse((m1, "198.51.100.23", l1), (m2, "198.51.100.23", l2))
    assert candidate is None


def test_analyzer_does_not_accept_too_few_clean_samples() -> None:
    m1, l1 = _synthetic("home", "198.51.100.23", repeat=2)
    m2, l2 = _synthetic("mobile", "192.0.2.77", repeat=2)
    candidate, reasons = _analyse((m1, "198.51.100.23", l1), (m2, "192.0.2.77", l2))
    assert candidate is None
    assert any("clean sample" in r for r in reasons)


def test_analyzer_does_not_accept_a_position_that_differs_between_networks() -> None:
    m1, l1 = _synthetic("home", "198.51.100.23")  # client last: position 1
    m2, l2 = _synthetic("mobile", "192.0.2.77", clean_chain="192.0.2.77, 10.9.9.9")  # position 2
    candidate, reasons = _analyse((m1, "198.51.100.23", l1), (m2, "192.0.2.77", l2))
    assert candidate is None
    assert any("varied" in r for r in reasons)


def test_analyzer_does_not_accept_probe_requests_missing_from_the_logs() -> None:
    m1, l1 = _synthetic("home", "198.51.100.23", drop={"probe-home-clean-2"})
    m2, l2 = _synthetic("mobile", "192.0.2.77")
    candidate, reasons = _analyse((m1, "198.51.100.23", l1), (m2, "192.0.2.77", l2))
    assert candidate is None
    assert any("not found in the logs" in r for r in reasons)


def test_analyzer_does_not_accept_a_chain_where_forged_entries_displace_the_client() -> None:
    # A platform that REPLACES a client-supplied X-Forwarded-For would drop the client IP from the
    # forged scenarios; treat any such movement as unsafe.
    m1, l1 = _synthetic("home", "198.51.100.23", forged_prefix=False)
    for rec in l1.values():
        if rec["correlation_id"].startswith("probe-home-xff"):
            rec["fwd_x_forwarded_for"] = "203.0.113.20"  # client IP gone
    m2, l2 = _synthetic("mobile", "192.0.2.77")
    candidate, reasons = _analyse((m1, "198.51.100.23", l1), (m2, "192.0.2.77", l2))
    assert candidate is None
    assert any("moved the client IP" in r for r in reasons)


def test_analyzer_reads_render_style_log_lines_and_skips_everything_else() -> None:
    record = {
        "logger": "app.access",
        "correlation_id": "probe-x-clean-1",
        "fwd_x_forwarded_for": "1.2.3.4",
    }
    other = {
        "logger": "app.access",
        "correlation_id": "not-a-probe",
        "fwd_x_forwarded_for": "9.9.9.9",
    }
    text = "\n".join(
        [
            "Dec 05 10:00:01 cae-api[1]: " + json.dumps(record),
            json.dumps(other),
            "gunicorn started, no json here",
            "{not json at all",
        ]
    )
    assert set(analyze.parse_log_records(text)) == {"probe-x-clean-1"}


def test_analyzer_cli_exit_codes_and_wording(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    m1, l1 = _synthetic("home", "198.51.100.23")
    logs = tmp_path / "logs.txt"
    logs.write_text("\n".join(json.dumps(r) for r in l1.values()), encoding="utf-8")
    manifest = tmp_path / "home.json"
    manifest.write_text(json.dumps(m1), encoding="utf-8")
    code = analyze.main(["--logs", str(logs), "--run", f"{manifest}=198.51.100.23"])
    out = capsys.readouterr().out
    assert code == 2
    assert "NOT ESTABLISHED" in out
    assert "Keep CAE_TRUSTED_PROXY_COUNT=0" in out


def test_smoke_test_api_only_stage_skips_the_frontend_checks() -> None:
    with _deployment(build_commit=COMMIT) as (api, web):
        options = _options(api, web, expect_commit=COMMIT, check_web=False)
        report = smoke.run_checks(options, sleep=_short_sleep)
    names = {name for name, _, _ in report.results}
    assert report.ok, report.results
    assert "api_ready" in names
    assert not any(name.startswith("web_") for name in names)
