# ADR-0003: Limited source-snippet persistence

- **Status:** Accepted - approved by the user on 2026-12-01 (D-010)
- **Date:** 2026-12-01
- **Phase:** decided in 0; implemented in 4, 7, 8, 12
- **Approval:** approved by user (D-010)
- **Related:** SI-05, SI-11; AM-01; FR-04, FR-05, FR-11, FR-13, NFR-06; Doc 03 sections 15.2, 15.7, 17; Doc 04 sections 3.3, 7; Doc 05 section 9

## Context
The specification wants source excerpts in file views, finding evidence and AI context. It also says reopening a saved analysis must not need a repository checkout, and that unnecessary source excerpts should not be retained. A choice was needed about whether and how source text is stored (SI-05).

## Decision (approved)
1. **Whole source files are not persisted by default.**
2. **Capped excerpts ("snippets") are persisted** only where needed for file views, symbol/finding evidence and repository-aware AI context. Each snippet records: analysis ID, file ID, line range, content hash, a `kind` (for example symbol definition or finding evidence), a `redacted` flag and its size.
3. **Caps are configuration, not constants:** maximum bytes per snippet, snippets per analysis and total snippet bytes per analysis and per user. Numeric defaults are set in Phases 7-8 after measuring real repositories.
4. **Everything else is persisted as the specification says:** analysis metadata, structure, symbols, dependencies, graph relationships, findings, history, snapshot metadata and coverage.
5. **No intentional persistence of secrets.** Before a snippet is stored, and again before any content is sent to the AI provider, it passes a secret filter (known credential formats plus a high-entropy heuristic) that replaces matches with a placeholder and sets `redacted`. Files that are secret-bearing by name or type (for example `.env*`, key and certificate files) are never used as snippet sources. This is best effort, not a guarantee, and the privacy notice will say so.
6. **Access:** snippets are readable only through analysis-scoped endpoints after ownership checks. No content-addressed sharing or deduplication across users or analyses, so one user's code can never be served to another.
7. **Lifecycle:** snippets are deleted with their analysis, repository or account (ADR-0006). Temporary clones are deleted after processing.
8. **AI context is assembled at request time** from persisted analysis records and permitted snippets. Raw provider requests and responses are not stored; messages keep reference IDs only (Doc 03 section 15.7).
9. **Not decided here:** fetching fuller files from GitHub on demand at view time. It was not approved; if wanted later it needs its own decision because it depends on live access.

## Alternatives considered
- **A. Persist whole files:** simplest views and full-text search, but stores private source wholesale; rejected.
- **B. Persist no source; fetch on demand by commit hash:** minimal storage, but fails after access revocation or rate limiting, adds latency to AI answers, and breaks reopen-without-checkout.
- **C. Hybrid (capped snippets plus on-demand fetch):** the on-demand half was not approved.

## Consequences and downstream implications
- **Schema:** a `source_snippets` table (Phase 4 design, populated in Phase 7-8) with strict foreign keys to the analysis so cascade deletion is complete.
- **Selection is made during analysis.** The worker only has the clone while the job runs, so the rules for which symbols and findings get snippets must be defined in Phase 7. Adding snippets later means re-analysing.
- **File view is excerpt-based.** The UI shows the capped excerpt and says it is capped (Doc 05 section 9 "bounded" is satisfied; whole-file viewing is not provided).
- **Search is narrowed (SI-11):** it covers paths, symbol names, qualified names, findings, dependencies and persisted snippets, not the bodies of all files. To be confirmed at Phase 10 design.
- **AI:** retrieval (AI-04) works from snippets; questions about code outside any snippet must be answered with an honest limitation. The evaluation set must test snippet sufficiency.
- **Privacy:** private-repository excerpts are now stored. A privacy notice (what is stored, retention, deletion, provider sharing) is required before private repositories (Phase 6) and AI (Phase 12) go live. Application-level encryption of snippets is not decided; to be evaluated in Phase 8 or 13 (it would add key management, so it needs your approval).
- **Logging:** snippets never appear in logs or error messages.
- **Tests required:** caps enforced, secret redaction, deletion cascade, cross-user access denied, no snippet from excluded or secret-bearing files.

## Verification
Per phase gates: Phase 7 (selection and caps), Phase 8 (persistence and deletion), Phase 12 (AI context and redaction), Phase 13 (security tests).

## Affected artifacts
Doc 03 section 15.7 and Doc 04 sections 3.3 and 7 (refined, see AM-01); traceability rows FR-04, FR-11, FR-13; capability rows AI-04, SR-01.

## Exception for configuration, build and documentation files (AM-15, approved 2026-12-25, D-061)
Clause 1 still holds for source code: capped excerpts of declarations only. For `.json`, `.toml`, `.yaml`, `.yml`, `.md`, `.rst`, `.txt`, `Makefile`, `GNUmakefile` and `Dockerfile` variants, one plain-text excerpt per file is stored: from the top, redacted, at most 8 KB, at most 1 MB per run, within the 20 MB account limit. A file smaller than the cap is therefore stored whole. Secret-named files and lockfiles are never read; images and binaries stay names only. Redaction gained rules for unquoted values in these files and in shell scripts, and for C macros and bearer tokens everywhere. It remains best effort.
