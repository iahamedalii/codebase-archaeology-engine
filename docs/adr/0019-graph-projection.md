# ADR-0019: Graph projection: Neo4j, what it holds, its own job, repair and bounds

- **Status:** Accepted
- **Date:** 2026-12-27
- **Phase:** 8
- **Approval:** approved by user on 2026-12-27 (D-063); details of bounds and repair are delegated
- **Related:** ADR-0004 (amended here), ADR-0006, ADR-0014, ADR-0015; Doc 02 s2.6, s8; Doc 03 s10;
  Doc 04 s4, s7, s9; SI-14, SI-17; KI-28

## Context
PostgreSQL holds each run's files, declarations and imports. Phase 8 adds a graph copy for
traversal. The budget is permanently $0 (D-060), no worker or graph database is hosted, and the
graph store can be down, wiped or unconfigured without that being allowed to touch results.

## Decision
**Where Neo4j runs.** Community Edition, `neo4j:5.26.35-community` (long-term release), in Docker
Compose (profile `graph`) and as a GitHub Actions service. Driver `neo4j` 6.4.x. Production has no
graph database. Aura Free was not chosen: its published limits disagree (200,000 nodes / 400,000
relationships in the documentation, 50,000 / 175,000 on the product page), it pauses after 72 hours
idle and is deleted after 30 days paused, and nothing hosted would use it yet.

**What the graph holds.** `File` and `Symbol` nodes with `analysis_id`, `id` and `kind`; `CONTAINS`
and `IMPORTS` (file to file, once per pair, with a count) relationships; one `Projection` marker per
run. No names, paths or source: reads fill those in from PostgreSQL. No calls (KI-48), inheritance
or external packages, and responses count the imports that have no edge.

**Its own job.** The analysis job's final transaction marks the run completed, settles quota and
queues a graph job (kind `graph_repair`). The graph job uses the same claim, lease, retry and
recovery as any job, and nothing else: it never changes the run's status or quota and never counts
against the per-account or backlog limits.

**Writing.** Status `writing`; clear the run's nodes; write in batches of 1,000; compare counts by
type, check no relationship leaves the run, follow up to 200 evenly spread edges; write the marker;
`validated`. Identity is unique on (`analysis_id`, `id`), so repeating cannot duplicate.
Constraints are created by an explicit command (`dev.py graph`), not at startup.

**Repair** (worker sweeper, every 30 s, only while Neo4j answers): completed runs with no graph;
failed or unfinished graphs, up to 3 automatic times with a doubling wait (never `GRAPH_TOO_LARGE`
or a cancelled one); validated graphs whose marker is gone. A person can retry at any time.

**Deletion.** A running analysis still blocks deletion; a graph job does not, it is cancelled. Cleanup
steps of a run wait while any of its jobs is unfinished. With Neo4j unreachable the step waits
without using up attempts. With none configured it completes, recorded as `GRAPH_SKIPPED`, and a
worker that later has one removes what an earlier configuration wrote.

**Reading.** Owner only. 503 `GRAPH_UNAVAILABLE` with a reason unless the graph is validated and its
marker present. Overview: 100 files by default, 200 at most, 500 edges. Neighbourhood: depth 1-3,
300 nodes, 1,000 edges per response, 5 s per query. Queries are fixed strings with parameters.

**Budget per run** (SI-14): 100,000 nodes and 150,000 relationships, above what the analysis caps
allow (about 70,000 and 100,000). numpy is about 35,000 and 42,000.

## Amendment to ADR-0004
ADR-0004 said the job is completed when the pipeline has finished *including a recorded projection
outcome*. Now the analysis job completes when core results are stored and the graph job is queued.
Its other clauses stand. `availability` is derived: `complete`, `degraded`, `failed`, or null while
unfinished or cancelled.

## Alternatives considered
- **Projection as a stage of the analysis job:** an outage would delay or complicate completion, and
  a crash there would re-fetch and re-parse the repository.
- **Names and paths in the graph:** a second copy of private text that can drift, for no query.
- **Variable-length Cypher path queries:** unbounded work on dense graphs; hops are explicit instead.

## Consequences
- Another service to run locally (about 1 GB of memory, an estimate).
- A graph job holds the single local worker while it writes.
- The graph lags the results by seconds; the page shows it and polls.

## Verification
`test_graph_build`, `test_graph_store_contract` and `test_graph_jobs` (in-memory double and, with
`CAE_TEST_NEO4J_URI`, real Neo4j), `test_api_graph`, `test_worker_role`; CI requires Neo4j.
TE-060. The real-Neo4j runs are yours and CI's (SI-17).

## Affected artifacts
Migration `0007`; OpenAPI 0.6.0; `compose.yaml`; CI; ADR-0004; AM-17; KI-28.
