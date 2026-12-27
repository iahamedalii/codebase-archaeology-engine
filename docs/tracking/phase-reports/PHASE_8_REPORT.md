# Phase 8 report: persisted analysis and graph projection

**Date:** 2026-12-27. **Status:** implemented; **not verified against a real Neo4j** and awaiting
your verification. Authorized D-062, plan approved D-063, design ADR-0019.

## 1. Delivered
| Requirement | State |
|---|---|
| Neo4j constraints and analysis-scoped projection | Done (`dev.py graph`) |
| Projection status, idempotent writes, validation | Done |
| Rebuild from PostgreSQL | Done: sweeper (backfill, repair, wiped graph) and a Retry button |
| Deletion removes the projection | Done; also closes KI-28 |
| Bounded graph API | Done: overview, neighbourhood (both directions), retry |
| Status shown to the user | Done: one line on the run page. Drawing the graph is Phase 10 |
| Latent cleanup fix; `test_github_client.py` line endings | Done |

## 2. Changed
- New: `analysis/graph.py`, `application/graph_{store,projection,maintenance,status,queries}.py`,
  `integrations/neo4j_graph.py`, `persistence/graph.py`, `api/v1/graph.py`, `workers/graph.py`,
  migration `0007`, ADR-0019, 4 test files and `graph_support.py`.
- Changed: job lifecycle, runner and queries (graph jobs), deletion, cleanup executor, settings,
  composition, app factory, worker runtime, errors, OpenAPI 0.6.0, `compose.yaml`, CI, `dev.py`,
  `.env.example`, lock files (`neo4j` 6.4.1, `pytz`), the run page and its API types.
- Schema: `graph_projections.auto_repairs`, `checked_at`; grants for `cae_worker`.
- Engine version unchanged (0.7.5): what is extracted did not change.

## 3. How it works
```
analysis job ends ──one transaction──> run completed + quota settled + graph job queued
graph job: rows from PostgreSQL → clear → batched writes → counts + sample → marker → validated
sweeper:   no graph? failed? marker gone? → queue again (only while Neo4j answers)
read:      owner? completed? validated? marker present? → ids from Neo4j → names from PostgreSQL
```

## 4. Concepts worth knowing
- **Projection.** A copy in another shape, rebuildable from the source of truth. Because it can
  always be rebuilt, losing it is an inconvenience, so no backup and no distributed transaction.
- **Idempotency.** `MERGE` on a unique (`analysis_id`, `id`) means a half-finished job can simply run
  again. Clearing first also removes anything stale.
- **A marker written last** separates "some rows are there" from "the graph is whole" (ADR-0004).
- **Why a second job.** Two systems cannot commit together. Committing the results and the *intent*
  to project in one PostgreSQL transaction means a crash at any point leaves something to retry.
- **Bounded traversal.** One query per hop with a limit, instead of `[*1..3]`, whose cost grows with
  the number of paths rather than the number of nodes.
- **Parameters and allowlists.** Cypher cannot parameterise labels or relationship types, so each
  combination is a fixed string chosen by key.

**Exercise:** stop Neo4j, submit a repository, and follow one row in `app.jobs` and one in
`app.graph_projections` through pending, failed and validated as you start it again.

**Trade-offs not taken:** names in the graph (nicer in the Neo4j Browser, but a second copy of
private text); Aura (hosted, but nothing hosted needs it yet); a projection stage inside the analysis
job (simpler to read, but ties results to Neo4j's health).

## 5. Verification
TE-060. In short: lint, format, types and the frontend checks passed; 710 backend tests covering the
changed code passed with 38 real-Neo4j variants skipped; the Cypher passed Neo4j's own parser.
**NOT RUN:** real Neo4j, Docker, CI, Windows, browser. The graph tests run against an in-memory
double here; the same tests run against Neo4j on your machine and CI, and that run is the real gate.
Expect that it may find things the double did not.

Your steps: `setup/PHASE_8_VERIFICATION.md`.

## 6. Limits and risks
No calls, inheritance or external-package nodes. The overview ranks files by imports only. A graph
job holds the single local worker. Production has no graph. KI-56 to KI-61.

## 7. Approval requested
Verify, then approve Phase 8 or report what failed. Phase 9 is not started.
