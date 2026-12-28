# Phase 9 verification (your machine)

About 30 to 45 minutes. No new dependency, variable, migration or account.

## 1. Update the folder
Copy the snapshot over your folder as before, then **delete the three files this phase removed**
(copying over does not remove them, and the type check fails if they stay):
```powershell
Remove-Item frontend/src/features/repositories/AnalysisPage.tsx, frontend/src/features/repositories/Inventory.tsx, frontend/src/features/repositories/FileDetail.tsx
python scripts/snapshot.py verify
python scripts/dev.py db
python scripts/dev.py redis
python scripts/dev.py graph
```

## 2. All checks
```powershell
python scripts/dev.py check
python scripts/verify_phase0.py
```
Expected: backend **897 passed, 4 skipped** (the Windows-only skips), frontend **96 passed**, a build
with no "chunks are larger than 500 kB" warning, and `20 passed, 0 failed`.

## 3. In the browser
Terminals: `dev.py worker`, `dev.py api`, `dev.py web` (restart any already running).

| # | Do | Expect |
|---|---|---|
| 1 | Repositories | Saved results listed with state; "Show more" only past 50 |
| 2 | Open an old result | Overview loads at once; no job starts and your run count is unchanged |
| 3 | Overview of `numpy/numpy` | Largest folders, and the most connected files with `numpy/__init__.py` near the top |
| 4 | Click a connected file | Files view with its folders open and the file selected |
| 5 | Open folders, a file, a declaration, an internal import | Excerpt shown; the import link selects the other file |
| 6 | Refresh, then use browser Back | Same file, then the previous view |
| 7 | Coverage | Counts, and each left-out file with its reason |
| 8 | Submit a new repository | Stage words and Cancel; views appear when it completes |
| 9 | Submit the same request again | "You already have a result"; nothing used until you choose |
| 10 | Narrow the window to phone width | Tree and file take turns; no sideways scrolling |
| 11 | Tab through a file view | Visible focus, in page order |
| 12 | What is stored | Mentions excerpts and document text |
| 13 | A private repository, if connected | The header says Private |

## 4. Screenshots to send
Overview with a built graph (3), a file with an excerpt (5), phone width (10), and a private
repository's header (13, blur the name if you like). These are what the builder could not capture.

## 5. Commit, push, deploy
Check `git status` shows the three deletions. After CI, run the manual Deploy. No migration. Expect
the live smoke test to pass; `web_bundle_points_at_the_api` may name a chunk. On the live site check
Home, "What is stored" and that submission still reports being off.

## What to send back
The two check totals, anything in section 3 that differed, the screenshots, and CI and Deploy results.
