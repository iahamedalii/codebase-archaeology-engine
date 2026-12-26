# Phase 8 handoff: persisted analysis and graph projection

Prepared 2026-12-25 after Phase 7.5. **Phase 8 is not authorized by this document**, and Phases 7 and 7.5 are not approved until you say so. If verification leads to fixes, use the snapshot that contains them.

## 1. Read first
This file; `docs/09_Project_Status_and_Continuity.md`; the Phase 7 and 7.5 reports; ADR-0004, ADR-0018, ADR-0015, ADR-0017, ADR-0006; `LANGUAGE_SUPPORT.md`; Documents 03 s10, 04 s4 and s9, 06 s11, 07 step 6, 02 s2.6 and s8. The ZIP is the implementation.

## 2. State
Phases 0 to 6 approved; 7 and 7.5 implemented and, when Phase 8 starts, verified and deployed. Schema `0006`, OpenAPI 0.5.0, engine 0.7.5. Live: API, frontend, Supabase. No worker or hosted Redis; production submission is refused.

## 3. Scope and gate (Doc 06 s11, narrowed by AM-14)
PostgreSQL storage of symbols, imports and excerpts exists. Remaining: Neo4j constraints and analysis-scoped projection; projection status, idempotent writes, validation, rebuild from PostgreSQL, deletion; bounded graph API queries.
**Gate:** projection validates; a retry does not duplicate; a graph failure keeps PostgreSQL results; the graph can be rebuilt; deleting a run removes its projection.

## 4. What is ready
| Piece | Where |
|---|---|
| Nodes: files, symbols (stable ids, containment) | `analysis_files`, `analysis_symbols` |
| Edges: internal imports with a target file (including shell `source`) | `analysis_imports.target_file_id` (`null` for a Java package wildcard) |
| `graph_projections` table and cleanup steps | migrations `0002`, `0003`; `application/cleanup_executor.py` |
| Core status separate from graph status | ADR-0004 |

## 5. Settle before code
1. **$0 only, permanently:** verify current Neo4j AuraDB Free limits (nodes, relationships, pausing, deletion) or use a local Compose Neo4j. Size against numpy: about 35,000 nodes and 8,000 import edges.
2. What a degraded projection looks like, and when projection runs relative to core completion.
3. Which edges exist: there are no calls (KI-48).
4. Driver, licence, and tests without a hosted database (CI service container).

## 6. Rules carried in
No paid service, ever. You run the full suites; the builder may run test files it adds or changes and unchanged ones that cover code or contracts it changed. Never execute repository code. Parameterise Cypher; allowlist relationship types. Migrations stay compatible with the previous release. Warnings are test errors.

## 7. Open items
KI-09, KI-19, KI-22, KI-23, KI-28, KI-36 (if not confirmed), KI-39, KI-42, KI-47 to KI-55. Phase 12 will need a free AI provider or tier (D-060).
