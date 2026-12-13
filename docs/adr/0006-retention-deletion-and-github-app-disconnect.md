# ADR-0006: Retention, deletion and GitHub App disconnect

- **Status:** Accepted for the semantics you approved (D-013); numeric defaults are configuration to be set after resource tests
- **Date:** 2026-12-01
- **Phase:** decided in 0; implemented in 4, 5, 6, 8; verified in 13
- **Approval:** approved by user (D-013)
- **Related:** SI-08; AM-04; FR-18, FR-20, NFR-06; PRD section 15.17; Doc 03 section 17; Doc 04 section 9.3

## Context
The specification requires a documented retention and deletion policy and says the effect of revoking repository access "must be clearly disclosed and approved" (SI-08).

## Decision (approved)
1. **Temporary repository clones are always cleaned up:** on success, failure, cancellation and recovery, plus an age-based sweeper for orphans.
2. **Persisted analyses are kept until a documented deletion event,** not forever by accident. Deletion events are: the user deletes an analysis, deletes a repository record (which includes all its analyses), or deletes their account.
3. **Disconnecting or uninstalling the GitHub App revokes future access but does not delete persisted analyses** unless the user chooses deletion. After disconnect, new acquisition for those repositories fails safely, and the owner can still open and delete the saved analyses. The app tells the user this clearly and offers deletion.
4. **Deleting an analysis or repository triggers cleanup across every store:** PostgreSQL result rows, source snippets, conversations and references, the Neo4j projection, caches and any workspace remnants. Each store is cleaned by an independently retryable step recorded as a durable cleanup intent, and completion is recorded only after each target is confirmed removed.
5. **Data inventory:**

| Data | Store | Kept until | Removed by |
|---|---|---|---|
| Temporary clone/workspace | Worker disk | Job reaches a terminal state | Job cleanup; age-based sweeper; recovery |
| Analysis records (files, symbols, dependencies, findings, history, metrics, coverage) | PostgreSQL | User deletes analysis, repository or account | Deletion cleanup |
| Source snippets (ADR-0003) | PostgreSQL | With the analysis | Deletion cleanup |
| Graph projection | Neo4j | With the analysis | Bounded, repeatable namespace cleanup |
| Conversations, messages, references | PostgreSQL | With the analysis | Deletion cleanup |
| Caches and keys derived from an analysis | Redis | Explicit TTL | Invalidation on deletion; TTL |
| Quota ledger entries | PostgreSQL | The quota window plus a short audit period, with no repository content | Purge job. **Deleting an analysis does not refund quota** |
| GitHub installation mapping and any encrypted credential material | PostgreSQL | Until disconnect or uninstall | Disconnect cleanup. Installation tokens are minted on demand and not stored beyond their short lifetime |
| Cleanup records (tombstones) | PostgreSQL | Until cleanup is confirmed plus a short audit period | Purge job |
| Logs | Provider logs | Provider retention | Never contain source, tokens or keys |

6. While a deletion is pending, the resource is hidden from the user and unreachable through the API.
7. **Anonymous data:** no anonymous analyses exist initially (ADR-0005), so no anonymous expiry policy is needed now.
8. **Numbers** (sweeper age, cleanup retry limits, optional maximum analyses per user, ledger audit period) are configuration, set in Phases 5-6 and 13.
9. **Disclosure:** an in-app privacy notice states what is stored (including snippets), how long, how to delete, and what is sent to the AI provider. It is required before private repositories (Phase 6) and AI (Phase 12).

## Alternatives considered
- **Delete derived analyses automatically on revocation:** safest for source privacy, but destroys user-owned work and was not what you chose.
- **Time-based expiry of all analyses:** adds surprise data loss.
- **Soft-delete only:** leaves data in place after the user asked for deletion.

## Consequences and downstream implications
- **Phase 4:** cleanup-intent (tombstone) tables, cascading foreign keys, the quota ledger kept separate from deletable data.
- **Phase 5:** worker job types for cleanup and sweeping; recovery covers interrupted deletions.
- **Phase 6:** the sweeper for temporary clones; disconnect handling; the privacy notice.
- **Phase 8:** Neo4j namespace cleanup; deletion tests across stores.
- **Account deletion and the Supabase identity (decided 2026-12-12, D-046):** deleting an account deletes the `app.users` record **and** the Supabase Auth identity. Each is an independently retryable cleanup step. Deleting the identity needs a Supabase secret key on the server; the ADR that adds the feature must design where that key lives and what it may do, and you approve it before it is added.
- **Residual exposure to disclose:** deleted data can persist in provider backups according to each provider's own policy. Neo4j Free backup behavior is documented inconsistently (SI-14).
- **A private-source side effect you accepted:** after disconnect, snippets from private repositories remain stored until the user deletes them.
- **Tests required:** cascade across all stores; retry of a partially failed deletion; no access during pending deletion; disconnect leaves analyses intact; no quota refund on delete.

## Verification
Phase 8 (cross-store deletion), Phase 13 (reconciliation and recovery tests), Phase 6 (clone cleanup and disconnect behavior).

## Affected artifacts
Doc 03 section 17, PRD section 15.17, Doc 04 section 9.3 (defined, see AM-04).
