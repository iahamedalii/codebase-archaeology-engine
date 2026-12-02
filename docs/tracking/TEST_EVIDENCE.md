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

## Not run
- Anything requiring Docker, Neo4j, real provider accounts or credentials: none exist yet.
- No tests exist for application behaviour because no application code exists.
