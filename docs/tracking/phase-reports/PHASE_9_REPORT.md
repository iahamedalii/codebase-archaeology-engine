# Phase 9 report: core workspace UI

**Status:** implemented, awaiting your verification. Nothing committed or deployed. 2026-12-28.
Decisions: D-065, D-066, ADR-0020. Evidence: TE-062, TE-063.

## 1. What changed
- A workspace per run: **Overview** (identity, contents, largest folders, most connected files, graph status, re-analyse, delete), **Files** (folder tree with file detail; one at a time on narrow screens), **Coverage** (limits and everything left out).
- Unfinished, failed and cancelled runs show state and actions only; retry appears only when the API would accept it.
- Saved results page through; resubmitting a finished request offers it or a new run instead of opening it silently.
- Fixed: the "What is stored" page (KI-63), stale "not built" text, two uncoloured warnings, the missing retry and re-analysis actions, the silent 50-run cut.
- API: folder listing, single file, run cursor, `visibility`, `can_retry` (OpenAPI 0.7.0). No migration.
- Pages load on demand; the smoke test follows chunks and tolerates edge propagation.

## 2. Files
Added: `backend/tests/test_api_workspace.py`; `frontend/src/features/workspace/` (10 files, one a test), `features/ui/Panel.tsx`, `features/repositories/StateMark.tsx`, `app/LoadError.tsx`, `test/runs.ts`.
**Removed:** `features/repositories/AnalysisPage.tsx`, `Inventory.tsx`, `FileDetail.tsx` (moved to `workspace/`).
Modified: the analyses API, service and queries; `openapi.json`; `scripts/smoke_test.py` and its tests; the frontend client, routes, shell, repositories, privacy, home and sign-in pages; documentation.

## 3. Concepts and trade-offs
- **Server state, not copied state.** Each view asks the API and caches by account and run; status is derived, never stored in the page.
- **Keyset pagination.** The cursor is the last item's sort key, so new runs do not shift pages as an offset would.
- **Lazy loading by folder and by page.** Cost follows what is opened, not repository size. The price is a request per folder.
- **Address as state.** `?file=` makes refresh and links work without a state library.
- **Escaped prefix matching.** A folder named `a_b` or `100%` is data, not a `LIKE` pattern.
- **Code splitting** moved the API address into a shared chunk on the first build, which would have failed the live smoke test; checking the built files caught it.

## 4. Verification
See TE-063: 295 affected backend tests passed (32 Neo4j skips), 96 frontend tests, static checks, build, real-stack screenshots. **Not run:** full backend suite, Neo4j, Windows, Docker, CI, Deploy, live smoke, real sign-in, private repository, built graph on screen, screen readers.

## 5. Limitations
KI-70 to KI-75. The deployed site will show the new pages but, with submission off, has no results to open. Graph drawing, search, findings, history and AI are not built.

## 6. Approval
Please verify with `../../setup/PHASE_9_VERIFICATION.md` and approve Phase 9 before Phase 10.
