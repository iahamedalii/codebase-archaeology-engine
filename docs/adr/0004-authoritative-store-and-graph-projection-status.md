# ADR-0004: PostgreSQL authority and a separate graph-projection status

- **Status:** Accepted - approved by the user on 2026-12-01 (D-011)
- **Date:** 2026-12-01
- **Phase:** decided in 0; implemented in 4, 5, 8, 9
- **Amended:** 2026-12-27 by ADR-0019 (D-063): the analysis job no longer waits for the projection outcome; see "Meaning of completed".
- **Approval:** approved by user (D-011)
- **Related:** SI-06; AM-02; FR-02, FR-18, NFR-03, AC-04; Doc 02 sections 8.4, 9.4; Doc 03 sections 10, 11.5, 13; Doc 04 section 9; Doc 05 section 7

## Context
PostgreSQL and Neo4j cannot share a transaction. The specification asks for an explicit policy for what happens when the graph projection fails (Doc 03 section 10.7) but did not define one, and it did not say whether "partial", "degraded" and "retryable" are job states, analysis states or graph states (SI-06).

## Decision (approved)
1. PostgreSQL remains the authoritative store for application and analysis records. Neo4j is a rebuildable projection.
2. **A graph-projection failure never invalidates or deletes successful PostgreSQL results.**
3. **Three separate status dimensions** (builder's modelling of your decision; field names finalized in Phase 4):
   - **Job lifecycle** (unchanged from Doc 02 section 9.4): `queued`, `running`, `cancel_requested`, `cancelled`, `completed`, `failed`.
   - **Core analysis status:** for example `running`, `core_completed`, `core_failed`.
   - **Graph-projection status** (states already listed in Doc 03 section 10.5): `pending`, `writing`, `validated`, `failed`, `cleanup`.
4. **A derived availability for users:** `complete` (core completed and graph validated), `degraded` (core completed, graph not validated), `failed` (core failed). In the degraded state the graph view, graph-based path/neighbor queries and graph retrieval for AI are disabled with an explanation; structure, files, symbols, findings, history, search and the AI assistant without graph retrieval keep working.
5. **Recovery:** projection failures are retried automatically with bounded backoff; a recovery sweep finds projections that are `failed`, or `writing` for too long; the user can trigger "retry graph projection". Repair rebuilds the graph from PostgreSQL, does not re-parse the repository (Doc 03 section 10.8) and does not consume analysis quota (ADR-0005).
6. **Validation:** a projection is `validated` only after counts and invariants match PostgreSQL and a small representative traversal succeeds.
7. **No silent incompleteness:** graph endpoints return a structured "graph unavailable" error that carries the status, never a partial graph presented as complete (Doc 04 section 9.2).
8. **Design obligation (builder, delegated):** findings such as cycles, unused candidates and architecture groups are computed from authoritative PostgreSQL/IR data, not by querying Neo4j, so a graph outage cannot block them.
9. Deletion of PostgreSQL data and of the graph are independently retryable (Doc 04 section 9.3; ADR-0006).

## Alternatives considered
- **One combined status:** hides the cause of a degraded result and makes retries ambiguous.
- **All-or-nothing completion (a graph failure fails the analysis):** discards good results and wastes quota and compute.
- **Dual writes or an outbox that makes Neo4j part of the main transaction:** no distributed transaction exists; adds complexity without removing the failure mode.

## Consequences and downstream implications
- **Schema:** graph status and error fields per analysis and projection version (Phase 4).
- **Worker:** a distinct repair job type (Phase 5/8) that is safe to run repeatedly.
- **API and UI:** `core_status`, `graph_status` and `availability` exposed; UI states for degraded and retryable (Doc 05 section 7); Phase 9.
- **Meaning of "completed"** (amended by ADR-0019): the analysis job is `completed` when core results are stored and the graph job is queued; the graph job records the projection outcome. User-facing completeness is the availability field. The acceptance criterion AC-04 ("results persisted and queryable") concerns core results.
- **Tests required:** Neo4j down during projection; retry after recovery; stale `writing` state; invariant mismatch; repair without re-parse; degraded API behavior; findings still available when the graph is down.
- **Capacity:** graph budgets per analysis (SI-14) feed the same status model (a projection that exceeds the budget ends `failed` with a clear reason).

## Verification
Phase 8 gate (projection validates, retry does not duplicate, failure preserves PostgreSQL results, repair works, deletion removes the projection) and Phase 13 recovery tests.

## Affected artifacts
Doc 03 section 10.7 (policy now defined), Doc 02 section 9.4 (extended with analysis and graph status, job states unchanged), Doc 03 section 11.5, Doc 05 section 7 (see AM-02).
