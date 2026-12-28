# ADR-0020: Core workspace: views, the reads behind them, and code splitting

- **Status:** Accepted
- **Date:** 2026-12-28
- **Phase:** 9
- **Approval:** plan approved by user on 2026-12-28 (D-065); layout details are delegated
- **Related:** ADR-0003, ADR-0004, ADR-0007; Doc 03 s11; Doc 04 s6.3, s7; Doc 05; Doc 06 s12

## Context
A result was one long page: a status line, coverage text and a flat, paged file table. Phase 9
needs an overview, a file structure, file details, coverage, saved runs and honest job states. No
read returned a directory, and a repository may hold 20,000 files.

## Decision
- **Three views per completed run:** Overview, Files, Coverage, at `/analyses/:id[/files|/coverage]`.
  An unfinished, failed or cancelled run shows only its state and actions. No view is offered for
  work that does not exist (graph drawing, search, findings, history, AI).
- **Selection lives in the address** (`?file=`, `?dir=`), so refresh and links restore it.
- **`GET /analyses/{id}/tree`** returns one directory: folders (with counts at any depth) then
  files, one opaque cursor over both, at most 200 entries. The directory is matched as data
  (escaped), never as a pattern. Rejected: building the tree in the browser from the flat list,
  which needs every row before a folder count is right.
- **`GET /analyses/{id}/files/{file_id}`** (deep links), a **cursor on `GET /analyses`**, and
  **`visibility`** and **`can_retry`** on a run. `can_retry` applies the rule `retry` enforces and
  is false where submitting is off.
- **The interface states only what the API states.** `runState` maps status, `availability` and
  `graph_status` to words; marks carry colour, words carry meaning.
- **Opening a result only reads.** A submission that matches a finished run now says so and offers
  to open it or to start a new run (FR-18).
- **Pages are loaded when first opened.** Home, sign-in and System status stay in the entry script
  (status must show while a sleeping API wakes). The smoke test follows chunks and waits briefly for
  a new script to reach the edge.
- **No new dependency.** The tree is nested lists with disclosure buttons, not the ARIA tree
  pattern (KI-74).

## Consequences
- No migration. OpenAPI 0.7.0, additive except that `GET /analyses` now always sends `next_cursor`.
- Folder counts are computed per request (25 ms for the root of 20,000 files, sandbox).
- The entry script is 481 kB; a Phase 10 graph library must be its own chunk (KI-73).
- The reads are stateless and Phase 9 changes no worker code, so it neither helps nor hinders
  running several workers (KI-71).
