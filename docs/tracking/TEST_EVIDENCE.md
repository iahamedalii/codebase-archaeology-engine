# Test and verification evidence

Rules: `../CONVENTIONS.md` section 4. Only commands that were actually run are listed. Phase 0 has no application code, so there are no unit or integration tests yet; the checks below cover the documentation, tracking and governance baseline.

## TE-001 - Builder workspace capability probe
- **Date/environment:** 2026-11-30, builder sandbox (Ubuntu 24.04.5, x86_64, root).
- **Commands (summary):** listing `/mnt/project`; `sha256sum` of the ten project files; version checks for git, python3, pip, node, npm, docker, redis-server, redis-cli, psql, neo4j, java, zip, unzip, tar, curl, jq, make; `nproc`, `free -h`, `df -h`; `curl` status checks against PyPI, the npm registry, github.com, api.github.com, example.com; `git ls-remote https://github.com/tree-sitter/tree-sitter HEAD`; a throwaway venv with `pip install flask pytest`; `npm view vite version`; `apt-get update` then `apt-get install -s redis-server postgresql`; write/read/delete of a probe file in `/mnt/user-data/outputs`.
- **Result:** see `../setup/WORKSPACE_CAPABILITIES.md`. Docker, Neo4j, psql, redis-server and jq were not found. apt install was simulated only. `api.github.com` was intermittent (403 then 200).
- **Not covered:** cross-session persistence; actual installation of PostgreSQL or Redis; the user's local environment.

## TE-002 - Phase 0 verification script, first run (before the first commit)
- **Command:** `python3 scripts/verify_phase0.py`
- **Result:** 13 passed, 0 failed, 1 warning (no `.git` directory yet, so history was not checked). Checks: spec baseline matches manifest (9 files); no unlisted spec files; 9 spec documents; 27 required files exist; relative Markdown links resolve; no secret-like strings; traceability covers all 35 PRD FR/NFR ids; covers all 22 PRD acceptance criteria; tracker phases 0..14 match Document 06; every referenced SI-nn is defined (20); `.gitignore` and `.gitattributes` protections present; no application code present.
- **Not covered:** the content quality of the documents (needs your review); that the PRD-to-phase mapping is the mapping you intend.

## TE-003 - Negative tests: the script fails when it should
- **Method:** copy of the repository in `/tmp`, one deliberate defect at a time, `python3 scripts/verify_phase0.py`, then restore.
- **Results (all as expected, exit code 1 each time):** altering a spec file -> manifest mismatch; planting a fake GitHub-token-shaped string -> secret check fails; deleting FR-07 from the matrix -> "missing FR-07"; adding `backend/app.py` -> scope guard fails; adding a link to a missing file -> link check fails. The restored copy passed again (13 passed, exit 0).
- **Not covered:** secret formats other than those in the script's pattern list.

## TE-004 - Archive and clean-extraction check, revision 0 archive (superseded by TE-007)
- **Date:** 2026-11-30. **Status:** obsolete. **Procedure:** ZIP including `.git`; SHA-256; extract to an empty directory; `git fsck`; `git status --porcelain`; `git log --oneline`; `python3 scripts/verify_phase0.py`; compare the nine spec files with the originals.
- **Result:** the extraction passed (14 passed, 0 failed, 0 warnings; `git fsck` clean; nine spec files identical to the originals). That archive's `.git/config` carried Claude's identity (see TE-005); it has been removed from outputs and replaced by the revision 1 archive.
- **Not covered:** the attribution problem was not noticed by this check.

## TE-005 - Git attribution audit (read-only) - historical, superseded
- **Date:** 2026-12-01. **Status:** no longer applicable; kept as evidence. The user decided to own all Git operations and start a fresh history (D-019, D-020).
- **Result at the time:** four commits, every author and committer `Claude (AI builder) <noreply@anthropic.com>`; no remote; no tags, trailers or signatures; the first archive's local `.git/config` carried Claude's identity.

## TE-006 - Attribution-correction dry run - historical, superseded
- **Date:** 2026-12-01. **Status:** not needed after D-019 and D-020; the procedure was never applied to any repository of yours.
- **Result at the time:** on scratch copies with a fake identity the procedure kept commit count, file contents and messages and replaced author and committer; it never opened an editor and refused on a dirty working tree.

## TE-007 - Revision 1 archive check (with `.git`) - obsolete
- **Status:** that archive (which contained `.git` history authored as Claude) is obsolete and was removed from the delivery folder. Its replacement is verified in TE-010.

## TE-008 - Phase 0 verification script, run on the consolidated tree
- **Command:** `python3 scripts/verify_phase0.py` (run on a copy of the project without `.git`, i.e. as in the delivery ZIP).
- **Result:** 20 passed, 0 failed, 0 warnings. Checks: spec baseline matches the manifest (9 files, none unlisted); required files; relative links; no secret-like strings; all 35 PRD FR/NFR ids and 22 acceptance criteria in the traceability matrix; tracker phases 0..14 match Document 06; all SI references defined (20); ignore rules; scope guard (no application code); every ADR declares a status; decision ids unique; every referenced D-, P-, AM-, ADR- and TE- identifier defined (9 amendments). The only non-check line is an INFO that no `.git` exists, which is expected in a delivery ZIP.
- **Not covered:** document content quality; whether the ADR-0005 comparison reproduces your policy exactly (needs your review).

## TE-009 - Snapshot tooling tests (`scripts/snapshot.py`)
- **Date:** 2026-12-01. **Method:** scratch copy of the project in `/tmp` with deliberately planted files, then `make`, extraction and `verify`.
- **Results:** `make` built a ZIP plus a `.sha256` sidecar; the ZIP contained the manifest and no `.git`, `.env`, `.env.local`, `node_modules`, `.venv`, `.pem`, `.pyc` or other `.zip` files, and did contain `.env.example`; `zipfile.testzip()` reported no errors. `verify` on a clean extraction passed. After modifying `README.md`, deleting `AGENTS.md`, adding `newfile.txt` and adding a `.env`, `verify` reported exactly MODIFIED `README.md`, MISSING `AGENTS.md`, EXTRA `newfile.txt`, ignored the `.env`, and exited non-zero. Converting `README.md` to CRLF line endings still verified (PASS). `changes` listed Added, Modified and Removed correctly. With a GitHub-token-shaped string planted in the project, `make` refused and created no ZIP.
- **Not covered:** execution on Windows (Python is not yet confirmed on your machine); very large trees.

## TE-010 - Phase 0 ZIP (before approval): build, extraction and verification - superseded by TE-012
- **Procedure (run at delivery):** `python3 scripts/snapshot.py make` writes the ZIP and its `.sha256`; confirm no `.git` entries; extract into an empty directory; `python3 scripts/snapshot.py verify`; `python3 scripts/verify_phase0.py`; compare the nine spec files with the originals in Project Knowledge; compare file counts.
- **Result (2026-12-01):** the ZIP `codebase-archaeology-engine_phase0_final.zip` passed every check (sidecar hash OK, no errors, no `.git`, manifest match on extraction, 20 passed / 0 failed / 0 warnings, nine spec files identical to the originals). It has been replaced by the approved ZIP (TE-012).

## TE-011 - Phase 0 verification script, run after recording the approvals
- **Command:** `python3 scripts/verify_phase0.py` (on a copy of the project without `.git`).
- **Result:** 20 passed, 0 failed, 0 warnings. New content checked by the existing cross-reference checks: 25 decisions with unique ids, every referenced D-, P-, AM-, ADR- and TE- identifier defined, every ADR has a status.
- **Not covered:** document content quality.

## TE-012 - Approved Phase 0 ZIP: build, extraction and verification
- **Procedure (run at delivery):** `python3 scripts/snapshot.py make`; confirm no `.git` entries; extract into an empty directory; `python3 scripts/snapshot.py verify`; `python3 scripts/verify_phase0.py`; compare the nine spec files with the originals; list files changed since the previous ZIP with `python3 scripts/snapshot.py changes`.
- **Result:** reported in `PHASE_0_DELIVERY_VERIFICATION.md` and `PHASE_0_APPROVAL_UPDATE.md` next to the ZIP, because a ZIP cannot contain its own hash or the result of checking itself.

## Phase 1 (2026-12-03). Sandbox: Linux, Python 3.12.3, Node 22.23.5. No Docker, no browser, no Windows.

## TE-013 - Phase 1 start: snapshot reconstruction and Phase 0 baseline
- **Commands:** `sha256sum codebase-archaeology-engine_snapshot_20261203.zip`; `python3 scripts/snapshot.py verify`; `python3 scripts/verify_phase0.py`.
- **Result:** ZIP SHA-256 `03f91053eaa8ee779a20285d6ca26df7d331d58c390ee49e0b1fd10e6dc7c61e` matches your value; snapshot ID (SHA-256 of the manifest) `310f65ad91815e66cdb630224a3a6e878bc006c0d1f092e4d4cb719b1bd55fe3` matches; `snapshot.py verify` PASS with 44 files; `verify_phase0.py` 20 passed, 0 failed, 0 warnings, plus the expected "no .git" info line. Your README correction is present (the text `(approved, D-005)` is absent).
- **Not covered:** the approved Phase 0 ZIP was not supplied, so the exact set of differing files could not be listed with `snapshot.py changes`. Evidence that only README changed is indirect (same 44-file count, all checks pass).

## TE-014 - Backend checks
- **Commands (in `backend/`):** `python -m ruff check .`; `python -m ruff format --check .`; `python -m mypy`; `python -m pytest`.
- **Result:** ruff `All checks passed!`; `22 files already formatted`; mypy strict `Success: no issues found in 22 source files`; pytest **31 passed**. Tests cover settings (defaults, overrides, invalid values, immutability), health vs readiness (including a raising check that must not leak its message), the error envelope for 404/405/413/500 and `ApiError`, correlation-ID acceptance and replacement, JSON and console logging (no query string or Authorization header logged; traceback only in logs), OpenAPI route parity, and import-boundary rules.
- **Not covered:** Python 3.13 and Windows (CI matrix covers them once pushed).

## TE-015 - Frontend checks
- **Commands (in `frontend/`):** `npm run typecheck`; `npm run lint`; `npm run format:check`; `npm test`; `npm run build`; `npm audit`.
- **Result:** tsc clean; ESLint exit 0 (typescript-eslint strict-type-checked, jsx-a11y, react-hooks); Prettier clean; Vitest **4 files, 22 tests passed** (API client success/envelope/gateway/network/timeout/abort/invalid body/503 handling; operations vs OpenAPI contract; status page ok/failing check/error with correlation ID/unreachable API/re-check; routing, landmarks, skip link, not-found); Vite production build succeeded (JS 351.6 kB, CSS 8.9 kB); `npm audit` 0 vulnerabilities (all and production-only). Built CSS contains no default Tailwind palette classes (0 matches for `color-blue`, `color-red-`, `shadow-lg`).
- **Not covered:** real browser rendering, visual design, screen-reader behaviour, keyboard navigation beyond DOM-level assertions.

## TE-016 - Clean-copy install and full check
- **Procedure:** copy the project without `node_modules`, `.venv`, `dist` and caches into an empty directory; `python3 scripts/dev.py setup`; `python3 scripts/dev.py check`.
- **Result:** setup exit 0 (venv, `pip install -r backend/requirements-dev.txt`, `npm ci`); check exit 0 ending `All checks passed.` (31 backend tests, 22 frontend tests, build).
- **Not covered:** Windows; this is the Linux equivalent of the gate.

## TE-017 - Runtime smoke (sandbox)
- **Commands:** Flask dev server and Vite dev server started together; `curl` through the Vite proxy; gunicorn run with `CAE_ENV=production`; Vite alone with the API stopped.
- **Result:** `/api/v1/health` through `http://127.0.0.1:5173` returned 200 with the expected JSON; `/` and `/status` return 200 (SPA fallback); `/api/v1/ready` 200 `{"status":"ready","checks":{}}` under gunicorn with one JSON access-log object per request including `correlation_id`; unknown path returned the error envelope; with the API stopped the Vite proxy returned an empty 502, which the client maps to `API_UNAVAILABLE`.
- **Not covered:** a browser loading the pages.

## TE-018 - Docker build and run: NOT RUN
- No Docker in the sandbox. `backend/Dockerfile` and `compose.yaml` are unverified. Steps for you: `docs/setup/PHASE_1_VERIFICATION.md` step 5. The CI job `api-image` repeats the check on Linux after you push.

## TE-019 - GitHub Actions workflow
- **Run:** YAML parse and `actionlint` on `.github/workflows/ci.yml`: no findings.
- **NOT RUN:** execution on GitHub (needs your push). Action versions and runner labels were verified from the actions' repositories (see `setup/PROVIDER_CHECKLIST.md`).

## TE-020 - Documentation verifier after the governed change (D-028)
- **Command:** `python3 scripts/verify_phase0.py` in the working tree (with `node_modules`, `.venv`, `dist` present) and in the clean copy.
- **Result:** 20 passed, 0 failed, 0 warnings. Before the change the verifier failed on a tree with installed dependencies (it scanned `node_modules`, reporting broken links and a token-like test string inside a third-party package) and its scope guard forbade all application code. See D-028 for exactly what changed.

## Not run
- Anything requiring Docker, Neo4j, real provider accounts or credentials: none exist yet.
- Windows execution, Docker, GitHub Actions and real-browser checks for Phase 1: see TE-018, TE-019 and `setup/PHASE_1_VERIFICATION.md`.
