# Project conventions

## 1. Status vocabulary (tracking files)

A capability, task or requirement is "done" only at `VERIFIED` or above. Scaffolding and unverified code never count as done.

| Status | Meaning |
|---|---|
| `NOT STARTED` | No work yet. |
| `IN PROGRESS` | Being worked on in the current phase. |
| `SCAFFOLD` | A file, interface, endpoint or placeholder exists but does not meet its acceptance criteria. |
| `IMPLEMENTED` | Code or document complete, **not yet verified** by a test or command with recorded evidence. |
| `VERIFIED` | Verified by tests/commands that were actually run; evidence ID recorded in `tracking/TEST_EVIDENCE.md`. |
| `USER-VERIFIED` | The user ran the verification steps and confirmed the result. |
| `APPROVED` | Phase level only: the user explicitly approved the phase. |
| `BLOCKED` | Cannot proceed; the blocker is named (a user action, a decision, an environment limit). |
| `DEFERRED` | Deliberately moved to a later phase, with a reference to the decision. |
| `N/A` | Not applicable, with a reason. |

## 2. Identifiers

| Prefix | Meaning | Lives in |
|---|---|---|
| `P<n>-T<nn>` | Task in phase n | `tracking/ROADMAP_TRACKER.md` |
| `FR-nn`, `NFR-nn` | PRD requirements (never renumbered) | `tracking/REQUIREMENTS_TRACEABILITY.md` |
| `AC-nn` | PRD product-level acceptance criterion (numbered as in PRD section 12) | same |
| `AE-nn`, `AI-nn`, `SR-nn`, `EV-nn` | Analysis-engine, AI, search, evolution capabilities | `tracking/CAPABILITY_COVERAGE.md` |
| `SI-nn` | Specification issue (conflict, gap, risk) | `tracking/SPEC_ISSUES_REGISTER.md` |
| `D-nnn` | Decision the user has made | `DECISION_LOG.md` |
| `P-nnn` | Decision pending from the user | `DECISION_LOG.md` |
| `ADR-nnnn` | Architecture decision record | `adr/` |
| `AM-nn` | Specification amendment (a decision mapped onto spec sections) | `tracking/SPEC_AMENDMENTS.md` |
| `KI-nn` | Known issue | `tracking/KNOWN_ISSUES.md` |
| `TE-nnn` | Test/verification evidence entry | `tracking/TEST_EVIDENCE.md` |

## 3. Decisions and ADRs

- Delegated decisions (Document 08 section 10) are recorded in an ADR with status `Accepted (delegated)`.
- Approval-required decisions are `Proposed` until the user approves; the approval is then recorded in `DECISION_LOG.md` and the ADR is set to `Accepted`.
- A conflict or gap found in the specification gets an `SI-nn` entry first. It becomes an ADR when a decision is made.
- ADRs are numbered sequentially and never edited after acceptance except for status; supersede with a new ADR.

## 4. Evidence rules

- A test or check is recorded in `TEST_EVIDENCE.md` with: date, exact command, environment, result, and what was not covered.
- If something could not be run (service, credential, tool unavailable), it is recorded as **not run**, with the reason and the exact steps the user can follow.
- Never reduce, skip or disable a test to make a phase pass.

## 5. Git and delivery conventions (D-019)

- **The user owns the repository and every Git operation:** initialising, identity, commits, branches, tags, remotes, pushes and history. The builder never creates remotes, never pushes, never rewrites history, never configures or changes a Git identity and never needs GitHub credentials.
- **Delivery:** at the end of every phase the builder delivers one complete project ZIP built with `python scripts/snapshot.py make`. It excludes `.git`, secrets (`.env*` except `.env.example`, keys, credentials), caches, `node_modules`, virtual environments and other ZIPs, and contains `SNAPSHOT_MANIFEST.sha256`. A sidecar SHA-256 and a verification report accompany it outside the ZIP.
- **Resume:** the user provides the latest project snapshot (built the same way) at the start of each phase. The builder runs `python scripts/snapshot.py verify` and reports whether it is identical to the last delivery or exactly which files differ. The user's edits are authoritative.
- **Removed files:** each phase report lists files removed since the previous snapshot (`python scripts/snapshot.py changes OLD_MANIFEST`), so the user can delete them locally.
- **Suggested, not enforced:** Conventional Commits with the phase as scope (`feat(p5): claim jobs with a state-version guard`, `docs(p0): ...`, `test(p7): ...`), one logical change per commit, and a tag `phase-<n>-approved` after approval. Each phase report proposes messages; the user decides what to commit and whether to credit AI assistance.
- **Never in the repository:** secrets, repository checkouts, generated archives.

## 6. Tasks and issues

The source of truth for tracking is `docs/tracking/`, because it travels with the archive and is readable by any future session. GitHub Issues may mirror tasks; templates are in `.github/ISSUE_TEMPLATE/`. If an Issue and the tracker disagree, the tracker wins until reconciled.

## 7. Definition of done (every phase)

Summarised from Document 06 section 18: scope delivered with no feature creep; structure follows the architecture; tests written and run where possible with output recorded; concise user verification steps; `.env.example`/README/ADRs/status updated; security, privacy and resource considerations assessed; defects and unverified items listed; no false success claims; **explicit user approval before the next phase**.

## 8. Phase report

Every phase ends with a report in the Document 08 section 11 format, stored in `tracking/phase-reports/PHASE_<n>_REPORT.md`. It also lists files removed since the previous snapshot and proposes commit messages.

## 9. Secrets

Secret values never enter the repository, documents, logs, screenshots or chat. `.env.example` contains variable names and placeholder values only. `scripts/verify_phase0.py` scans for common secret formats.
