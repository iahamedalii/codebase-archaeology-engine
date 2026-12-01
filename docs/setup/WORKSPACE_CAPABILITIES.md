# Builder workspace capabilities (verified 2026-11-30)

Answers audit addendum section 6 and kickoff task 2. Everything in the "Verified" table was observed by running a command in the builder's sandbox in this session (TE-001). Nothing is assumed.

## Verified available

| Capability | Observed |
|---|---|
| OS / hardware | Ubuntu 24.04.5 LTS, x86_64, 1 CPU, about 3.9 GiB RAM, about 10 GB free on `/` |
| Shell and command execution | Yes (running as root) |
| File creation and editing | Yes, under `/home/claude` (working area) and `/mnt/user-data/outputs` (delivery folder) |
| Git | git 2.43.0 present, no global identity configured. By decision D-019 the builder does not manage your repository; any Git data in the sandbox is scratch and never delivered |
| Python | 3.12.3; `python3 -m venv` works; `pip install flask pytest` into a venv succeeded (Flask 3.1.3, pytest 9.2.0) |
| Node | v22.23.5 with npm 10.9.9; npm registry reachable (`npm view vite version` returned 8.4.0). npm printed a warning about the prefix in `/home/claude/.npmrc` |
| Java | OpenJDK 21 present (not needed by the project itself) |
| Archive tools | `zip`, `unzip`, `tar`, `sha256sum`, `make`, `curl` present |
| Network (egress) | Allowlisted: PyPI, npm, github.com and codeload (public `git ls-remote` worked), apt mirrors. `api.github.com` answered 403 once and 200 once (intermittent, unauthenticated). `example.com` was unreachable |
| Delivery to the user | Writing and reading a probe file in `/mnt/user-data/outputs` worked within this session |
| apt | `apt-get update` works; a simulated install shows `redis-server` and `postgresql` are installable (simulated only - not installed) |

## Verified unavailable

| Capability | Observed | Consequence |
|---|---|---|
| Docker / Compose | `docker` not found | Compose files and Docker builds cannot be run by the builder (SI-17) |
| Neo4j | Not installed; the sandbox network allowlist does not include neo4j.com or container registries | Graph integration tests cannot be run by the builder; the user runs them (Phase 8) |
| `jq` | not found | Scripts use Python instead |
| Persistent GitHub access | No credentials; none should be pasted into chat | By decision D-019 none is needed: you own Git and GitHub (ADR-0002) |

## Not verified (do not assume)

- Whether files in `/home/claude` survive into a later session (the environment describes the file system as resetting between tasks).
- Whether the delivery folder keeps files across sessions.
- Whether long-running services (PostgreSQL/Redis from apt) will behave under the sandbox's resource limits.
- The user's local OS, Docker availability and installed tool versions (P-005).

## Practical alternative adopted

ADR-0002 (D-019): the builder delivers a complete project ZIP without `.git` and without secrets at the end of each phase, with a per-file manifest, a sidecar SHA-256 and a verification report; you own Git and GitHub, update your permanent folder, commit and push; at the start of each phase you give me the latest snapshot, which I verify with `scripts/snapshot.py`.
