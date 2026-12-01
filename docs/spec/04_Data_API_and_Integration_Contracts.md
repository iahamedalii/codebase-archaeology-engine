# 04 — Data, API & Integration Contracts

**Project:** GitHub Codebase Archaeology Engine  
**Status:** Baseline contract; implementation must reconcile actual schemas with this document through approved ADRs.  
**Purpose:** Define canonical entities, ownership, persistence responsibilities, API shape, integration contracts and cross-store rules. This is a conceptual contract; exact migration-generated columns and OpenAPI schemas must be committed and kept in sync.

## 1. Contract principles

- PostgreSQL is the authoritative application store.
- Neo4j is a projection of analysis-scoped graph facts, with rebuild/repair supported from PostgreSQL persisted results.
- Redis is ephemeral coordination/queue/cache infrastructure; no essential application record exists only in Redis.
- All externally visible IDs are opaque, stable and non-sequential where practical; UUIDs are an acceptable baseline.
- Every resource access is authorized on the server. IDs alone are not authorization.
- API is versioned (`/api/v1`), JSON-based and documented with OpenAPI.
- All analysis records identify source, resolved commit, configuration, engine version, status and coverage.
- Data contracts should be typed, validated, explicit about optional fields and pagination, and avoid leaking raw secrets/provider payloads.

## 2. Conceptual entity model

```mermaid
erDiagram
 USER ||--o{ REPOSITORY_ACCESS : has
 REPOSITORY_SOURCE ||--o{ ANALYSIS_RUN : analyzed_as
 USER ||--o{ ANALYSIS_RUN : owns_or_requests
 ANALYSIS_RUN ||--o{ JOB_ATTEMPT : executes
 ANALYSIS_RUN ||--o{ FILE_RECORD : contains
 ANALYSIS_RUN ||--o{ SYMBOL_RECORD : contains
 ANALYSIS_RUN ||--o{ DEPENDENCY_RECORD : contains
 ANALYSIS_RUN ||--o{ FINDING_RECORD : contains
 ANALYSIS_RUN ||--o{ HISTORY_RECORD : contains
 ANALYSIS_RUN ||--o{ GRAPH_PROJECTION : projected
 USER ||--o{ CONVERSATION : owns
 ANALYSIS_RUN ||--o{ CONVERSATION : scoped_to
 CONVERSATION ||--o{ MESSAGE : contains
 USER ||--o{ USAGE_RECORD : consumes
```

### 2.1 Canonical concepts

| Concept | Definition | Identity/constraints |
|---|---|---|
| User/account | Application account resolved from Supabase Auth | Local UUID + auth provider subject; never trust body-supplied user ID |
| GitHub installation | App installation/account and scoped authorization mapping | Installation ID, account type/ID; secrets protected |
| Repository source | Logical source repo, host, owner/name, source mode and connection | Canonical host/repo identifier; URL normalized |
| Analysis run | A particular execution over a resolved revision/configuration | UUID, repository source, requested target, commit hash, engine/config version |
| Job attempt | Worker execution attempt/lifecycle record | UUID, analysis ID, attempt number, timestamps, status |
| Snapshot/result set | Persisted data derived from a commit in one run | Analysis-scoped IDs; not overwriteable |
| File record | Inventory/extracted file data | Stable within analysis; path normalization |
| Symbol record | Function/class/method/module symbol | Analysis-scoped stable symbol ID, qualified name, source location |
| Dependency record | File/module dependency relation | Analysis-scoped source/target IDs, relation type, evidence |
| Finding | Potential issue or inference (cycle, unused candidate, boundary crossing) | Finding ID, kind, evidence, confidence/limitations |
| Graph projection | Projection status/version and graph namespace | Analysis ID, projection version, state, counts/invariants |
| Conversation/message | AI conversation scoped to user and analysis | Ownership, snapshot scope, message order, provider/model metadata |
| Usage record | Analysis quota or AI usage event | User/session, run/message, idempotency key, usage units, outcome |
| Cleanup record | Retryable deletion/cleanup lifecycle | Target namespace/workspace, status, timestamps |

## 3. PostgreSQL domain groups

Exact schema is designed and migrated by implementation phases; use normalized relations where practical and avoid giant denormalized JSON blobs for core queryable records.

### 3.1 Identity and access
- `users` or equivalent local account table: UUID, auth subject, status, timestamps, minimal profile.
- `github_installations`: installation ID, owning account, account type, status, granted repository permissions, encrypted credential/key reference (not raw key in ordinary row), timestamps.
- `repository_sources`: host, provider repo ID, owner/name, canonical URL, source type, installation mapping where applicable, access status.
- `repository_access`/ownership mapping: user/installation/session to source; server-side authorization scope.
- anonymous sessions: random identifier, expiry, rate-limit metadata, no unnecessary fingerprinting.

### 3.2 Analysis and jobs
- `analysis_runs`: run ID, source ID, owner/requester/session, requested revision, resolved commit, branch/tag metadata, engine version, config version/config snapshot, status, coverage summary, timestamps, quota event ID, deletion state.
- `jobs`/`job_attempts`: attempt ID, run ID, state, stage, attempt number, claim/lease/heartbeat, cancellation request, retry metadata, sanitized error code, correlation ID.
- durable dispatch/outbox record where required: job ID, event type, dispatch status and attempts. This closes the database-to-queue failure gap without assuming atomic Redis/Postgres writes.

### 3.3 Persisted analysis results
- File inventory: normalized relative path, size, file type, detected language, exclusion state/reason, parser coverage.
- Module/file facts: module identifiers, package/import metadata, source ranges.
- Symbols: type, qualified name, signature when extracted, file ID, range, parent, identifier confidence, extraction coverage.
- Dependencies: source and target identifiers, dependency kind, evidence/location, resolution state.
- Calls/containment/relationships: typed relations with evidence; avoid claiming complete call graph where dynamic behavior makes it incomplete.
- Findings: kind, severity/impact heuristic if used, confidence, explanation, evidence references, limitations, finding algorithm version.
- Metrics: definitions/version, per-file/per-module and repository summary.
- History: commit metadata and change summaries within configured bounds; author data minimized.
- Coverage/exclusion/error records: explicit support state and stage errors.

### 3.4 AI and usage
- Conversations: user, analysis ID, title/created time, deletion state.
- Messages: role, content, ordered timestamp, model/provider, prompt version, bounded reference IDs, usage fields, failure state; avoid retaining full source context by default.
- Usage: analysis quota events and AI usage events, deduplicated by idempotency key; token counts may be absent if provider doesn't expose them.
- Audit/security event metadata: only necessary event information; sensitive content excluded.

## 4. Neo4j graph contract

### 4.1 Namespace
Every node and relationship belongs to one `analysis_id` unless an explicit future cross-analysis graph is introduced. A graph projection must not accidentally join nodes from unrelated users/runs.

### 4.2 Candidate node types
- `Analysis`/namespace node (optional if run ID is carried on all nodes)
- `File`, `Module`, `Class`, `Function`, `Method`, `Package`, `Symbol`
- `Finding` where graph traversal through findings is useful

### 4.3 Candidate relationship types
- `IMPORTS`, `DEPENDS_ON`, `CONTAINS`, `DEFINES`, `CALLS` (only when extracted with adequate support), `REFERENCES`, `AFFECTS`, `MEMBER_OF`, `CROSSES_BOUNDARY`
- Relationship types and direction must be documented and stable. Do not encode user-controlled strings as Cypher identifiers.

### 4.4 Graph constraints and projection
- Stable node identity: `(analysis_id, entity_type, entity_id)` or equivalent unique constraints.
- Relationship identity/evidence strategy must prevent duplicate edges on retry.
- Create constraints/indexes during documented setup/migration.
- Graph query endpoints enforce limits (depth, nodes, edges, time) and use parameterized Cypher.
- Graph write state is tracked in PostgreSQL. Projection may be rebuildable.
- Deletion removes graph nodes/relationships for the analysis namespace with a bounded, repeatable cleanup operation.

## 5. Redis contract

- RQ queue/worker coordination and job dispatch.
- Temporary locks/leases only when necessary and with expiry.
- Rate-limit buckets and short-lived caching where justified.
- No canonical user, repository, job, analysis, quota or result state solely in Redis.
- Redis key names are namespaced by environment and purpose; expiration is explicit for ephemeral keys.
- Queue payloads should be minimal (IDs and safe configuration references), not source archives, credentials or huge analysis objects.
- RQ retry/timeout configuration and worker shutdown behavior are documented and tested.

## 6. API conventions

### 6.1 Base and headers
- Base path: `/api/v1`.
- Content type: JSON for ordinary request/response bodies.
- Auth: bearer Supabase access token for registered-user endpoints; anonymous session mechanism explicitly designed and limited.
- Correlation: accept or generate a safe request correlation ID; return it in responses and logs.
- Idempotency: supported on expensive submit/AI write operations where appropriate via `Idempotency-Key` or an equivalent documented mechanism.
- Time: UTC ISO-8601 timestamps.
- Error envelope: stable code, safe message, details only when safe, correlation ID; never raw stack trace or credential.

### 6.2 Example error envelope

```json
{
  "error": {
    "code": "REPOSITORY_ACCESS_DENIED",
    "message": "The connected GitHub installation cannot access this repository.",
    "details": null,
    "correlation_id": "opaque-correlation-id"
  }
}
```

### 6.3 Pagination
Use a consistent cursor-based or bounded pagination scheme for lists. Cursor is opaque and scoped; maximum page size is enforced. Sorting must be deterministic. Graph expansion uses separate bounded parameters and not generic unbounded pagination.

## 7. Endpoint catalogue (initial contract)

Exact path/verb and response schema must be generated in OpenAPI and may be refined by Document 06 implementation ADRs, but the following resources must exist conceptually.

| Area | Endpoint family (illustrative) | Responsibility |
|---|---|---|
| Auth/account | `/users/me` | Current account and app-level profile/status |
| GitHub | `/github/installations`, `/github/install-url`, `/github/callback`, `/github/repositories` | Connection, installation status, scoped repository listing |
| Repository | `/repositories`, `/repositories/{id}` | Source record and access details |
| Analysis | `/analyses`, `/analyses/{id}`, `/analyses/{id}/rerun` | Create run, inspect persisted result, explicit re-analysis |
| Jobs | `/jobs/{id}`, `/jobs/{id}/cancel` | Status, cancellation, progress and sanitized error |
| Structure | `/analyses/{id}/structure` | Overview, directories/modules and coverage |
| Files | `/analyses/{id}/files`, `/files/{file_id}` | Inventory and bounded file detail/excerpts |
| Symbols | `/analyses/{id}/symbols`, `/symbols/{symbol_id}` | Search/detail and relationships |
| Dependencies | `/analyses/{id}/dependencies` | Dependency lists, reverse dependency and bounded query |
| Graph | `/analyses/{id}/graph`, `/graph/expand` | Graph overview and contextual expansion |
| Findings | `/analyses/{id}/findings` | Cycles, unused candidates, architecture findings and evidence |
| History | `/analyses/{id}/history` | Bounded history and evolution view |
| Search | `/analyses/{id}/search` | Scoped full-text/symbol/file/finding search |
| AI | `/analyses/{id}/conversations`, `/conversations/{id}/messages` | Create/read conversation and submit question |
| Usage | `/usage` | Quota and usage status |
| Delete | resource deletion endpoints | User-controlled lifecycle and cleanup |
| Health | `/health`, `/ready` | Process health versus dependency readiness |

### 7.1 Analysis creation request (illustrative)

```json
{
  "repository_source_id": "uuid",
  "revision": {"type": "default_branch"},
  "configuration": {"history_depth": "bounded-default"}
}
```

- The request must be validated against supported revision types.
- Configuration fields are allowlisted and bounded; never accept worker commands, executable paths or arbitrary URLs.
- Revision examples: `default_branch`, `branch` with name, `tag` with name, `commit` with hash.
- Response is `202 Accepted` (or equivalent asynchronous acceptance) with analysis ID, job ID, status resource URL and current state.
- Commit hash is recorded when resolved, not fabricated in the acceptance response.

### 7.2 Job status (illustrative)

```json
{
  "id": "job-uuid",
  "analysis_id": "analysis-uuid",
  "state": "running",
  "stage": "parsing",
  "progress": null,
  "cancel_requested": false,
  "started_at": "2026-01-01T00:00:00Z",
  "updated_at": "2026-01-01T00:00:00Z",
  "failure": null
}
```

`progress` is optional and must be null when a trustworthy percentage is unavailable. Stage names are contract-controlled and not arbitrary worker strings.

### 7.3 Cancellation
- Cancellation endpoint is idempotent.
- Authorization is required.
- Response represents `cancel_requested` or an already terminal outcome; it must not claim cancellation is complete until the worker finalizes.
- Cancellation of a queued job may transition directly to cancelled after queue coordination.

### 7.4 AI request/response
- Request includes analysis ID (explicit scope), conversation ID or create intent, user message and optional safe client metadata.
- Server controls model, provider, retrieval, prompt and context.
- Response includes message ID, text, evidence/reference objects, model metadata as appropriate, usage (if available), and limitations.
- The client cannot choose arbitrary system prompt, provider API key, graph query, model tool or context source.
- Reference object should include stable `file_id`/`symbol_id`, display path/name and source location when available; validation occurs before response.

## 8. Authorization matrix (minimum)

| Resource/action | Anonymous | Registered owner | Other registered user |
|---|---|---|---|
| Public repository preview | Limited | Allowed under quota | Allowed under quota |
| Private repository acquisition | No | Only with valid scoped GitHub installation/access | No, unless explicit authorized sharing is later implemented |
| Saved analysis | Limited temporary access | Yes | No |
| Re-analysis | Limited or unavailable | Yes, quota permitting | No |
| Graph/search/findings | Limited preview | Yes within analysis scope | No |
| AI assistant | Limited/unavailable | Yes, usage policy | No |
| Cancel own job | Only own anonymous session | Yes | No |
| Delete own analysis | Limited expiry behavior | Yes | No |
| GitHub installation settings | No | Owner/authorized account | No |

All entries are enforced server-side. UI hiding is not enforcement.

## 9. Cross-store consistency and recovery contract

### 9.1 PostgreSQL to queue
- Job row and dispatch intent are committed durably.
- Queue publication can fail after DB commit; dispatcher/recovery detects pending dispatch.
- Duplicate publication is acceptable only if worker claim is guarded/idempotent.

### 9.2 PostgreSQL to Neo4j
- Persist result records before/alongside projection according to the staged pipeline; source of truth for rebuild is PostgreSQL.
- Graph projection state and error are persisted.
- Projection retries use stable identifiers and idempotent operations.
- API must not silently serve an incomplete graph as complete.

### 9.3 Deletion
- Deletion requests create durable cleanup intent.
- PostgreSQL and graph deletion are independently retryable.
- Temporary workspaces and external connection artifacts are handled in bounded cleanup.
- Completed deletion is recorded only after required targets are confirmed removed or policy-defined retention exceptions are recorded.

## 10. External integration contracts

### 10.1 Supabase Auth
- Validate session/token on server.
- Store only minimal local identity mapping.
- Use configured provider callbacks and app redirect allowlists.
- Auth provider login (GitHub OAuth App) is separate from GitHub App repository installation.

### 10.2 GitHub App
- Repository permission scope initially: Contents read and Metadata read, subject to official documentation and feature needs.
- Private-key secret stored in provider secret manager/environment, never source control.
- Installation token minted server-side, short-lived and never logged.
- Validate callback state and installation context.
- Rate-limit API/Git operations, respect retry headers and distinguish access errors.
- Webhooks optional; if introduced, validate signature and delivery idempotency.

### 10.3 xAI provider
- Provider adapter isolates vendor-specific API calls, model identifier, reasoning configuration, token accounting and error mapping.
- API key is server-side only.
- Model ID is configured, not hard-coded in multiple modules.
- Request payload includes only selected, bounded analysis context.
- Disable external tools (web/X/code execution) unless a feature is separately approved; initial repository assistant uses only application-supplied context.
- Store prompt/version/model/usage metadata and references; minimize raw source payload retention.
- Use bounded retries and backoff for 429/5xx, timeout, cancellation and user-friendly errors.

### 10.4 Integration error mapping

| External condition | API/worker outcome | Retry? |
|---|---|---|
| GitHub 401/403 permission | Access denied/permission changed; sanitized | No unless auth refresh/approval resolves |
| GitHub rate limit | Retryable stage with reset/backoff | Yes, bounded |
| Git fetch transient failure | Retryable acquisition error | Yes, bounded |
| Supabase invalid/expired token | 401; user re-authenticates | No automatic request retry |
| Redis unavailable | Dispatch/worker readiness failure; recover from durable state | Yes via recovery |
| PostgreSQL unavailable | Fail readiness/operation; no authoritative write claim | Yes if safe |
| Neo4j unavailable | Graph projection degraded/retryable; PostgreSQL result retained | Yes, bounded |
| xAI 429 | AI-specific rate-limited message | Bounded backoff |
| xAI timeout/5xx | AI provider error, conversation retry action | Bounded retry |
| xAI invalid response | Provider failure, no fabricated answer | Limited retry if safe |

## 11. Security and data rules

- Never place secret values in OpenAPI, examples, logs, errors, screenshots or builder documents.
- Parameterize SQL and Cypher; validate query inputs and allowlist graph filters.
- Path and source excerpt access is analysis-scoped; normalize paths and reject traversal.
- Protect against SSRF, redirect abuse, DNS rebinding, archive extraction path traversal, symlink escapes and resource exhaustion.
- Treat source content as untrusted and AI prompt-injection material.
- Avoid executing repository content or package manager hooks.
- Limit payload size, graph depth, source excerpt length, request size, concurrency and query time.
- Record minimal personal data and provide deletion/retention policy.

## 12. Contract verification

- OpenAPI is generated/maintained and committed; frontend types derive from it or are checked against it.
- Integration tests validate request/response shape and authorization.
- Schema migrations are reviewed and tested forward; rollback or forward-recovery is documented.
- Graph schema constraints and projection invariants are testable.
- Redis queue messages are versioned and contain only minimal safe fields.
- Contract changes require an ADR, migration, test updates, docs and compatibility analysis.

## 13. Reference verification basis

Current provider documentation was checked as a baseline, not as a guarantee of future UI labels or availability. Re-verify during setup/implementation:

- GitHub App registration, callback URL and token flow: https://docs.github.com/en/apps/creating-github-apps/registering-a-github-app and https://docs.github.com/en/apps/creating-github-apps/authenticating-with-a-github-app/generating-a-user-access-token-for-a-github-app
- Supabase GitHub sign-in configuration: https://supabase.com/docs/guides/auth/social-sign-in/auth-github
- xAI model and API references: https://docs.x.ai/developers/models and https://docs.x.ai/developers/rest-api-reference/inference/models
- Neo4j Aura: https://neo4j.com/docs/aura/

Provider-specific names, quotas, API versions, pricing and limits are intentionally not treated as permanent contract values.
