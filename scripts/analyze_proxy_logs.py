#!/usr/bin/env python3
"""Analyse probe runs against exported API logs: what is, and is not, established. Stdlib only.

  python scripts/analyze_proxy_logs.py --logs render-logs.txt \\
      --run probe-home.json=198.51.100.23 --run probe-mobile.json=192.0.2.77

``--run <manifest>=<public IP of the network the probe ran from>``; give one per network.
The logs are Render's exported log lines (JSON objects, optionally prefixed by Render's own text).

This tool is deliberately conservative (ADR-0011). It never recommends a trusted-proxy count from a
single experiment. It reports a *candidate* only when ALL of these hold:
  * at least 2 runs from 2 different client IPs;
  * at least 3 "clean" requests per run, each logged;
  * the client IP sits at the same position from the right of X-Forwarded-For in every one of them;
  * when forged X-Forwarded-For values were sent, the real client IP is still at that same position
    (forged values did not displace it).
Even then, a candidate is evidence to weigh against the provider's documentation, not a setting.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path

MIN_RUNS = 2
MIN_CLEAN_SAMPLES = 3
INFO_HEADERS = ("fwd_x_real_ip", "fwd_forwarded", "fwd_cf_connecting_ip", "fwd_true_client_ip")


def parse_log_records(text: str) -> dict[str, dict[str, object]]:
    """Map correlation_id -> access-log record, for probe requests only."""
    records: dict[str, dict[str, object]] = {}
    for line in text.splitlines():
        start = line.find("{")
        if start == -1:
            continue
        try:
            record = json.loads(line[start:])
        except json.JSONDecodeError:
            continue
        cid = record.get("correlation_id")
        if (
            isinstance(cid, str)
            and cid.startswith("probe-")
            and record.get("logger") == "app.access"
        ):
            records[cid] = record
    return records


def xff_chain(record: dict[str, object]) -> list[str]:
    raw = record.get("fwd_x_forwarded_for")
    return [part.strip() for part in raw.split(",") if part.strip()] if isinstance(raw, str) else []


def position_from_right(chain: list[str], client_ip: str) -> int | None:
    """1 = last (rightmost) entry. None when the client IP is not in the chain."""
    for index, value in enumerate(reversed(chain), start=1):
        if value == client_ip:
            return index
    return None


@dataclass
class RunResult:
    run_id: str
    client_ip: str
    clean_logged: int
    clean_positions: list[int | None]
    forged_positions: list[int | None]
    forged_values_kept: bool | None  # did forged XFF entries reach the app unchanged?
    echoed_headers: list[str]  # headers whose forged value was passed through unchanged
    missing: list[str]  # probe requests not found in the logs


def analyse_run(
    manifest: dict[str, object], client_ip: str, records: dict[str, dict[str, object]]
) -> RunResult:
    forged = manifest.get("forged")
    requests = manifest.get("requests")
    if not isinstance(forged, dict) or not isinstance(requests, list):
        raise ValueError("not a probe manifest: expected 'forged' and 'requests'")
    clean: list[int | None] = []
    forged_pos: list[int | None] = []
    kept: list[bool] = []
    echoed: set[str] = set()
    missing: list[str] = []
    for entry in requests:
        scenario, cid = str(entry["scenario"]), str(entry["correlation_id"])
        record = records.get(cid)
        if record is None:
            missing.append(cid)
            continue
        chain = xff_chain(record)
        if scenario == "clean":
            clean.append(position_from_right(chain, client_ip))
        elif scenario in ("xff1", "xff2"):
            forged_pos.append(position_from_right(chain, client_ip))
            kept.append(all(value in chain for value in forged[scenario]))
        else:
            header = {
                "realip": "fwd_x_real_ip",
                "forwarded": "fwd_forwarded",
                "cfip": "fwd_cf_connecting_ip",
                "trueclient": "fwd_true_client_ip",
            }.get(scenario)
            value = record.get(header) if header else None
            if isinstance(value, str) and any(f in value for f in forged.get(scenario, [])):
                echoed.add(header or scenario)
    return RunResult(
        run_id=str(manifest.get("run_id", "?")),
        client_ip=client_ip,
        clean_logged=len(clean),
        clean_positions=clean,
        forged_positions=forged_pos,
        forged_values_kept=(all(kept) if kept else None),
        echoed_headers=sorted(echoed),
        missing=missing,
    )


def verdict(results: list[RunResult]) -> tuple[int | None, list[str]]:
    """(candidate trusted-proxy count or None, the reasons it is not established / what held)."""
    reasons: list[str] = []
    if len(results) < MIN_RUNS or len({r.client_ip for r in results}) < MIN_RUNS:
        reasons.append(f"need at least {MIN_RUNS} runs from {MIN_RUNS} different client IPs")
    for r in results:
        if r.missing:
            reasons.append(
                f"run {r.run_id}: {len(r.missing)} probe request(s) not found in the logs"
            )
        if r.clean_logged < MIN_CLEAN_SAMPLES:
            reasons.append(f"run {r.run_id}: only {r.clean_logged} clean sample(s) logged")
    positions = {p for r in results for p in r.clean_positions}
    if None in positions:
        reasons.append("the client IP was absent from X-Forwarded-For in some clean requests")
    elif len(positions) > 1:
        reasons.append(f"the client IP's position varied between samples: {sorted(positions)}")
    elif not positions:
        reasons.append("no clean samples to judge")
    candidate = next(iter(positions)) if len(positions) == 1 and None not in positions else None
    for r in results:
        bad = [p for p in r.forged_positions if p != candidate]
        if candidate is not None and bad:
            reasons.append(f"run {r.run_id}: forged X-Forwarded-For entries moved the client IP")
    return (candidate if not reasons else None), reasons


def render_report(results: list[RunResult]) -> tuple[str, int | None]:
    lines: list[str] = []
    for r in results:
        echoed = r.echoed_headers or "none"
        lines += [
            f"Run {r.run_id} (client IP {r.client_ip})",
            f"  clean samples logged: {r.clean_logged}",
            f"  client IP, position from right of X-Forwarded-For (clean): {r.clean_positions}",
            f"  client IP, position from right (forged XFF sent): {r.forged_positions}",
            f"  forged XFF entries reached the app unchanged: {r.forged_values_kept}",
            f"  other headers that passed a forged value through (client-controllable): {echoed}",
        ]
        if r.missing:
            shown = ", ".join(r.missing[:5]) + (" ..." if len(r.missing) > 5 else "")
            lines.append(f"  NOT FOUND in logs: {shown}")
    candidate, reasons = verdict(results)
    lines.append("")
    if candidate is None:
        lines.append("RESULT: NOT ESTABLISHED. Keep CAE_TRUSTED_PROXY_COUNT=0.")
        lines.extend(f"  - {reason}" for reason in reasons)
    else:
        lines += [
            f"RESULT: candidate trusted-proxy count = {candidate} "
            f"(the client IP is entry {candidate} from the right).",
            "  This is evidence, not a setting. Compare it with the provider's documented",
            "  behaviour, record the decision in ADR-0011, and only then change",
            "  CAE_TRUSTED_PROXY_COUNT.",
        ]
    return "\n".join(lines), candidate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description=__doc__, formatter_class=argparse.RawTextHelpFormatter
    )
    parser.add_argument("--logs", required=True, type=Path)
    parser.add_argument("--run", action="append", required=True, metavar="MANIFEST=CLIENT_IP")
    args = parser.parse_args(argv)
    records = parse_log_records(args.logs.read_text(encoding="utf-8", errors="replace"))
    results: list[RunResult] = []
    for spec in args.run:
        path, _, client_ip = spec.rpartition("=")
        if not path or not client_ip:
            parser.error(f"--run must look like manifest.json=203.0.113.5, got {spec!r}")
        manifest = json.loads(Path(path).read_text(encoding="utf-8"))
        results.append(analyse_run(manifest, client_ip, records))
    report, candidate = render_report(results)
    print(report)
    return 0 if candidate is not None else 2


if __name__ == "__main__":
    sys.exit(main())
