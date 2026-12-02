# ADR-0005: Access model, quotas and quota accounting

- **Status:** Accepted - approved by the user on 2026-12-01 (D-012, D-021, D-022). Clauses 1-6 were approved earlier; clauses 7-17 were approved on 2026-12-01 with Q1 = C2, Q2 = F2, Q3 = approved as drafted and Q4 = approved as drafted.
- **Date:** 2026-12-01
- **Phase:** decided in 0; implemented in 3, 4, 5, 6
- **Approval:** approved by the user (D-012, D-021, D-022)
- **Related:** SI-07; AM-03; FR-15, FR-16, FR-18, FR-19, AC-17; Doc 03 sections 5, 6, 13.3, 16; Doc 04 sections 3.1, 3.4, 8

## Context
The specification left the anonymous capability boundary, quota values and quota accounting undefined, and each document deferred to another (SI-07). You approved the access model and the default quota, then proposed an initial policy of your own on 2026-12-01 (rolling 24 hours; reopening free; re-analysis charged; deletion never refunds; infrastructure failures must not permanently consume quota; cancellation judged by whether substantive processing began; duplicates must not unnecessarily consume quota; configurable). The builder's earlier draft of clauses 7-12 was never reviewed. This revision compares both and flags every difference.

Tags used below: **[Approved]** (earlier decision), **[Consistent]** with your policy, **[Approved, Q1-Q4]** (approved on 2026-12-01 as the answer to that question). The unchosen alternatives are kept in section D as a record.

## Decision

### A. Access and defaults
1. **Registration is required** before any full repository analysis. There is **no anonymous full analysis and no anonymous metadata-only preview** (D-021). A public landing page, or a demo that uses pre-analyzed data of repositories whose use is permitted, may be considered later; it is not decided here. **[Approved]**
2. **Default quota: two new analyses per registered free user in a rolling 24-hour window,** configurable. **[Approved]** (D-012; the rolling window is also in your P-016 policy)
3. **Reopening a completed analysis does not consume quota.** **[Approved]**
4. **Explicit re-analysis counts as a new analysis,** even for the same commit. **[Approved]**
5. **Quotas are configuration,** read from one place, not hard-coded. **[Approved]**
6. **Single tier.** "Free user" is the only tier; no billing, plans or payment logic (PRD non-goal). Quota configuration is keyed by a tier name so a different value can be set later without code changes. **[Approved]**

### B. Enforcement
7. **Atomic reservation.** One analysis unit is reserved when a new run is accepted, in the same database transaction that creates the run, so concurrent requests cannot exceed the quota. **[Consistent]**
8. **Rolling window.** The quota counts reservations (net of refunds) in the last 24 hours; the window length is configurable. **[Consistent]**
9. **Append-only ledger.** Quota is computed from reservation and refund entries, not a mutable counter. Each entry carries a reason code; a refund can happen at most once per reservation; you can see your own entries through the usage endpoint. **[Consistent]** (mechanism)

### C. Outcome rules (clause 10)
| Outcome | Quota effect | Tag |
|---|---|---|
| Rejected at API validation (malformed, inaccessible, unsupported, over a detectable limit, quota exceeded) | No run is created; nothing charged | Consistent |
| Same idempotency key submitted again | Returns the same run; not charged again | Consistent |
| Identical request while an equivalent run is queued or running | Returns the existing run; not charged | Consistent |
| Identical request when an equivalent analysis already completed | The UI offers "open the existing analysis" and requires an explicit confirmation to re-analyze; confirmed, it is an explicit re-analysis and is charged (Doc 05 section 15 already asks for confirmation where quota is consumed) | Consistent |
| Duplicate queue delivery or worker redelivery | No effect | Consistent |
| Automatic retries (job attempts) within a run | No extra charge | Approved, Q4 |
| Platform failure (internal error, dependency outage, worker crash, retry budget exhausted on transient errors) | **Refunded in full.** I read "should not permanently consume quota" as "the reservation is released" | Consistent |
| Cancelled | Refunded if cancelled before `parsing` begins; charged once `parsing` begins | Approved, Q1 (C2) |
| Failed for repository or access conditions, or because a resource limit was exceeded | Refunded if it fails before `parsing` begins; charged if it fails after `parsing` begins. Platform failures are always refunded | Approved, Q2 (F2) |
| Core analysis completed but the graph projection degraded or failed | Charged (a core result was delivered); graph repair is free | Approved, Q4 |
| User retry of a platform-failed run | Re-reserves the refunded unit; rejected if quota is exhausted at that moment. A charged failure gets no retry button; the user submits a re-analysis | Approved, Q4 |
| Reopening, search, viewing, graph repair, deletion | Free. **Deleting an analysis never refunds quota** | Consistent |

11. **Concurrency limits** (maximum active runs per user and globally) are separate from the daily quota and configurable; values are set in Phase 5 after resource tests. **[Approved, Q4]**
12. **AI usage** is metered separately (Phase 12); no AI quota numbers are decided here. **[Approved, Q4]**

### D. Resolution of the differences (approved)
**D1 - Cancellation: C2 approved.** Cancelling before substantive processing is refunded; after, charged. "Substantive processing" begins when the pipeline enters the `parsing` stage, after acquisition and inventory. Cancelling while queued, acquiring or in inventory is refunded; cancelling during parsing or later is charged. *Not chosen: C1, refund only before a worker claims the run.*

**D2 - Failures that are not the platform's fault: F2 approved.** Before `parsing` begins these failures are refunded; after, charged. Platform failures are always refunded. *Not chosen: F1 (refund repository/access failures after claim, charge resource-limit failures after acquisition began) and F3 (charge every non-platform failure after claim).*

Resulting single rule: **before parsing, refunded; after parsing begins, charged; platform faults are always refunded.**

### E. Abuse handling (approved as drafted, Q3)
13. **Submission rate limits** on analysis-creating endpoints, per user and per IP, independent of quota. **[Approved, Q3]**
14. **Refund cap:** user-caused refunds (cancellations and early failures under C2/F2) are capped per window (configurable); beyond the cap they are charged. Platform-failure refunds are never capped. This blocks repeated start-then-cancel cycles that would consume clone bandwidth for free. **[Approved, Q3]**
15. **Concurrency caps** per user and globally (clause 11), enforced at submission. **[Approved, Q3]**
16. **Cooldown for repeated permanent failures** on the same source (configurable), so a user cannot hammer the system with a repository that cannot succeed. **[Approved, Q3]**
17. **Account protection:** require email verification at sign-up if the authentication provider supports it (to verify in Phase 3); the ability to suspend an account by configuration or administrator action; quota-configuration changes are audited and apply only to new reservations. Registration-gated quotas are only as strong as account creation. **[Approved, Q3]**

## Alternatives considered
- **Calendar-day quota:** simpler to explain, but has a midnight reset loophole and depends on a time zone; you already specified rolling.
- **Mutable counter:** simple, but loses audit history and hides refund bugs.
- **Charge every failure, or refund every failure:** the first punishes platform faults; the second invites abuse. The single `parsing` boundary (approved) is a middle path.
- **Anonymous analysis with tight limits:** rejected by you.

## Consequences and downstream implications
- **Phase 3:** sign-in is required before any analysis feature; look at sign-up protections (clause 17).
- **Phase 4:** a `usage_events` ledger with reason codes, idempotency keys, run-to-reservation link, tier-keyed quota configuration.
- **Phases 5-6:** refund logic hangs off job outcomes and the `parsing` boundary; duplicate detection needs a normalized request key.
- **Specification amendments:** PRD FR-16 and section 15.14, Doc 03 section 5, Doc 04 sections 3.1 and 8, Doc 05 section 5 are narrowed (AM-03). Acceptance criterion AC-17 is read as "anonymous users cannot analyze; registered limits are enforced".
- **Tests required:** quota under concurrent submissions; each row of the outcome table; the `parsing` boundary; idempotent refund; refund cap; rolling-window boundary; deletion does not refund.

## Verification
Phase 4 (ledger and constraints), Phase 5 (job-outcome rules), Phase 6 (validation and duplicates), Phase 13 (concurrency and abuse tests).

## Affected artifacts
`docs/tracking/SPEC_AMENDMENTS.md` (AM-03); traceability FR-16, FR-19, AC-17.
