"""Deployment scripts (ADR-0010 to ADR-0012), exercised against real local servers.

``smoke_test.py`` runs over real HTTP against this project's Flask app and a small static server
that mimics the deployed frontend. ``probe_proxy_chain.py`` and ``analyze_proxy_logs.py`` are
checked with the API's own log output and with synthetic logs, including every way the analysis
must refuse to call a proxy chain "established".
"""

import argparse
import importlib.util
import json
import sys
import threading
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from types import ModuleType
from typing import Any

import pytest
from werkzeug.serving import make_server

from app import create_app
from app.config import Settings
from identity_provider import running_identity_provider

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
        # The API origin the Content-Security-Policy allows; None means "same as the bundle".
        self.csp_api: str | None = None
        self.seen_user_agents: list[str] = []
        # Code splitting: the API address sits in a chunk the entry script names.
        self.chunked = False
        # A deploy still propagating: this many requests for the entry get the app page instead.
        self.entry_missing_for = 0
        # Like Cloudflare's "error code: 1010": reject clients whose User-Agent starts with this.
        self.reject_agent_prefix: str | None = None


@contextmanager
def _static_web(site: _Site) -> Iterator[str]:
    """A stand-in for the deployed frontend: SPA fallback, security headers, one JS bundle."""
    index = (
        b'<!doctype html><html><body><div id="root"></div>'
        b'<script type="module" src="/assets/index-abc123.js"></script></body></html>'
    )

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            agent = self.headers.get("User-Agent", "")
            site.seen_user_agents.append(agent)
            if site.reject_agent_prefix and agent.lower().startswith(
                site.reject_agent_prefix.lower()
            ):
                # What the real block page looked like: 403, plain text, the edge's own headers
                # (SAMEORIGIN, same-origin) and none of the application's.
                body = b"error code: 1010"
                self.send_response(403)
                self.send_header("Content-Type", "text/plain; charset=UTF-8")
                self.send_header("Content-Length", str(len(body)))
                self.send_header("X-Frame-Options", "SAMEORIGIN")
                self.send_header("Referrer-Policy", "same-origin")
                self.end_headers()
                self.wfile.write(body)
                return
            entry = self.path == "/assets/index-abc123.js"
            if entry and site.entry_missing_for > 0:
                site.entry_missing_for -= 1
                body, ctype = index, "text/html; charset=utf-8"
            elif entry and site.chunked:
                body, ctype = b'import("./assets/client-def456.js")', "text/javascript"
            elif entry or self.path == "/assets/client-def456.js":
                body, ctype = f'const api="{site.bundle_api}";'.encode(), "text/javascript"
            else:  # every other path, /status included, gets the app (SPA fallback)
                body, ctype = index, "text/html; charset=utf-8"
            self.send_response(200)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("X-Frame-Options", "DENY")
            self.send_header(
                "Content-Security-Policy",
                f"default-src 'self'; connect-src 'self' {site.csp_api or site.bundle_api}",
            )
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
def _api(wrap: Callable[[Any], Any] | None = None, **settings: Any) -> Iterator[str]:
    # With an identity provider configured, so /users/me answers as it does when deployed.
    with running_identity_provider() as idp:
        app = create_app(
            Settings(
                _env_file=None, env="test", log_format="json", supabase_url=idp.url, **settings
            )
        )
        server = make_server("127.0.0.1", 0, wrap(app) if wrap else app, threaded=True)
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
    site = _Site()
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.csp_api = api  # only the bundle is wrong
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    detail = {name: d for name, _, d in report.results}["web_bundle_points_at_the_api"]
    assert _failed(report) == {"web_bundle_points_at_the_api"}
    assert "VITE_API_BASE_URL" in detail


@pytest.mark.parametrize(
    ("chunked", "missing_for", "passes"),
    [
        (True, 0, True),  # the address is in a lazily loaded chunk
        (False, 2, True),  # the new script appears after a moment
        (False, smoke.ASSET_ATTEMPTS, False),  # it never appears: bounded, then a failure
    ],
)
def test_smoke_test_reads_chunks_and_waits_briefly_for_a_new_script(
    chunked: bool, missing_for: int, passes: bool
) -> None:
    site = _Site()
    site.chunked, site.entry_missing_for = chunked, missing_for
    waits: list[float] = []
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.bundle_api = api
        report = smoke.run_checks(_options(api, web), sleep=waits.append)

    assert _failed(report) == (set() if passes else {"web_bundle_points_at_the_api"})
    assert len(waits) == min(missing_for, smoke.ASSET_ATTEMPTS - 1)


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


# --- repeated response header lines (found by the first real Render deployment) -----------------
#
# Render's edge sends `Vary: Accept-Encoding` as its own header line next to the API's
# `Vary: Origin`. The smoke test once kept only the last line and reported a false CORS failure.


class _AddHeaderLines:
    """WSGI wrapper that adds response header lines, like a proxy or compression layer would."""

    def __init__(self, app: Any, lines: list[tuple[str, str]], *, first: bool = False) -> None:
        self.app, self.lines, self.first = app, lines, first

    def __call__(self, environ: Any, start_response: Any) -> Any:
        def start(status: str, headers: list[tuple[str, str]], exc_info: Any = None) -> Any:
            merged = [*self.lines, *headers] if self.first else [*headers, *self.lines]
            return start_response(status, merged, exc_info)

        return self.app(environ, start)


def _two_vary_lines(first: bool) -> Callable[[Any], Any]:
    return lambda app: _AddHeaderLines(app, [("Vary", "Accept-Encoding")], first=first)


@contextmanager
def _static_server_sending(status: int, lines: list[tuple[str, str]]) -> Iterator[str]:
    """A bare HTTP server that answers every GET with `status` and exactly these header lines."""

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            self.send_response(status)
            for name, value in lines:
                self.send_header(name, value)
            self.send_header("Content-Length", "0")
            self.end_headers()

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


def test_combine_headers_keeps_every_value_of_a_repeated_header_in_order() -> None:
    combined = smoke.combine_headers(
        [("Vary", "Origin"), ("Content-Type", "text/html"), ("vary", "Accept-Encoding")]
    )
    assert combined == {"vary": "Origin, Accept-Encoding", "content-type": "text/html"}


def test_combine_headers_lowercases_names_and_leaves_single_headers_untouched() -> None:
    combined = smoke.combine_headers([("X-Frame-Options", "DENY"), ("ETag", 'W/"a, b"')])
    assert combined == {"x-frame-options": "DENY", "etag": 'W/"a, b"'}
    assert smoke.combine_headers([]) == {}


def test_combine_headers_combines_three_or_more_lines() -> None:
    lines = [("Vary", "Origin"), ("Vary", "Accept-Encoding"), ("Vary", "Accept-Language")]
    assert smoke.combine_headers(lines)["vary"] == "Origin, Accept-Encoding, Accept-Language"


@pytest.mark.parametrize("status", [200, 404, 403, 500])
@pytest.mark.parametrize(
    "lines",
    [
        [("Vary", "Origin"), ("Vary", "Accept-Encoding")],
        [("Vary", "Accept-Encoding"), ("Vary", "Origin")],
    ],
    ids=["origin-first", "origin-last"],
)
def test_http_fetch_combines_repeated_vary_lines_for_success_and_error_responses(
    status: int, lines: list[tuple[str, str]]
) -> None:
    # 200 takes the normal urllib path; 4xx/5xx take the HTTPError path. Both must keep every line.
    with _static_server_sending(status, lines) as base:
        response = smoke.http_fetch("GET", f"{base}/", {}, 3.0)
    assert response.status == status
    values = {v.strip() for v in response.headers["vary"].split(",")}
    assert values == {"Origin", "Accept-Encoding"}, response.headers["vary"]


def test_http_fetch_still_returns_single_headers_unchanged() -> None:
    with _static_server_sending(200, [("Vary", "Origin"), ("X-Frame-Options", "DENY")]) as base:
        response = smoke.http_fetch("GET", f"{base}/", {}, 3.0)
    assert response.headers["vary"] == "Origin"
    assert response.headers["x-frame-options"] == "DENY"


@pytest.mark.parametrize("first", [False, True], ids=["proxy-line-last", "proxy-line-first"])
def test_smoke_test_passes_when_the_edge_adds_its_own_vary_line(first: bool) -> None:
    # The real API plus a layer that adds a separate `Vary: Accept-Encoding` line: the situation on
    # Render. The CORS checks must still see `Origin` however the lines are ordered.
    site = _Site()
    with _static_web(site) as web, _api(_two_vary_lines(first), cors_allowed_origins=web) as api:
        site.bundle_api = api
        raw = smoke.http_fetch("GET", f"{api}/api/v1/health", {"Origin": web}, 3.0)
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    assert {v.strip() for v in raw.headers["vary"].split(",")} == {"Origin", "Accept-Encoding"}
    assert report.ok, report.results
    assert "cors_varies_on_origin" in [name for name, passed, _ in report.results if passed]


def test_error_responses_from_the_api_keep_both_vary_values_too() -> None:
    site = _Site()
    with _static_web(site) as web, _api(_two_vary_lines(False), cors_allowed_origins=web) as api:
        response = smoke.http_fetch("GET", f"{api}/api/v1/no-such-route", {"Origin": web}, 3.0)
    assert response.status == 404
    assert {v.strip() for v in response.headers["vary"].split(",")} == {"Origin", "Accept-Encoding"}


def test_smoke_test_still_fails_when_vary_really_lacks_origin() -> None:
    # The fix must not make the check lenient: no `Origin` anywhere in Vary is still a failure.
    site = _Site()
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.bundle_api = api

        def fetch(method: str, url: str, headers: dict[str, str], timeout: float) -> Any:
            response = smoke.http_fetch(method, url, headers, timeout)
            stripped = {**response.headers, "vary": "Accept-Encoding"}
            return smoke.Response(response.status, stripped, response.body)

        report = smoke.run_checks(_options(api, web), fetch=fetch, sleep=_short_sleep)
    assert _failed(report) == {"cors_varies_on_origin"}


# --- the client's identity (found by the first deployment that included the frontend) -------------
#
# Cloudflare answered the default `Python-urllib/x` signature with HTTP 403 "error code: 1010", so
# every frontend check failed although the site served correctly to browsers and to curl (KI-16).


class _RecordUserAgent:
    """WSGI wrapper that records the User-Agent of every request the API receives."""

    def __init__(self, app: Any, sink: list[str]) -> None:
        self.app, self.sink = app, sink

    def __call__(self, environ: Any, start_response: Any) -> Any:
        self.sink.append(str(environ.get("HTTP_USER_AGENT", "")))
        return self.app(environ, start_response)


@contextmanager
def _server_recording_requests(status: int = 200) -> Iterator[tuple[str, list[dict[str, str]]]]:
    """A bare HTTP server that records the (lower-cased) headers of every GET it receives."""
    seen: list[dict[str, str]] = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            seen.append({k.lower(): v for k, v in self.headers.items()})
            self.send_response(status)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def log_message(self, *_args: object) -> None:
            return

    server = HTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}", seen
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=5)


def test_the_default_user_agent_is_honest_identifying_and_not_a_browser_or_the_python_default() -> (
    None
):
    agent = smoke.USER_AGENT
    assert agent.startswith("cae-smoke-test/")
    assert (
        "github.com/iahamedalii/codebase-archaeology-engine" in agent
    )  # says where to read about it
    for impersonation in ("Mozilla", "Chrome", "Safari", "Firefox", "Edg/"):
        assert impersonation not in agent
    assert "python-urllib" not in agent.lower()
    assert 0 < len(agent) <= smoke.MAX_USER_AGENT_CHARS
    assert agent.isprintable()


@pytest.mark.parametrize("status", [200, 404, 403])
def test_http_fetch_sends_the_identifying_user_agent_for_success_and_error_responses(
    status: int,
) -> None:
    # 200 takes the normal urllib path; 4xx takes the HTTPError path. Both must identify the client.
    with _server_recording_requests(status) as (base, seen):
        response = smoke.http_fetch("GET", f"{base}/", {"Accept": "text/html"}, 3.0)
    assert response.status == status
    assert [r["user-agent"] for r in seen] == [smoke.USER_AGENT]
    assert not seen[0]["user-agent"].lower().startswith("python-urllib")
    assert seen[0]["accept"] == "text/html"  # other request headers are untouched


@pytest.mark.parametrize("name", ["User-Agent", "user-agent", "USER-AGENT"])
def test_http_fetch_lets_a_caller_replace_the_user_agent_instead_of_adding_a_second(
    name: str,
) -> None:
    with _server_recording_requests() as (base, seen):
        smoke.http_fetch("GET", f"{base}/", {name: "custom-client/9"}, 3.0)
    assert [r["user-agent"] for r in seen] == ["custom-client/9"]


def test_http_fetch_still_combines_repeated_headers_when_it_sets_a_user_agent() -> None:
    # The two fixes must coexist: the repeated-header handling is unchanged by the identity change.
    lines = [("Vary", "Origin"), ("Vary", "Accept-Encoding")]
    with _static_server_sending(200, lines) as base:
        response = smoke.http_fetch("GET", f"{base}/", {}, 3.0)
    assert response.headers["vary"] == "Origin, Accept-Encoding"


def test_every_request_of_a_smoke_run_carries_the_default_user_agent() -> None:
    site = _Site()
    api_seen: list[str] = []
    with _static_web(site) as web:
        wrap = lambda app: _RecordUserAgent(app, api_seen)  # noqa: E731
        with _api(wrap, cors_allowed_origins=web) as api:
            site.bundle_api = api
            report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    assert report.ok, report.results
    assert len(api_seen) >= 9 and len(site.seen_user_agents) == 3  # health..preflights; web: 3 GETs
    assert set(api_seen) | set(site.seen_user_agents) == {smoke.USER_AGENT}


def test_a_configured_user_agent_reaches_every_request_of_a_smoke_run() -> None:
    site = _Site()
    api_seen: list[str] = []
    with _static_web(site) as web:
        wrap = lambda app: _RecordUserAgent(app, api_seen)  # noqa: E731
        with _api(wrap, cors_allowed_origins=web) as api:
            site.bundle_api = api
            options = _options(api, web, user_agent="ops-check/2 (contact: me)")
            report = smoke.run_checks(options, sleep=_short_sleep)
    assert report.ok, report.results
    assert set(api_seen) | set(site.seen_user_agents) == {"ops-check/2 (contact: me)"}


def test_the_configured_user_agent_applies_through_a_custom_transport_too() -> None:
    # run_checks must not rely on http_fetch's own default: any `fetch` receives the configured one.
    seen: list[str] = []

    def transport(method: str, url: str, headers: dict[str, str], timeout: float) -> Any:
        seen.append(headers.get("User-Agent", "<missing>"))
        return smoke.http_fetch(method, url, headers, timeout)

    with _deployment() as (api, web):
        smoke.run_checks(_options(api, web), fetch=transport, sleep=_short_sleep)
    assert seen
    assert set(seen) == {smoke.USER_AGENT}


def test_smoke_test_passes_against_an_edge_that_rejects_the_python_default_signature() -> None:
    site = _Site()
    site.reject_agent_prefix = "Python-urllib"
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.bundle_api = api
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    assert report.ok, report.results
    assert len(report.results) == 16  # all of them: 5 API + 6 CORS + 5 frontend
    assert set(site.seen_user_agents) == {smoke.USER_AGENT}


def test_the_old_python_identity_fails_every_frontend_check_and_says_why() -> None:
    site = _Site()
    site.reject_agent_prefix = "Python-urllib"
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.bundle_api = api
        report = smoke.run_checks(
            _options(api, web, user_agent="Python-urllib/3.13"), sleep=_short_sleep
        )
    passed = {name for name, ok, _ in report.results if ok}
    assert len(passed) == 11
    assert _failed(report) == {
        "web_content_security_policy",
        "web_root",
        "web_deep_link_serves_the_app",
        "web_security_headers",
        "web_bundle_points_at_the_api",
    }
    details = {name: detail for name, _, detail in report.results}
    for name in _failed(report):
        assert "error 1010" in details[name], (name, details[name])  # the cause is named
    assert "HTTP 403" in details["web_root"]
    assert "x-frame-options='SAMEORIGIN'" in details["web_security_headers"]  # the edge's page


def test_a_failing_frontend_is_still_a_failure_with_the_new_identity() -> None:
    # The identity change must not make the checks lenient: a missing app is still reported.
    site = _Site()
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.bundle_api, site.csp_api = "https://some-other-api.example", api
        report = smoke.run_checks(_options(api, web), sleep=_short_sleep)
    assert _failed(report) == {"web_bundle_points_at_the_api"}


@pytest.mark.parametrize(
    ("status", "body", "expected"),
    [
        (403, b"error code: 1010", True),
        (403, b"Error Code: 1010", True),  # case-insensitive
        (403, b"<html>Forbidden</html>", False),
        (403, b"error code: 1020", False),  # a different Cloudflare rule is not mistaken for it
        (200, b"error code: 1010", False),
        (404, b"error code: 1010", False),
    ],
)
def test_only_the_real_cloudflare_block_page_is_recognised(
    status: int, body: bytes, expected: bool
) -> None:
    assert smoke.blocked_by_cloudflare(smoke.Response(status, {}, body)) is expected


@pytest.mark.parametrize("value", ["", "   ", "a\r\nX-Injected: 1", "bad\x00agent", "x" * 201])
def test_the_user_agent_option_rejects_empty_oversized_and_header_injecting_values(
    value: str,
) -> None:
    with pytest.raises(argparse.ArgumentTypeError):
        smoke._user_agent(value)


def test_the_user_agent_option_trims_and_accepts_a_normal_value() -> None:
    assert (
        smoke._user_agent("  my-check/1 (+https://example.test)  ")
        == "my-check/1 (+https://example.test)"
    )


def test_the_command_line_sends_the_user_agent_it_was_given(
    capsys: pytest.CaptureFixture[str],
) -> None:
    site = _Site()
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.bundle_api = api
        code = smoke.main(
            [
                "--api-origin",
                api,
                "--web-origin",
                web,
                "--user-agent",
                "cli-test/3",
                "--cold-start-timeout",
                "5",
            ]
        )
    out = capsys.readouterr().out
    assert code == 0, out
    assert "User-Agent: cli-test/3" in out
    assert set(site.seen_user_agents) == {"cli-test/3"}


def test_the_command_line_default_is_the_identifying_user_agent(
    capsys: pytest.CaptureFixture[str],
) -> None:
    site = _Site()
    with _static_web(site) as web, _api(cors_allowed_origins=web) as api:
        site.bundle_api = api
        code = smoke.main(["--api-origin", api, "--web-origin", web, "--cold-start-timeout", "5"])
    assert code == 0, capsys.readouterr().out
    assert set(site.seen_user_agents) == {smoke.USER_AGENT}
