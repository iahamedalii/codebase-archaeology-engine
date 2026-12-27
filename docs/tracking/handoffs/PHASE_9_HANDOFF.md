# Phase 9 handoff: core workspace UI

Prepared 2026-12-27 after Phase 8. **Phase 9 is not authorized by this document**, and Phase 8 is not
approved until you say so. If verification leads to fixes, use the snapshot that contains them.

## 1. Read first
This file; `docs/09_Project_Status_and_Continuity.md`; the Phase 8 report; Documents 05, 06 s12,
03 s11; ADR-0004, ADR-0019, ADR-0007, ADR-0008; `MODULE_MAP.md`. The ZIP is the implementation.

## 2. State
Phases 0 to 7.5 approved; 8 implemented. Schema `0007`, OpenAPI 0.6.0, engine 0.7.5. Live: API,
frontend, Supabase. No hosted worker, Redis or Neo4j; production submission is off.

## 3. Scope and gate (Doc 06 s12)
Repository overview, file structure, file details, coverage, saved runs, job status, cancellation,
failed and partial states, API contract types, TanStack Query and polling, the Design Constitution.
**Gate:** desktop and responsive layouts work; reopening a result is persisted (no re-analysis); the
UI's status matches the API's; you verify.

## 4. What exists to build on
| Piece | Where |
|---|---|
| Run page: status, coverage, file list, file detail, progress, cancel, delete, graph line and retry | `features/repositories/` |
| Repositories page, submit, saved runs, sign-in, account, privacy, system status | `features/` |
| Typed API client, contract check, job polling with backoff | `lib/api/`, `features/analyses/` |
| Read API: analyses, files, symbols, imports, excerpts, usage, graph | `openapi/openapi.json` |
| `availability` (`complete`, `degraded`, `failed`, null) | run responses (ADR-0004) |

Likely gaps: there is no workspace navigation or overview view (Doc 05 s4.2, s8); files are a flat
paged list, not a tree (s9); no API returns a directory tree or per-directory summary; bundle size
exceeds Vite's 500 kB warning.

## 5. Settle before code
1. **The worker-hosting decision (D-060):** due at Phase 9, free options only. Without a free worker,
   production submission stays off, and that is an acceptable outcome. If one is chosen, the graph
   there needs a free Neo4j (Aura Free, with the limits in `PROVIDER_CHECKLIST.md`) or stays off.
2. Which workspace areas Phase 9 creates now and which wait for Phases 10 to 12 (no empty tabs).
3. Whether a tree needs a new bounded API or is built from paged files.
4. Visual verification: the builder has no browser here unless one can be installed; say how screens
   will be checked (your screenshots).

## 6. Rules carried in
No paid service, ever. You run the full suites; the builder may run test files it adds or changes and
unchanged ones covering code or contracts it changed. Never execute repository code; show repository
text as text. No Lucide, no emojis, no decorative patterns (Doc 05 s2). Warnings are test errors.

## 7. Open items
KI-09, KI-19, KI-22, KI-23, KI-28 (closed), KI-39, KI-42, KI-47 to KI-61. P-019 (account deletion)
is decided but not built. Phase 12 needs a free AI provider or tier (D-060).
