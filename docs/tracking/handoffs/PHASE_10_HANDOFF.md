# Phase 10 handoff: graph, search and navigation

Prepared 2026-12-28 after Phase 9. **This does not authorize Phase 10**, and Phase 9 is not approved
until you say so. If verification leads to fixes, use the snapshot that contains them.

## 1. Read first
This file; `docs/09_Project_Status_and_Continuity.md`; the Phase 9 report; Document 06 s13;
Document 05 s10, s11, s16; Document 03 s14; ADR-0019, ADR-0020, ADR-0007; `MODULE_MAP.md`. The ZIP
is the implementation.

## 2. State
Phases 0 to 8 approved; 9 implemented. Schema `0007`, OpenAPI 0.7.0, engine 0.7.5. Live: API,
frontend, Supabase. No hosted worker, Redis or Neo4j; production submission is off.

## 3. Scope and gate (Doc 06 s13)
An interactive graph (library chosen after evaluation), a bounded first view, expansion, focus,
filters, search, a detail panel, and symbol, file and dependency cross-navigation; a search endpoint
with safe queries. **Gate:** the graph is bounded and has a text alternative; filters and navigation
work; performance measurements are recorded.

## 4. What to build on
| Piece | Where |
|---|---|
| Bounded graph overview and expand (direction, types, limit) | ADR-0019, `application/graph_queries.py`, `openapi.json` |
| Workspace tabs, run context, selection in the address | `features/workspace/` |
| Most-connected list (a ready text alternative to start from) | `OverviewView.tsx` |
| File, symbol, import and tree reads; keyset cursors | analyses API |

The browser client parses only the overview's nodes (`getAnalysisGraph`); edges and expand need
types and parsers. The graph is absent in production, so every graph view needs a "no graph" state.

## 5. Settle before code
1. The graph library: licence, size, keyboard support, and that it loads as its own chunk (KI-73).
2. Search scope (SI-11: metadata, names and stored excerpts only) and whether PostgreSQL `pg_trgm`
   is used; it would be a migration, available locally and on Supabase (verify).
3. How the graph is tested without Neo4j in the builder's sandbox (the in-memory double, plus your run).

## 6. Rules carried in
No paid service. You run the full suites; the builder may run test files it adds or changes and
unchanged ones covering code or contracts it changed. Never execute repository code; show repository
text as text. No Lucide, emojis or decoration (Doc 05 s2). Warnings are test errors.

## 7. Open items
KI-09, KI-19, KI-22, KI-23, KI-39, KI-42, KI-57, KI-68, KI-70 to KI-75. P-019 (account deletion) is
decided but not built. Phase 12 needs a free AI provider or tier (D-060). D-066 (AWS EC2 for Phase 14)
conflicts with D-060 and is to be settled then.
