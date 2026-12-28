#!/usr/bin/env python3
"""Post-deployment smoke test for the deployed API and frontend (Document 07 step 10). Stdlib only.

  python scripts/smoke_test.py --api-origin https://cae-api.onrender.com \\
      --web-origin https://codeatlas.example.workers.dev [--expect-commit <git sha>]

Add --api-only to judge just the API (the deploy workflow does this before it deploys the web).
Every request identifies itself with an explicit User-Agent (``--user-agent`` overrides it): the
default ``Python-urllib/x`` signature is rejected by Cloudflare with "error code: 1010" (HTTP 403),
which once made every frontend check fail although the site was serving correctly (KI-16).
Origins are scheme://host only (no path). The script waits for a sleeping free-tier API to wake
(``--cold-start-timeout``) and, with ``--expect-commit``, keeps polling ``/api/v1/health`` until the
API reports that commit (``--deploy-timeout``), so "the deploy finished" and "the right code is
running" are proven, not assumed. It makes only GET and OPTIONS requests and sends no real
credentials (one request carries a deliberately invalid token, which the API must refuse).
Exit code 0 means every check passed.
"""

import argparse
import re
import sys
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field
from typing import NamedTuple

EVIL_ORIGIN = "https://not-allowed.example"
# Deliberately not a token: the API must refuse it. No real credential is ever sent.
INVALID_TOKEN = "smoke-test-not-a-real-token"  # noqa: S105 - not a secret
POLL_SECONDS = 10.0
# Right after a deploy a new script can take a moment to reach every edge location (KI-62).
ASSET_ATTEMPTS = 6
# The API address may sit in a chunk the entry script loads; this bounds how many are read.
MAX_CHUNKS = 60

# An honest, identifying client name, not a browser impersonation: it says what the client is and
# where to read about it. Python's default "Python-urllib/x" is rejected by Cloudflare (error 1010).
USER_AGENT = "cae-smoke-test/1.0 (+https://github.com/iahamedalii/codebase-archaeology-engine)"
MAX_USER_AGENT_CHARS = 200
# Cloudflare's block page for a rejected client signature (HTTP 403, plain-text body).
CLOUDFLARE_BLOCK_MARKER = b"error code: 1010"


class Response(NamedTuple):
    status: int
    headers: dict[str, str]  # lower-case names
    body: bytes


Fetch = Callable[[str, str, dict[str, str], float], Response]


def combine_headers(pairs: Iterable[tuple[str, str]]) -> dict[str, str]:
    """Lower-case header names; repeated header lines are combined, in order, with ", ".

    A server (or a proxy in front of it) may send the same field on several lines, for example
    ``Vary: Origin`` and ``Vary: Accept-Encoding``. RFC 9110 section 5.3 says such lines are
    equivalent to one line with the values joined by commas, so a plain ``{name: value}`` dict,
    which keeps only the last line, would silently lose values. (``Set-Cookie`` is the one field
    that must not be combined; this script never reads it.)
    """
    combined: dict[str, str] = {}
    for name, value in pairs:
        key = name.lower()
        combined[key] = f"{combined[key]}, {value}" if key in combined else value
    return combined


def http_fetch(method: str, url: str, headers: dict[str, str], timeout: float) -> Response:
    """One HTTP request. Returns 4xx/5xx responses instead of raising; transport errors raise.

    Sends ``USER_AGENT`` unless the caller supplied its own ``User-Agent`` header (urllib folds the
    header name's case, so a caller's ``user-agent`` replaces the default rather than adding to it).
    """
    request = urllib.request.Request(  # noqa: S310
        url, method=method, headers={"User-Agent": USER_AGENT, **headers}
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as resp:  # noqa: S310
            return Response(resp.status, combine_headers(resp.headers.items()), resp.read())
    except urllib.error.HTTPError as error:
        return Response(error.code, combine_headers(error.headers.items()), error.read())


@dataclass
class Report:
    results: list[tuple[str, bool, str]] = field(default_factory=list)

    def check(self, name: str, passed: bool, detail: str) -> bool:
        self.results.append((name, passed, detail))
        print(f"  [{'PASS' if passed else 'FAIL'}] {name}: {detail}", flush=True)
        return passed

    @property
    def ok(self) -> bool:
        return all(passed for _, passed, _ in self.results)


@dataclass(frozen=True)
class Options:
    api_origin: str
    web_origin: str
    expect_commit: str | None = None
    cold_start_timeout: float = 120.0
    deploy_timeout: float = 600.0
    request_timeout: float = 20.0
    check_web: bool = True  # False: judge only the API (used between the API and web deploys)
    user_agent: str = USER_AGENT  # sent on every request, whichever `fetch` is used


def blocked_by_cloudflare(response: Response) -> bool:
    """True for Cloudflare's "client signature banned" page (403 with ``error code: 1010``)."""
    return response.status == 403 and CLOUDFLARE_BLOCK_MARKER in response.body.lower()


def _explain(response: Response, detail: str) -> str:
    """Add the likely cause to a detail line; the pass/fail outcome is never affected."""
    if blocked_by_cloudflare(response):
        return (
            f"{detail} (Cloudflare error 1010: it rejected this client's User-Agent, not the app. "
            "Try --user-agent; see docs/setup/DEPLOYMENT.md, troubleshooting)"
        )
    return detail


def _wait_for_api(
    opts: Options, fetch: Fetch, report: Report, sleep: Callable[[float], None]
) -> bool:
    """Poll /health until it answers 200 (and reports the expected commit, if one is given)."""
    url = f"{opts.api_origin}/api/v1/health"
    budget = opts.deploy_timeout if opts.expect_commit else opts.cold_start_timeout
    deadline = time.monotonic() + budget
    last = "no response"
    while True:
        try:
            resp = fetch("GET", url, {"Accept": "application/json"}, opts.cold_start_timeout)
            body = resp.body.decode("utf-8", "replace")
            last = f"HTTP {resp.status}"
            if resp.status == 200:
                commit = _json_field(body, "commit")
                last = f"HTTP 200, commit {commit or 'none'}"
                if opts.expect_commit is None:
                    return report.check(
                        "api_health", '"status": "ok"' in body or '"status":"ok"' in body, last
                    )
                if commit and commit.startswith(opts.expect_commit.lower()):
                    return report.check("api_health_runs_expected_commit", True, last)
        except (urllib.error.URLError, TimeoutError, OSError) as error:
            last = f"{type(error).__name__}"
        if time.monotonic() >= deadline:
            name = "api_health_runs_expected_commit" if opts.expect_commit else "api_health"
            return report.check(name, False, f"gave up after {budget:.0f}s; last: {last}")
        print(f"  ... waiting for the API ({last})", flush=True)
        sleep(POLL_SECONDS)


def _json_field(body: str, name: str) -> str | None:
    match = re.search(rf'"{re.escape(name)}"\s*:\s*"([^"]*)"', body)
    return match.group(1) if match else None


def _with_user_agent(fetch: Fetch, user_agent: str) -> Fetch:
    """Wrap `fetch` so every request carries `user_agent`, whichever transport is used."""

    def send(method: str, url: str, headers: dict[str, str], timeout: float) -> Response:
        return fetch(method, url, {"User-Agent": user_agent, **headers}, timeout)

    return send


def run_checks(
    opts: Options, fetch: Fetch = http_fetch, sleep: Callable[[float], None] = time.sleep
) -> Report:
    report = Report()
    fetch = _with_user_agent(fetch, opts.user_agent)
    api, web = opts.api_origin, opts.web_origin
    t = opts.request_timeout
    print(f"Smoke test: API {api}  |  web {web}", flush=True)
    print(f"User-Agent: {opts.user_agent}", flush=True)

    print("API", flush=True)
    if not _wait_for_api(opts, fetch, report, sleep):
        return report  # nothing else can be judged while the API is down
    ready = fetch("GET", f"{api}/api/v1/ready", {"Accept": "application/json"}, t)
    report.check("api_ready", ready.status == 200, f"HTTP {ready.status}")
    missing = fetch("GET", f"{api}/api/v1/no-such-route", {"Accept": "application/json"}, t)
    report.check(
        "api_error_envelope",
        missing.status == 404 and b'"correlation_id"' in missing.body,
        f"HTTP {missing.status}",
    )
    anonymous = fetch("GET", f"{api}/api/v1/users/me", {"Accept": "application/json"}, t)
    report.check(
        "api_requires_authentication",
        anonymous.status == 401 and b'"UNAUTHENTICATED"' in anonymous.body,
        f"HTTP {anonymous.status} for /users/me without a token",
    )
    forged = fetch("GET", f"{api}/api/v1/users/me", {"Authorization": f"Bearer {INVALID_TOKEN}"}, t)
    report.check(
        "api_rejects_an_invalid_token",
        forged.status == 401 and b'"INVALID_TOKEN"' in forged.body,
        f"HTTP {forged.status} for /users/me with an invalid token",
    )

    print("CORS", flush=True)
    allowed = fetch("GET", f"{api}/api/v1/health", {"Origin": web}, t)
    report.check(
        "cors_allows_the_web_origin",
        allowed.headers.get("access-control-allow-origin") == web,
        f"Access-Control-Allow-Origin = {allowed.headers.get('access-control-allow-origin')!r}",
    )
    report.check(
        "cors_sends_no_credentials_header",
        "access-control-allow-credentials" not in allowed.headers,
        "header absent" if "access-control-allow-credentials" not in allowed.headers else "PRESENT",
    )
    report.check(
        "cors_varies_on_origin",
        "origin" in allowed.headers.get("vary", "").lower(),
        f"Vary = {allowed.headers.get('vary')!r}",
    )
    other = fetch("GET", f"{api}/api/v1/health", {"Origin": EVIL_ORIGIN}, t)
    report.check(
        "cors_withholds_header_from_other_origins",
        "access-control-allow-origin" not in other.headers,
        f"HTTP {other.status}, no Access-Control-Allow-Origin"
        if "access-control-allow-origin" not in other.headers
        else "Access-Control-Allow-Origin PRESENT",
    )
    preflight_headers = {
        "Origin": web,
        "Access-Control-Request-Method": "GET",
        "Access-Control-Request-Headers": "authorization",
    }
    pre = fetch("OPTIONS", f"{api}/api/v1/health", preflight_headers, t)
    report.check(
        "cors_preflight_allowed",
        pre.status == 204 and pre.headers.get("access-control-allow-origin") == web,
        f"HTTP {pre.status}",
    )
    bad = fetch("OPTIONS", f"{api}/api/v1/health", {**preflight_headers, "Origin": EVIL_ORIGIN}, t)
    report.check(
        "cors_preflight_rejected_for_other_origins",
        bad.status == 403 and "access-control-allow-origin" not in bad.headers,
        f"HTTP {bad.status}",
    )

    if not opts.check_web:
        return report
    print("Frontend", flush=True)
    root = fetch("GET", f"{web}/", {"Accept": "text/html"}, opts.cold_start_timeout)
    page = root.body.decode("utf-8", "replace")
    report.check(
        "web_root",
        root.status == 200 and 'id="root"' in page,
        _explain(root, f"HTTP {root.status}"),
    )
    deep = fetch("GET", f"{web}/status", {"Accept": "text/html", "Sec-Fetch-Mode": "navigate"}, t)
    report.check(
        "web_deep_link_serves_the_app",
        deep.status == 200 and b'id="root"' in deep.body,
        _explain(deep, f"HTTP {deep.status} for /status"),
    )
    report.check(
        "web_security_headers",
        root.headers.get("x-content-type-options") == "nosniff"
        and root.headers.get("x-frame-options") == "DENY",
        _explain(
            root,
            f"nosniff={root.headers.get('x-content-type-options')!r}, "
            f"x-frame-options={root.headers.get('x-frame-options')!r}",
        ),
    )
    policy = root.headers.get("content-security-policy", "")
    report.check(
        "web_content_security_policy",
        "default-src 'self'" in policy and api in policy,
        _explain(
            root,
            "policy present and allows the API"
            if "default-src 'self'" in policy and api in policy
            else f"missing, or does not allow {api}: {policy[:120]!r}",
        ),
    )
    scripts = re.findall(r'src="(/assets/[^"]+\.js)"', page)
    if not scripts:
        where = "index.html" if root.status == 200 else f"the page (it answered HTTP {root.status})"
        report.check(
            "web_bundle_points_at_the_api",
            False,
            _explain(root, f"no /assets/*.js script found in {where}"),
        )
    else:
        _check_bundle(report, fetch, web, api, scripts[0], t, sleep)
    return report


def _script(response: Response) -> bool:
    """A script that really is there: a single-page fallback answers a missing file with HTML."""
    return response.status == 200 and response.body.lstrip()[:1] != b"<"


def _check_bundle(
    report: Report,
    fetch: Fetch,
    web: str,
    api: str,
    entry: str,
    timeout: float,
    sleep: Callable[[float], None],
) -> None:
    """The deployed scripts were built for this API: the entry, or a chunk it loads."""
    for attempt in range(1, ASSET_ATTEMPTS + 1):
        bundle = fetch("GET", f"{web}{entry}", {}, timeout)
        if _script(bundle) or blocked_by_cloudflare(bundle) or attempt == ASSET_ATTEMPTS:
            break
        print(f"  ... waiting for {entry} to be served (HTTP {bundle.status})", flush=True)
        sleep(POLL_SECONDS)
    found: str | None = None
    if _script(bundle):
        if api.encode() in bundle.body:
            found = entry
        else:
            names = dict.fromkeys(re.findall(rb"assets/[A-Za-z0-9_.-]+\.js", bundle.body))
            for name in list(names)[:MAX_CHUNKS]:
                chunk = fetch("GET", f"{web}/{name.decode()}", {}, timeout)
                if _script(chunk) and api.encode() in chunk.body:
                    found = f"/{name.decode()}"
                    break
    missing = (
        f"{entry} and its chunks do NOT contain {api} (wrong VITE_API_BASE_URL at build time?)"
        if _script(bundle)
        else _explain(bundle, f"{entry} is not served (HTTP {bundle.status})")
    )
    report.check(
        "web_bundle_points_at_the_api",
        found is not None,
        missing if found is None else f"{found} contains the API origin",
    )


def _user_agent(value: str) -> str:
    cleaned = value.strip()
    if not cleaned or len(cleaned) > MAX_USER_AGENT_CHARS:
        raise argparse.ArgumentTypeError(f"must be 1 to {MAX_USER_AGENT_CHARS} characters")
    if any(ord(c) < 0x20 or ord(c) == 0x7F for c in cleaned):
        raise argparse.ArgumentTypeError("must not contain control characters (header injection)")
    return cleaned


def _origin(value: str) -> str:
    cleaned = value.rstrip("/")
    if not re.fullmatch(r"https?://[A-Za-z0-9.-]+(:\d{1,5})?", cleaned):
        raise argparse.ArgumentTypeError(f"{value!r} must be scheme://host[:port] with no path")
    return cleaned


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--api-origin", required=True, type=_origin)
    parser.add_argument("--web-origin", required=True, type=_origin)
    parser.add_argument("--expect-commit", help="Git commit the API must report (prefix allowed)")
    parser.add_argument("--cold-start-timeout", type=float, default=120.0)
    parser.add_argument("--deploy-timeout", type=float, default=600.0)
    parser.add_argument(
        "--api-only", action="store_true", help="skip the frontend checks (API stage of a deploy)"
    )
    parser.add_argument(
        "--user-agent",
        type=_user_agent,
        default=USER_AGENT,
        help="User-Agent sent on every request (default: %(default)s)",
    )
    args = parser.parse_args(argv)
    report = run_checks(
        Options(
            api_origin=args.api_origin,
            web_origin=args.web_origin,
            expect_commit=args.expect_commit,
            cold_start_timeout=args.cold_start_timeout,
            deploy_timeout=args.deploy_timeout,
            check_web=not args.api_only,
            user_agent=args.user_agent,
        )
    )
    failed = [name for name, passed, _ in report.results if not passed]
    print(f"\n{len(report.results) - len(failed)} passed, {len(failed)} failed", flush=True)
    return 0 if report.ok else 1


if __name__ == "__main__":
    sys.exit(main())
