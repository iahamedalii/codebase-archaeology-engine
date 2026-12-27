# Specification amendments register

The files in `spec/` are an immutable baseline (ADR-0001). User decisions that refine, narrow, defer or complete them are mapped here. **Where an amendment and the original text disagree, the amendment applies.** Types: *Decides* (fills a gap the spec left open), *Refines* (adds detail within the original intent), *Narrows* (reduces the initial scope), *Defers* (postpones), *Clarifies*.

Section references use the spec's own numbering ("Doc 03 s10.7" = Document 03 section 10.7).

### AM-01 - Limited source-snippet persistence
- **Decision / ADR:** D-010 / ADR-0003. **Type:** Decides + Refines + Narrows.
- **Original text affected:** Doc 03 s15.2, s15.7, s17; Doc 04 s3.3 (persisted results - no source content listed), s7 (`/files/{id}` "bounded excerpts"); Doc 05 s9 ("source excerpts where permitted"); PRD FR-04 (source display), FR-11 (search over "repository content"), FR-13 (AI retrieval of source), section 15.6.
- **Effective rule:** capped, redacted, analysis-scoped snippets are persisted; whole files are not; search covers metadata and snippets; file view is excerpt-based; AI context is built from persisted analysis and snippets.
- **Downstream:** `source_snippets` schema; snippet-selection rules in Phase 7; privacy notice; secret filter; SI-11 narrowed.

### AM-02 - Graph-projection status model
- **Decision / ADR:** D-011 / ADR-0004. **Type:** Decides + Refines.
- **Original text affected:** Doc 03 s10.7 (policy "must be explicit"), s11.5, s13; Doc 02 s8.4, s9.4 (job states stay as written); Doc 04 s9.2; Doc 05 s7 (partial/degraded/retryable states); PRD FR-02, NFR-03.
- **Effective rule:** job lifecycle, core analysis status and graph-projection status are separate; degraded availability is a defined user-facing state; repair is free and does not re-parse.
- **Downstream:** Phase 4 schema; repair job type; UI degraded states; findings computed without Neo4j.

### AM-03 - Registration required; quotas
- **Decision / ADR:** D-012, D-021, D-022 / ADR-0005. **Type:** Narrows + Decides + Defers.
- **Original text affected:** PRD FR-16 (anonymous exploration), FR-19, section 15.14, section 15.16; Doc 03 s5 (anonymous public repository workflow), s6, s16, s19; Doc 04 s3.1 (anonymous sessions), s8 (authorization matrix, anonymous column); Doc 05 s5; PRD AC-17.
- **Effective rule:** anonymous users cannot start analyses; there is no anonymous full analysis and no anonymous metadata-only preview (D-021); anonymous sessions, anonymous quotas and claim-to-account are deferred; a public landing page or a demo using pre-analyzed data may be considered later (not decided); default quota two new analyses per rolling 24 hours for registered free users (configurable); accounting rules are defined in ADR-0005 and approved (D-022): before `parsing` begins refunded, after it begins charged, platform faults always refunded.
- **Downstream:** sign-in required before analysis (Phase 3); quota ledger (Phase 4); consider sign-up abuse protection.

### AM-04 - Retention, deletion and disconnect
- **Decision / ADR:** D-013 / ADR-0006. **Type:** Decides.
- **Original text affected:** Doc 03 s5.8, s17; Doc 04 s9.3; PRD section 10, section 15.17, NFR-06; Doc 07 s10 (privacy disclosure).
- **Effective rule:** see ADR-0006 data inventory; disconnect does not delete analyses; deletion cascades across all stores and does not refund quota.
- **Downstream:** cleanup/tombstone tables; sweeper; privacy notice; open question on deleting the Supabase identity with the account.

### AM-05 - GitHub App installation ownership is mandatory
- **Decision:** D-014. **Type:** Decides (security requirement).
- **Original text affected:** Doc 03 s4.2; Doc 04 s10.2; Doc 07 s3.1, step 3.
- **Effective rule:** a client-supplied installation ID is never trusted without server-side validation that the authenticated user is entitled to that installation. The mechanism is designed in a Phase 6 ADR (SI-12).

### AM-06 - Hosting and Neo4j posture
- **Decision:** D-015, D-016. **Type:** Defers + Clarifies.
- **Original text affected:** Doc 07 step 9 and PRD section 11 (provisional deployment topology); Doc 02 s16.2; Doc 06 Phase 2 and Phase 5 deployment aspects; Doc 07 step 6.
- **Effective rule:** the Vercel/Render/Supabase/Aura/Redis topology is a target, not a commitment. (The cost posture "no paid hosting is approved" was superseded on 2026-12-05 by D-029 / AM-10; the frontend host changed to Cloudflare, AM-10.) Local development infrastructure is used where appropriate. Phase 2 may deploy frontend and API on free tiers only; the worker is deployed only after a cost decision. Neo4j and the separate worker stay.

### AM-07 - Icon library
- **Decision:** D-017. **Type:** Clarifies.
- **Original text affected:** PRD section 11 and Doc 02 s4.1 (shadcn/ui "where appropriate") versus Doc 05 s2 (no Lucide icons).
- **Effective rule:** the Design Constitution stands; the implementation uses a compatible icon approach, recorded in a Phase 1 ADR.

### AM-07 implementation note (Phase 1)
Implemented by ADR-0007: no component or icon library; Tailwind defaults cleared in favour of Design Constitution tokens. No change to the amendment itself.

### AM-08 - Development platform
- **Decision:** D-007. **Type:** Clarifies.
- **Original text affected:** Doc 07 step 1 and step 8; Doc 02 s16.1.
- **Effective rule:** primary developer OS is Windows 11; scripts and setup instructions must work on Windows (no bash-only tooling); Docker availability is verified before Compose is relied on.

### AM-09 - Delivery workflow: ZIP without `.git`, user-owned Git
- **Decision / ADR:** D-019, D-020 / ADR-0002. **Type:** Clarifies + Refines.
- **Original text affected:** audit addendum s5 (complete repository delivered as one downloadable archive) and s6 (workspace verification); Doc 08 s4.1 (the builder inspects "Git status/history" before each phase) and s12; Project Instructions s4; Doc 07 s5 (local runbook).
- **Effective rule:** the archive is the complete project without `.git` and without credentials, with a per-file manifest. The user owns every Git operation. Inspection of Git status and history is replaced by snapshot verification (`scripts/snapshot.py verify`), the tracking documents, and Git output the user pastes when needed.
- **Downstream:** each phase report lists removed files and suggested commit messages; Python (3.9+) is a Phase 1 prerequisite on the user's machine for the snapshot script.

### AM-10 - Phase 2 hosting, cost policy and deployment pipeline
- **Decision / ADR:** D-029 to D-034 / ADR-0010, ADR-0011, ADR-0012. **Type:** Replaces (frontend host, cost posture) + Decides.
- **Original text affected:** PRD s11 and Doc 02 s16.2 (Vercel for the frontend); Doc 07 step 9 and 9.1 (frontend deployment on Vercel, environment variables, redirect allowlists), 9.2 (API deployment: CORS and allowed origins), 9.5 (CI/CD secrets); Doc 06 s5 (deployment workflow and manual trigger); AM-06 (cost posture); Doc 04 s6 (error codes: adds `CORS_ORIGIN_NOT_ALLOWED`) and s7.2-style health payloads (adds `commit`).
- **Effective rule:** the frontend is hosted on Cloudflare Workers Static Assets (assets only), the API on a Render free web service temporarily for Phases 2 to 4 (reassessment gate before Phase 5 and before real external-user functionality). Cross-origin access uses an exact-origin allowlist; CORS is never authentication; trusted proxy count defaults to 0 until established by controlled tests. Deployments happen only through one manual, approved GitHub Actions workflow. No paid service or usage-based billing may be activated without the user's explicit approval. Document 07's reference to "Vercel or approved static/web provider" is satisfied by this approval.
- **Downstream:** `/api/v1/health` returns `commit`; the frontend shows a demo-tier notice; a hosting decision gate is scheduled at the start of Phase 5.

### AM-11 - Repository sources are per user
- **Decision / ADR:** D-047 / ADR-0014. **Type:** Decides + Narrows.
- **Original text affected:** Doc 04 s2 (entity model: `REPOSITORY_ACCESS`) and s3.1 (`repository_access`/ownership mapping); Doc 03 s6.4 ("reuses an authorized existing source") and s13.3 (retry as a new attempt or a new execution); ADR-0005 clause 9 (usage endpoint).
- **Effective rule:** a repository source belongs to exactly one user (`owner_id`); there is no shared source or access table, and a source is reused only by its owner. A user retry is a new run linked to the failed one. The usage endpoint arrives with the submission endpoint, not in Phase 4.
- **Downstream:** Phase 6 adds the GitHub installation mapping to the per-user source.

### AM-12 - Job lifecycle, submission shape and readiness
- **Decision / ADR:** D-049 to D-056 / ADR-0015. **Type:** Decides + Narrows.
- **Original text affected:** Doc 04 s6.3 and s7.1 (analysis creation takes `repository_source_id`); Doc 04 s7.2 (job status fields); Doc 04 s6.1 and Doc 03 s11 (health and readiness); Doc 03 s12 (cancellation finalised by the API for queued jobs).
- **Effective rule:** in Phase 5 an analysis is submitted with `repository: {owner, name}` (Phase 6 replaces it with URL and picker input); the job status adds `attempt`, `max_attempts`, `retry_at`, `finished_at`, `kind` is internal; `/ready` may report an advisory check as `degraded` without failing; a cancel request never finalises a job in the API, the worker or supervisor does; `POST /analyses` and its retry answer 503 `SUBMISSION_UNAVAILABLE` unless the deployment enables them.
- **Downstream:** OpenAPI 0.2.0; frontend types; Phase 6 amends the submission body.

### AM-13 - Acquisition without a checkout; analysis submission shape
- **Decision / ADR:** D-058 / ADR-0016, ADR-0017. **Type:** Decides + Narrows.
- **Original text affected:** Doc 03 s3 and s8 ("temporary checkout"); Doc 03 s4.2 (callback carries installation context); Doc 04 s7.1 (request body); Doc 06 s9.
- **Effective rule:** a bare fetch, never a checkout. The installation id from GitHub's redirect is ignored. A submission is `repository: {url}` or `{github_repository_id}`; a commit is the full hash. Until Phase 7 a completed run means acquired and listed, and production refuses to enable submission.
- **Downstream:** OpenAPI 0.3.0; frontend types; Phase 7 reads from git's object store.

### AM-14 - Symbols and imports are stored in Phase 7; excerpt limits
- **Decision / ADR:** D-060 / ADR-0018. **Type:** Reorders + Decides.
- **Original text affected:** Doc 06 s10 and s11 (persisting results is Phase 8); ADR-0003 (limits left open).
- **Effective rule:** Phase 7 stores symbols, imports and excerpts in PostgreSQL and serves them with small read endpoints and a file view. Phase 8 keeps the graph projection and its API. Excerpt and row limits are those of ADR-0018.
- **Downstream:** migration `0005`; OpenAPI 0.4.0; Phase 8 starts from stored rows.

### AM-15 - Configuration, build and document files may be stored as text
- **Decision / ADR:** D-061 / ADR-0003 (exception). **Type:** Changes (data retention).
- **Original text affected:** ADR-0003 clause 1 (no whole files); D-011.
- **Effective rule:** as in the ADR-0003 exception: 8 KB per file, 1 MB per run, redacted; small files are kept whole. Source code is unchanged.
- **Downstream:** file excerpt endpoint; Phase 12 retrieval may use these excerpts.

### AM-16 - C and Shell join the analysed languages
- **Decision / ADR:** D-061 / ADR-0018 addendum. **Type:** Extends scope.
- **Original text affected:** Doc 01 s6, Doc 09 s4 (five initial languages).
- **Effective rule:** Python, JavaScript, TypeScript, Java, C++, **C and Shell (`.sh`)**, with the support levels in `LANGUAGE_SUPPORT.md`.

### AM-17 - The graph is built by its own job, on a local Neo4j
- **Decision / ADR:** D-063 / ADR-0019. **Type:** Changes (sequencing and hosting).
- **Original text affected:** Doc 03 s3 and s10 (projection before the analysis is finalised); ADR-0004 (meaning of "completed"); Doc 02 s16 and AM-10 (Neo4j AuraDB).
- **Effective rule:** core results complete and settle quota without the graph; a separate graph job projects, retries and repairs. Neo4j is Community Edition in Docker and CI; production has none. Graph nodes hold identifiers and kinds only.
- **Downstream:** migration `0007`; OpenAPI 0.6.0; Phase 9 and 10 read the graph API; Phase 12 graph retrieval must handle an unavailable graph.

