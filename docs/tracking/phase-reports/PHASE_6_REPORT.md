# Phase 6 report: repository acquisition

**Status: APPROVED 2026-12-24 (D-059)** after your verification (TE-052). At delivery no automated test had been run by the builder (TE-051).

## 1. What was built
- Submit a public repository by address, or pick one from a connected GitHub account; choose default branch, branch, tag or commit.
- GitHub App connection for personal accounts, with installation ownership checked against GitHub (ADR-0016).
- The acquisition job: resolve, bare fetch, inventory with reasons, store, delete the copy (ADR-0017). Limits, cancel, cleanup and sweeper.
- Cooldown for repeatedly failing repositories.
- Pages: Repositories, one run (status, coverage, files, delete), GitHub return pages, What is stored.
- API: `/github/*` (6 operations), `/analyses/{id}/files`; new submission body; OpenAPI 0.3.0.
- Migration `0004` (two tables, four columns).

## 2. Files
Run `python scripts/snapshot.py changes <Phase 5 SNAPSHOT_MANIFEST.sha256>` for the exact list. No file was removed. No new dependency. `ENGINE_VERSION` is `0.6.0`.

## 3. Roadmap gate (Doc 06 s9)
| Criterion | State |
|---|---|
| Controlled public, private and invalid repositories | Local fixtures only; **real GitHub not run** |
| Commit resolution recorded | Smoke run; tests written, not run |
| Exclusions and cleanup verified | Smoke run; tests written, not run |
| Repository code not executed | By construction: no checkout, no hooks; not independently audited |

## 4. Defects found in Phase 5 and fixed
KI-35 (slow exit), KI-37 (cooldown missing), KI-42 (CORS allowed only GET). KI-36 (Windows Ctrl+C) is addressed but not verified.

## 5. Deviations and limitations
No checkout (AM-13). Organisation accounts unsupported. A run is acquisition only; production submission is refused in code. KI-38 to KI-43. The 512 MB measurement and hosting decision are open.

## 6. Concepts worth a look
- **Why the installation id is ignored:** `application/connections.py`, `complete`.
- **Why no checkout:** `integrations/git_client.py`, module docstring.
- **Fencing:** `record_inventory` renews the lease in the same transaction that writes, so a stale worker writes nothing.
- **Cooperative cancel around a subprocess:** `JobContext.poll` and `GitClient._wait`.

## 7. Your actions
Follow `setup/PHASE_6_VERIFICATION.md`, then approve or report failures.
