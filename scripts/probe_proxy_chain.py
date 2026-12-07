#!/usr/bin/env python3
"""Send labelled requests with forged forwarding headers (proxy-chain procedure). Stdlib only.

  python scripts/probe_proxy_chain.py --api-origin https://cae-api.onrender.com \\
      --out probe-home.json

Part of the controlled procedure in docs/setup/DEPLOYMENT.md section 8 (ADR-0011). Before running:
set CAE_LOG_FORWARDED_HEADERS=true on the API so each request logs its raw forwarding headers.
Afterwards export the API logs and run scripts/analyze_proxy_logs.py. Nothing here changes any
server setting, and the forged values are TEST-NET-3 documentation addresses (203.0.113.0/24).

Each request carries a unique X-Correlation-ID ("probe-<run>-<scenario>-<n>") so it can be found in
the log. The output file lists every request; keep it, the analyzer needs it.
"""

import argparse
import json
import secrets
import sys
import urllib.error
import urllib.request

# scenario name -> forged request headers. "clean" sends none, so the log shows only what the
# platform itself adds.
SCENARIOS: dict[str, dict[str, str]] = {
    "clean": {},
    "xff1": {"X-Forwarded-For": "203.0.113.10"},
    "xff2": {"X-Forwarded-For": "203.0.113.10, 203.0.113.20"},
    "realip": {"X-Real-IP": "203.0.113.30"},
    "forwarded": {"Forwarded": "for=203.0.113.40"},
    "cfip": {"CF-Connecting-IP": "203.0.113.50"},
    "trueclient": {"True-Client-IP": "203.0.113.60"},
}
FORGED_VALUES = {
    "xff1": ["203.0.113.10"],
    "xff2": ["203.0.113.10", "203.0.113.20"],
    "realip": ["203.0.113.30"],
    "forwarded": ["203.0.113.40"],
    "cfip": ["203.0.113.50"],
    "trueclient": ["203.0.113.60"],
}


def send(url: str, headers: dict[str, str], timeout: float) -> int:
    request = urllib.request.Request(url, headers=headers)  # noqa: S310
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:  # noqa: S310
            return int(response.status)
    except urllib.error.HTTPError as error:
        return int(error.code)


def run(api_origin: str, repeat: int, run_id: str, timeout: float) -> dict[str, object]:
    entries: list[dict[str, object]] = []
    for scenario, forged in SCENARIOS.items():
        for n in range(1, repeat + 1):
            cid = f"probe-{run_id}-{scenario}-{n}"
            status = send(
                f"{api_origin}/api/v1/health", {**forged, "X-Correlation-ID": cid}, timeout
            )
            entries.append({"scenario": scenario, "correlation_id": cid, "http_status": status})
            print(f"  {scenario:<10} {cid:<34} HTTP {status}", flush=True)
    return {
        "run_id": run_id,
        "api_origin": api_origin,
        "forged": FORGED_VALUES,
        "requests": entries,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--api-origin", required=True)
    parser.add_argument("--out", required=True, help="where to write the run manifest (JSON)")
    parser.add_argument("--repeat", type=int, default=3, help="requests per scenario (default 3)")
    parser.add_argument("--run-id", default=secrets.token_hex(3))
    parser.add_argument("--timeout", type=float, default=90.0)
    args = parser.parse_args(argv)
    if args.repeat < 1:
        parser.error("--repeat must be at least 1")
    print(f"Probe run {args.run_id} against {args.api_origin}", flush=True)
    manifest = run(args.api_origin.rstrip("/"), args.repeat, args.run_id, args.timeout)
    with open(args.out, "w", encoding="utf-8") as handle:
        json.dump(manifest, handle, indent=2)
    print(
        f"\nWrote {args.out}. Note the public IP of THIS network; the analyzer needs it.",
        flush=True,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
