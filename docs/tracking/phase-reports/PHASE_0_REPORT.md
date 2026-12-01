# Phase 0 report - Repository and decision baseline (consolidated 2026-12-01)

Format: Document 08 section 11. This version replaces the earlier ones; nothing from Phase 0 was redone.

## Phase and status
- **Phase 0 - Repository and decision baseline. Status: complete on the builder's side, ready for your approval.** The gate is not passed until you approve explicitly. No application code exists. Phase 1 has not been started.

## What this consolidation changed
| Item | Result |
|---|---|
| ADR-0001 | **Approved** (D-018). Status set to Accepted. |
| ADR-0002 | **Rewritten** for your new workflow (D-019): you own Git and GitHub; the builder delivers a complete ZIP without `.git` or secrets each phase; you provide the latest snapshot at each phase start. Wording is mine and unreviewed by you (P-018). |
| P-014 (attribution correction) | **Closed as obsolete** (D-020): you will start a fresh local history under your identity, so there is no history to correct. D-009 is marked superseded. The seven sandbox commits authored as Claude are scratch and not delivered. |
| P-015 (anonymous access) | **Closed** (D-021): registration required; no anonymous full analysis and no metadata-only preview; a landing page or a demo using pre-analyzed data may be considered later. |
| P-016 (quota policy) | **Open, not finalized.** ADR-0005 now compares the earlier draft with your policy; see below. |
| Specification amendments | AM-03 updated; **AM-09** added (delivery workflow). |
| SI register | SI-02 resolved (ADR-0001), SI-07 decided except accounting details, SI-18 resolved (ADR-0002); SI-01 remains open (P-017). 12 of 20 issues are decided, resolved or narrowed; the rest are open or deferred, each documented. |
| Tooling | `scripts/snapshot.py` (make, verify, changes) supports the workflow; `scripts/verify_phase0.py` no longer expects `.git`. |
| Other documents | Conventions, `AGENTS.md`, status file, environment plan, workspace capabilities, provider checklist, README, tracker, traceability, decision log updated. |

## ADR-0005 versus your proposed quota policy
Your policy is mostly consistent with the draft. Consistent: rolling 24-hour window, two per user (configurable), reopening free, explicit re-analysis charged, deletion never refunds, platform failures refunded, duplicates not charged, configurable.

Differences, not silently resolved (full clauses in ADR-0005 sections C-E):
1. **Cancellation:** the earlier draft refunded only if cancelled before a worker claimed the run. You want "substantive processing began". Options C1 (as drafted) and C2 (boundary at the start of the `parsing` stage; recommended).
2. **Non-platform failures:** the draft refunded repository/access failures after claim and charged resource-limit failures after acquisition began. Your policy only covers infrastructure failures. Options F1 (as drafted), F2 (same `parsing` boundary; recommended), F3 (charge all).
3. **Abuse handling:** the draft had none. Clauses 13-17 are new proposals (rate limits, a cap on user-caused refunds, concurrency caps, cooldown on repeated permanent failures, account protection).
4. **Not in your policy, please confirm:** automatic retries free; a degraded graph still charges; retry offered only for platform-failed runs; concurrency limits; separate AI metering.

## Implementation
- **Files changed or added in this consolidation:** ADR-0001 (status), ADR-0002 (rewritten), ADR-0005 (rewritten); `DECISION_LOG.md`; `SPEC_AMENDMENTS.md`; `SPEC_ISSUES_REGISTER.md`; `REQUIREMENTS_TRACEABILITY.md`; `ROADMAP_TRACKER.md`; `CONVENTIONS.md`; `AGENTS.md`; `README.md`; `docs/README.md`; `docs/09_Project_Status_and_Continuity.md`; `setup/LOCAL_ENVIRONMENT_PLAN.md`, `WORKSPACE_CAPABILITIES.md`, `PROVIDER_CHECKLIST.md`; `TEST_EVIDENCE.md`; this report; `scripts/snapshot.py` (new); `scripts/verify_phase0.py`.
- **No application code, APIs, schemas or migrations.** Spec files are unchanged (checksum-verified).

## Concepts learned
- **Ownership boundaries:** giving one party (you) all of version control removes credential, attribution and force-push problems; the price is that the builder cannot see Git history and must rely on snapshots.
- **Content manifests:** a per-file SHA-256 list identifies a snapshot exactly and detects missing, modified and extra files. Hashing text with CRLF normalised to LF stops Windows line-ending conversion from causing false alarms.
- **Excluding by rule:** `.git` and secrets are excluded by a script and the packaging refuses if a secret-shaped string is found, which is safer than relying on care.
- **Reconciling policies:** when a draft and a stated policy disagree, show both and ask, rather than choosing quietly.

## Verification evidence
See `docs/tracking/TEST_EVIDENCE.md`.
- `python3 scripts/verify_phase0.py`: 20 passed, 0 failed, 0 warnings (TE-008).
- `scripts/snapshot.py` tested for build, exclusions, verify, tamper detection, CRLF robustness, changes and secret refusal (TE-009).
- Final ZIP build, extraction and verification: TE-010, reported in `PHASE_0_DELIVERY_VERIFICATION.md` with the ZIP's SHA-256.
- **Not run / not verified:** execution on your Windows machine (Python not confirmed installed); Docker; Neo4j; any provider account; there are no application tests. Whether anything persists in my sandbox between sessions is still unverified.

## Phase 0 gate evaluation (Document 06 sections 3 and 18)
| Criterion | Result |
|---|---|
| Repository structure, ignore rules, README skeleton, docs index, ADR template | Met (verified) |
| Specification package and status file in the project | Met (originals byte-identical, checksummed) |
| Architecture decision register and decision log | Met: ADR-0001 to 0006, D-001 to D-021 |
| Environment/provider checklist | Mostly met: Render, Aura, Redis verified; Supabase, Vercel, Actions, xAI deferred to their phases (SI-16); your Windows/Docker environment recorded, Docker unverified until Phase 1 |
| Languages and scope confirmed | Met (D-004) |
| Repository name and license | Met (D-005, D-006) |
| Progress recording, source of truth, scope, non-scope identifiable (the gate) | Met by the documents; your confirmation is the final check (README, `AGENTS.md`, tracker, PRD section 3) |
| Tests and verification recorded; none faked | Met |
| No unapproved feature creep | Met (no code; `snapshot.py` is workflow tooling required by ADR-0002) |
| Specification issues documented | Met: 20 entries, none silently resolved |
| Remaining decisions | P-016, P-017, P-018 open; none blocks Phase 1; P-016 is needed by Phase 4 |
| Your approval | **Open** |

**Is Phase 0 complete?** Yes on the builder's side. It becomes complete when you approve it.

## User verification instructions
1. Check the ZIP: compare its SHA-256 with `codebase-archaeology-engine_phase0_final.zip.sha256` (PowerShell: `certutil -hashfile <zip> SHA256`).
2. Extract into an empty folder. Optional once Python is installed: `python scripts/snapshot.py verify` (expect PASS) and `python scripts/verify_phase0.py` (expect 0 failed).
3. Confirm there is no `.git` folder in the extraction and no `.env` file.
4. Skim `README.md`, `AGENTS.md`, `docs/tracking/ROADMAP_TRACKER.md` and PRD section 3: these answer the gate question (source of truth, scope, progress, non-scope).
5. Read ADR-0005 sections C-E and answer P-016 Q1-Q4.
6. Create your fresh Git history yourself (commands in `docs/setup/LOCAL_ENVIRONMENT_PLAN.md`).

**Files removed since the previous snapshot:** none (this is the first snapshot under the new workflow; the earlier archive contained `.git`, which is intentionally gone).

**Suggested commit message (yours to change):** `docs(p0): establish project baseline`; optional tag after you approve: `phase-0-approved`.

## Risks and limitations
- Provider facts are partly from secondary sources (SI-13, SI-14); several providers are unverified by design.
- The requirement-to-phase mapping and ADR-0005 clauses 7-17 are my drafts, open to your revision.
- ADR-0002's wording is mine; please check it matches your intent (P-018).
- I cannot run Docker or Neo4j, and cannot see your Git history; snapshot verification and your pasted output replace that.
- Python 3.9+ on your machine becomes a Phase 1 prerequisite for the scripts.

## Documentation and continuity
- Updated: everything listed above; `docs/09_Project_Status_and_Continuity.md` is the Phase 1 handoff.
- Replace Document 09 in Project Knowledge with `docs/09_Project_Status_and_Continuity.md` from the ZIP.
- Phase 1 will not start until you approve Phase 0 and instruct me explicitly.

## Approval request
Please answer the batch of remaining decisions (P-016 Q1-Q4, P-017, P-018) and approve Phase 0. Then confirm the Phase 1 prerequisites (Python, Node, Docker verification) and tell me explicitly to begin Phase 1.
