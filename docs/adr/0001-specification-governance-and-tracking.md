# ADR-0001: Specification governance and tracking structure

- **Status:** Accepted - approved by the user on 2026-12-01 (D-018; closes P-003). The immutable baseline, SHA-256 manifest, amendments register, decision log, tracking structure, issues register and the `docs/09_Project_Status_and_Continuity.md` convention are all approved as written.
- **Date:** 2026-11-30 (revised and approved 2026-12-01)
- **Phase:** 0
- **Approval:** approved by the user on 2026-12-01 (D-018), including the status-file name in point 4.
- **Related:** SI-01, SI-02; `docs/tracking/SPEC_AMENDMENTS.md`; decisions D-001, D-002

## Context
The specification package is the project's source of truth, and it has four properties that make governance necessary:

1. **It is meant to stay stable, but projects change.** Documents 01-08 are an approved baseline. Real decisions (for example your decisions on 2026-12-01 about snippet persistence, quotas and anonymous access) refine, narrow or complete what those documents say. If those decisions are only in chat, a later session cannot find them. If the spec files are edited in place, nobody can tell what was originally agreed.
2. **It has small internal inconsistencies.** Document 08 section 2 and 14 rank "Documents 01-09" and "01-07/09", but the package has ten files: the 06 audit addendum is not in that list. Document 08 section 12 names the status file `09_PROJECT_STATUS_AND_CONTINUITY.md`, while the real file is `09_Project_Status_and_Continuity.md`. The PRD (section 14) lists an "Integration Strategy & Dependency Map" that is not in the package (SI-01, SI-02).
3. **Document 09 is meant to change constantly**, while 01-08 are not.
4. **AI sessions lose conversation context.** The repository itself has to carry the rules, the decisions and the current status, because Document 08 section 12 says not to rely on conversation history.

## Decision
1. **Immutable baseline.** `docs/spec/` holds verbatim copies of Documents 01-08, including the 06 audit addendum (9 files). A SHA-256 manifest (`docs/spec/SPEC_MANIFEST.sha256`) is verified by `scripts/verify_phase0.py`, which ignores Windows/Linux line-ending differences. Changing a baseline file requires an approved ADR and a regenerated manifest in the same commit. The originals in Project Knowledge stay authoritative.
2. **The addendum counts.** The 06 audit addendum has the same authority as Document 06 and supplements it, as its own section 7 states. It is read at hierarchy level 2 together with Document 06.
3. **"Documents 01-09" means the whole ten-file package** listed in the Project Instructions.
4. **The living status file is `docs/09_Project_Status_and_Continuity.md`.** Same file name as in Project Knowledge, so you can re-upload the updated file over the old one after each phase. Detail lives in `docs/tracking/`; Document 09 links to it instead of duplicating it.
5. **Where things live.** Tracking in `docs/tracking/`; decisions in `docs/DECISION_LOG.md` and `docs/adr/`; conventions in `docs/CONVENTIONS.md`; setup knowledge in `docs/setup/`.
6. **Every discovered conflict, gap or risk gets an `SI-nn` entry before any workaround is built.** It becomes an ADR when a decision is made.
7. **Approved decisions overlay the spec without editing it.** (Added 2026-12-01.) A decision you make that refines, narrows, defers or completes a requirement is recorded in `docs/DECISION_LOG.md` (hierarchy level 1 in Document 08 section 2) and mapped, section by section, in `docs/tracking/SPEC_AMENDMENTS.md` (what the original says, what the decision does to it, what follows). Where an amendment and the original text disagree, the amendment applies. The builder must read the amendments register together with the spec at the start of every session.

## Rationale
- A checksummed baseline turns "silent scope drift" from something you would have to notice into something a script catches.
- The amendments register keeps the original wording intact, so the traceability you asked for (original requirement -> approved decision) is a table, not an archaeology exercise.
- Matching the status file's name to Project Knowledge keeps the two copies easy to keep in sync.

## What this means for the actual project
- **Day to day:** nothing changes for you except that decisions you make in chat get an ID (`D-nnn`) and show up in the decision log and amendments register. You can read those two files to see exactly what has been agreed on top of the spec.
- **When you decide something that changes the spec:** the spec files do not change. A new row appears in the amendments register and the affected requirement rows in the traceability matrix point to it.
- **When someone (me or a future session) wants to change the spec text itself:** it must go through an ADR you approve, then the manifest is regenerated. The verification script fails otherwise, which is deliberate.
- **At the start of every session:** I read, in order, Document 09, the roadmap tracker, the decision log, the amendments register, the spec issues register and the latest phase report (this order is written into `AGENTS.md`).
- **After every phase:** you replace Document 09 in Project Knowledge with the version from the archive.
- **Cost:** a little more ceremony for spec changes. Spec changes should be rare and visible, so I consider this the right price.

## Alternatives considered
- **Edit spec files in place:** loses the baseline; makes silent scope drift possible; no way to tell what was originally agreed.
- **Keep decisions only in chat or only in ADRs:** chat is lost between sessions; ADRs record architecture decisions, but many of your decisions are product or policy decisions (quotas, retention) that do not fit one ADR each.
- **Rename the status file to the all-caps name in Document 08:** breaks the one-to-one match with the Project Knowledge copy for no benefit.
- **A single combined spec rewritten after each decision:** easiest to read, but it destroys the original and the trail.

## Consequences
- Spec drift is detectable by checksum. Updating a spec document is deliberately heavier than updating tracking.
- Two places hold "status": the living Document 09 (summary) and `docs/tracking/` (detail).
- A reader must consult the amendments register to know the effective requirement. The traceability matrix mitigates this by linking affected rows to their amendments.

## What this ADR does not decide
The architecture, the scope, the language list, the design constitution and the roadmap. It only governs how those documents are protected, read and amended.

## Verification
`python scripts/verify_phase0.py` (spec manifest check, no unlisted spec files, referenced decision IDs exist). Recorded in `docs/tracking/TEST_EVIDENCE.md`.

## Affected artifacts
`docs/spec/*`, `docs/09_Project_Status_and_Continuity.md`, `docs/tracking/SPEC_AMENDMENTS.md`, `docs/DECISION_LOG.md`, `AGENTS.md`, `docs/README.md`.
