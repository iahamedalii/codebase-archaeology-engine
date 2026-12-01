# ADR-0005: Access model, quotas and quota accounting

- **Status:** Proposed - **not final.** Clauses 1-6 are approved (D-012, D-021). Clauses 7-17 await your decision (P-016); nothing in them is silently finalized. Where this draft differs from your proposed policy, both versions are shown (section D).
- **Date:** 2026-12-01
- **Phase:** decided in 0; implemented in 3, 4, 5, 6
- **Approval:** requested for clauses 7-17 (P-016)
- **Related:** SI-07; AM-03; FR-15, FR-16, FR-18, FR-19, AC-17; Doc 03 sections 5, 6, 13.3, 16; Doc 04 sections 3.1, 3.4, 8

## Context
The specification left the anonymous capability boundary, quota values and quota accounting undefined, and each document deferred to another (SI-07). You approved the access model and the default quota, then proposed an initial policy of your own on 2026-12-01 (rolling 24 hours; reopening free; re-analysis charged; deletion never refunds; infrastructure failures must not permanently consume quota; cancellation judged by whether substantive processing began; duplicates must not unnecessarily consume quota; configurable). The builder's earlier draft of clauses 7-12 was never reviewed. This revision compares both and flags every difference.

Tags used below: **[Approved]**, **[Consistent]** with your policy, **[Differs]** from your policy (decision needed), **[Not in your policy]** (please confirm), **[New proposal]**.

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
| Automatic retries (job attempts) within a run | No extra charge | Not in your policy |
| Platform failure (internal error, dependency outage, worker crash, retry budget exhausted on transient errors) | **Refunded in full.** I read "should not permanently consume quota" as "the reservation is released" | Consistent |
| Cancelled | See D1 | **Differs** |
| Failed for repository or access conditions, or because a resource limit was exceeded | See D2 | **Differs** |
| Core analysis completed but the graph projection degraded or failed | Charged (a core result was delivered); graph repair is free | Not in your policy |
| User retry of a platform-failed run | Re-reserves the refunded unit; rejected if quota is exhausted at that moment. A charged failure gets no retry button; the user submits a re-analysis | Not in your policy |
| Reopening, search, viewing, graph repair, deletion | Free. **Deleting an analysis never refunds quota** | Consistent |

11. **Concurrency limits** (maximum active runs per user and globally) are separate from the daily quota and configurable; values are set in Phase 5 after resource tests. **[Not in your policy]**
12. **AI usage** is metered separately (Phase 12); no AI quota numbers are decided here. **[Not in your policy]**

### D. Where this draft differs from your policy
**D1 - Cancellation.** You want cancellation judged by whether substantive processing has begun. The delivered draft used a coarser line.
- **C1 (as delivered):** refunded if cancelled before a worker claims the run; charged once a worker has claimed it.
- **C2 (follows your wording; recommended):** refunded if cancelled before substantive processing; charged after. Define "substantive processing" as the point where the pipeline enters the `parsing` stage, after acquisition and inventory. Cancelling during queued, acquiring or inventory is refunded; during parsing or later is charged.

**D2 - Failures that are not the platform's fault.** Your policy only says infrastructure failures must not permanently consume quota.
- **F1 (as delivered):** failures from repository or access conditions after claim (permission revoked mid-run, unsupported target) are refunded; exceeding a resource limit after acquisition began is charged.
- **F2 (recommended):** the same boundary as D1. Before `parsing` begins these failures are refunded; after, charged. Platform failures are always refunded.
- **F3 (strictest):** charge every non-platform failure after a worker claims the run.
- Choosing C2 and F2 gives one easy-to-explain rule: **before parsing, refunded; after parsing begins, charged; platform faults are always refunded.**

### E. Abuse handling (new; not in the delivered draft)
13. **Submission rate limits** on analysis-creating endpoints, per user and per IP, independent of quota. **[New proposal]**
14. **Refund cap:** user-caused refunds (cancellations and early failures under C2/F2) are capped per window (configurable); beyond the cap they are charged. Platform-failure refunds are never capped. This blocks repeated start-then-cancel cycles that would consume clone bandwidth for free. **[New proposal]**
15. **Concurrency caps** per user and globally (clause 11), enforced at submission. **[New proposal]**
16. **Cooldown for repeated permanent failures** on the same source (configurable), so a user cannot hammer the system with a repository that cannot succeed. **[New proposal]**
17. **Account protection:** require email verification at sign-up if the authentication provider supports it (to verify in Phase 3); the ability to suspend an account by configuration or administrator action; quota-configuration changes are audited and apply only to new reservations. Registration-gated quotas are only as strong as account creation. **[New proposal]**

## Alternatives considered
- **Calendar-day quota:** simpler to explain, but has a midnight reset loophole and depends on a time zone; you already specified rolling.
- **Mutable counter:** simple, but loses audit history and hides refund bugs.
- **Charge every failure, or refund every failure:** the first punishes platform faults; the second invites abuse. The single `parsing` boundary is a middle path.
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
