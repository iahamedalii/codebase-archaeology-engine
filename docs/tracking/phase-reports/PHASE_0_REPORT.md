# Phase 0 report - Repository and decision baseline (FINAL, approved 2026-12-01)

Format: Document 08 section 11. This is the final report for Phase 0. It replaces the earlier versions.

## Phase and status
- **Phase 0 - Repository and decision baseline. Status: COMPLETE and APPROVED by the user on 2026-12-01 (D-025).** No application code exists. **Phase 1 has not started** and will not start until the user has finished their own setup and instructs the builder explicitly.

## Approval record
| Item | Decision |
|---|---|
| ADR-0001 specification governance | Approved (D-018) |
| ADR-0002 ZIP-based delivery, user-owned Git | Workflow decided by the user (D-019); wording approved (D-024) |
| P-014 commit-attribution correction | Obsolete, closed (D-020) |
| P-015 registration | Required; no anonymous analysis or preview (D-021) |
| P-016 quota policy | Approved (D-022): Q1 C2, Q2 F2, Q3 clauses 13-17 as drafted, Q4 remaining provisions as drafted. ADR-0005 is now Accepted |
| P-017 missing Integration Strategy document | Accepted as covered by existing documents (D-023); SI-01 resolved |
| Phase 0 | Approved (D-025) |

## Quota rule as approved (ADR-0005)
Two new analyses per registered free user in a rolling 24-hour window (configurable). Reopening is free; explicit re-analysis is charged; deleting never refunds. **Before the `parsing` stage begins, cancellations and non-platform failures are refunded; once `parsing` begins they are charged; platform failures are always refunded.** Duplicates are not charged; automatic retries within a run are free; a completed core analysis with a degraded graph is charged and graph repair is free; a retry of a platform-failed run re-reserves quota; concurrency limits are configured in Phase 5; AI usage is metered separately; abuse-handling clauses 13-17 apply.

## Implementation
- **Delivered in Phase 0:** repository structure and ignore/attribute/editor files; immutable specification baseline with SHA-256 manifest; living status file; conventions; decision log (D-001 to D-025); ADR-0001 to ADR-0006; amendments register (AM-01 to AM-09); tracker, traceability matrix (21 FR, 14 NFR, 22 acceptance criteria), capability coverage, spec issues register (20 entries), known issues, test evidence; setup documents; issue/PR templates; `scripts/verify_phase0.py`; `scripts/snapshot.py`.
- **No application code, APIs, schemas or migrations.**

## Concepts learned
- **Ownership boundaries:** one party owning all version control removes credential, attribution and force-push problems; the builder then relies on snapshots.
- **Content manifests:** a per-file SHA-256 list identifies a snapshot and detects missing, modified and extra files; hashing with CRLF normalised avoids Windows false alarms.
- **Excluding by rule:** `.git` and secrets are excluded by script, and packaging refuses when a secret-shaped string is present.
- **Decision overlays:** an immutable specification plus a decision log and amendments register preserves the original while recording what changed and why.
- **Single-boundary quota rules:** one clear line ("before parsing / after parsing begins") is easier to explain, implement and test than several special cases.

## Verification evidence
See `docs/tracking/TEST_EVIDENCE.md`.
- `python3 scripts/verify_phase0.py`: 20 passed, 0 failed, 0 warnings (TE-011).
- `scripts/snapshot.py` tests (TE-009).
- Approved ZIP: build, clean extraction, manifest verification, spec comparison and change list (TE-012), reported in `PHASE_0_DELIVERY_VERIFICATION.md` and `PHASE_0_APPROVAL_UPDATE.md` with the ZIP's SHA-256.
- **Not run / not verified:** anything on your Windows machine (Python not confirmed installed); Docker; Neo4j; provider accounts; there are no application tests; sandbox persistence between sessions.

## Phase 0 gate evaluation
All Document 06 section 3 deliverables are met (provider checklist partially by design: Supabase, Vercel, Actions and xAI facts are verified in the phases that need them, SI-16). The gate (the user can identify the source of truth, scope, how progress is recorded and what is out of scope) was confirmed by the user's approval. No unapproved feature creep; no faked evidence.

## User verification instructions
Done by the user at approval. For the approval update ZIP: compare its SHA-256 with the sidecar; extract; optionally run `python scripts/snapshot.py verify` and `python scripts/verify_phase0.py` once Python is installed.

**Files removed since the previous snapshot (the first Phase 0 ZIP):** none. Modified files are listed in `PHASE_0_APPROVAL_UPDATE.md`.
**Suggested commit message (yours to change):** `docs(p0): record Phase 0 approval and finalize quota policy`; optional tag: `phase-0-approved`.

## Risks and limitations
- Provider facts are partly from secondary sources (SI-13, SI-14); several providers are unverified by design (SI-16).
- The requirement-to-phase mapping is my reading of Document 06.
- I cannot run Docker or Neo4j and cannot see your Git history.
- Python 3.9+ on your machine is a Phase 1 prerequisite for the scripts.

## Documentation and continuity
- `docs/09_Project_Status_and_Continuity.md` is the Phase 1 handoff. Replace the Document 09 copy in Project Knowledge with it.
- Next exact step: you complete your setup (Python, Node, Docker verification), give me the latest snapshot, and tell me explicitly to begin Phase 1.

## Approval request
None outstanding. Phase 1 starts only on your explicit instruction.
