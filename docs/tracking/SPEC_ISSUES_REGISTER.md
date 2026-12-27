# Specification issues register

Updated 2026-12-01 (three times) with the user's decisions (see `../DECISION_LOG.md`). Produced in Phase 0 by cross-referencing all ten documents plus the environment and provider checks. These are **conflicts, gaps and risks** - not redesigns. Nothing here changes the approved architecture or scope; where a decision is the user's, it is listed in `../DECISION_LOG.md`. Per Document 08 section 2, none of these has been silently resolved in code.

Fields: **Sources** (where in the spec), **Finding**, **Impact**, **Proposed resolution**, **Needed by** (latest phase gate), **Decider** (user = approval required; builder = delegated, recorded as ADR), **Status**.

Priority guide: items needed by Phase 0-2 first; items that shape the data model (SI-05, SI-06, SI-07, SI-08, SI-09) are the most consequential.

---

## State at 2026-12-01 (after your Phase 0 decisions)

| ID | State | Basis |
|---|---|---|
| SI-01 | resolved | D-023: the missing document's content is covered by Doc 04 s10, Doc 07 s4, Doc 06 s19 and the provider checklist |
| SI-02 | resolved | D-018: ADR-0001 approved |
| SI-03 | resolved | D-017 / AM-07 / ADR-0007: no component or icon library in Phase 1; tokens clear Tailwind defaults; Radix primitives if needed later |
| SI-04 | resolved | D-042: minimal DB baseline pulled into Phase 3 (ADR-0013) |
| SI-05 | resolved | D-010 / ADR-0003 / AM-01 |
| SI-06 | resolved | D-011 / ADR-0004 / AM-02 |
| SI-07 | resolved | D-012, D-021, D-022 / ADR-0005 (accepted) / AM-03 |
| SI-08 | resolved | D-013 / ADR-0006 / AM-04; numeric defaults are configuration; deleting the Supabase identity with the account: yes (D-046) |
| SI-09 | open | P-012 |
| SI-10 | open | P-012 |
| SI-11 | narrowed | Narrowed by D-010 (AM-01): no search over whole-file bodies; confirm at Phase 10 design |
| SI-12 | decided | D-014 / AM-05: validation is mandatory; design ADR at start of Phase 6 (P-013); done in ADR-0016 |
| SI-13 | decided (Phase 2 evaluation done; Phase 5 gate open) | D-015 / AM-06, superseded in part by D-029 to D-034 / AM-10: free hosting for Phases 2 to 4, reassessment before Phase 5; worker host still to be decided with measured RAM |
| SI-14 | decided | D-016 / AM-06: keep Neo4j; design obligations recorded; capacity evaluated at deployment Phase 8: local Community Neo4j, per-run budget 100,000 nodes / 150,000 relationships (ADR-0019). |
| SI-15 | open | Informational; connection budget in Phase 5 |
| SI-16 | partly resolved | Phase 1 verified npm/PyPI versions and GitHub Actions facts (ADR-0008); Phase 2 verified Render, Cloudflare, GitHub Environments, Vercel, Fly.io terms (ADR-0010); Supabase, Redis, Neo4j and xAI are verified in the phase that needs them |
| SI-17 | partly answered | D-007/D-026: Docker 29.2.1 ran `hello-world`; `docker info` after start not re-run; sandbox still has no Docker (TE-018) Phase 8: the sandbox cannot run Neo4j; the real-Neo4j tests run on your machine and CI (KI-56). |
| SI-18 | resolved | D-019 / ADR-0002 (ZIP workflow, user-owned Git) / AM-09 |
| SI-19 | interpretation recorded | Builder interpretation in the traceability matrix |
| SI-20 | open | Resolved per owning phase through OpenAPI |

---

### SI-01 - Referenced "Integration Strategy & Dependency Map" document does not exist
- **Sources:** PRD section 14 lists eight companion specs including an "Integration Strategy & Dependency Map"; the package has no such file, and the PRD's numbering differs from the file numbering.
- **Finding:** Integration content is spread across Doc 04 section 10 (contracts), Doc 07 section 4 (setup sequence) and Doc 06 section 19 (setup checkpoints).
- **Impact:** Low. Risk is only that a reader expects a document that is not there.
- **Proposed resolution:** Treat those three sections as the integration strategy; `../setup/PROVIDER_CHECKLIST.md` serves as the dependency map and is kept current.
- **Needed by:** Phase 0. **Decider:** user (acknowledge). **Status (2026-12-01): RESOLVED** - D-023: the missing document's content is covered by Doc 04 s10, Doc 07 s4, Doc 06 s19 and the provider checklist.

### SI-02 - Document numbering and naming inconsistencies
- **Sources:** Doc 08 section 2 and 14 refer to "Documents 01-09" and "01-07/09"; the package has ten files (the 06 audit addendum is not in the hierarchy). Doc 08 section 12 names `09_PROJECT_STATUS_AND_CONTINUITY.md`; the actual file is `09_Project_Status_and_Continuity.md`. Doc 09 section 2 table lists nine documents and predates the addendum.
- **Impact:** Low; ambiguity about authority of the addendum and the status filename.
- **Proposed resolution:** ADR-0001 (addendum = same authority as Doc 06; status file name kept).
- **Needed by:** Phase 0. **Decider:** builder (delegated) + user acknowledgement of the filename (P-003). **Status (2026-12-01): RESOLVED** - D-018: ADR-0001 approved.

### SI-03 - shadcn/ui is listed, but the Design Constitution bans Lucide icons and several default shadcn patterns
- **Sources:** PRD section 11 and Doc 02 section 4.1 (shadcn/ui "where appropriate"); Doc 05 section 2 (no Lucide icons, no default heavy shadows, no excessive rounding, skeleton loaders not the default).
- **Finding:** shadcn/ui's generated components typically pull icons from `lucide-react` and ship default radii, shadows and a skeleton component. To be verified against the current shadcn/ui version in Phase 1.
- **Impact:** Medium for design compliance; easy to handle early, expensive to retrofit.
- **Proposed resolution:** In Phase 1, either configure a non-Lucide icon approach (or text/semantic controls) and override tokens, or use shadcn components selectively / use Radix primitives directly. Record as an ADR. This is a library choice within the constitution, so it is delegated.
- **Needed by:** Phase 1. **Decider:** builder (ADR). **Status (2026-12-01): DECIDED** - D-017 / AM-07: keep the Design Constitution; compatible icon alternative; Phase 1 ADR records the exact approach.

### SI-04 - Phase 3 (auth) needs a database account mapping that Phase 4 introduces
- **Sources:** Doc 06 sections 6-7; Doc 03 section 4.1 step 4 ("resolves the local account mapping"); Doc 07 step 2.11 (`/users/me` returns the local mapping).
- **Finding:** `/users/me` and local account mapping require PostgreSQL, SQLAlchemy and Alembic, which Doc 06 places in Phase 4.
- **Impact:** Phase 3 cannot meet its own gate as ordered.
- **Proposed resolution:** Pull a minimal baseline into Phase 3: SQLAlchemy session, an Alembic baseline and the `users` table only; Phase 4 builds the rest. Doc 06 section 2 permits order changes only through an approved ADR.
- **Needed by:** start of Phase 3. **Decider:** user (P-007). **Status (2026-12-01): OPEN** - P-007: pull minimal DB baseline into Phase 3?.

### SI-05 - Where does source text come from when a saved analysis is reopened?
- **Sources:** Doc 03 section 17 (reopening reads persisted data, no checkout); Doc 04 section 7 (`/files/{file_id}` gives "bounded file detail/excerpts"); Doc 05 section 9 (source excerpts "where permitted"); Doc 03 section 15.2 (AI retrieves "source excerpts"); Doc 03 section 15.7 (do not store unnecessary source excerpts); Doc 04 section 3.3 lists persisted data but no source content.
- **Finding:** The spec requires excerpts in file detail, evidence and AI context, forbids a checkout on reopen, and discourages storing source - these cannot all hold without a choice.
- **Impact:** High. It changes the schema, retention, privacy disclosure (private repositories), deletion scope, AI provider data sharing and what keeps working after access revocation.
- **Options:** (A) persist bounded excerpts at analysis time - works offline and after revocation, but stores private source; (B) fetch from GitHub on demand by commit hash - stores no source, but fails after revocation or rate limits and adds latency to AI answers; (C) hybrid - persist only small, size-capped snippets attached to symbols and findings as evidence, fetch fuller files on demand.
- **Proposed resolution:** Option C with configurable caps, disclosed in the privacy notes and deleted with the analysis. Needs your approval because it is a data-retention and privacy decision (Doc 08 section 10).
- **Needed by:** Phase 6 design (what to keep during acquisition) and no later than Phase 8. **Decider:** user (P-010). **Status (2026-12-01): RESOLVED** - D-010 / ADR-0003 / AM-01.

### SI-06 - Completion semantics when graph projection fails are left to "an explicit policy"
- **Sources:** Doc 03 section 10.7; Doc 02 section 9.4 (six lifecycle states, no partial/degraded); Doc 03 section 11.5 and Doc 05 section 7 (UI distinguishes partial/degraded and retryable).
- **Finding:** The explicit policy does not exist yet, and it is unclear whether "partial/degraded/retryable" are job states, analysis states or graph-projection states.
- **Impact:** High for schema and API contracts (status enums, UI states).
- **Proposed resolution:** Separate three things: job lifecycle (the six states), analysis result status, and graph-projection state (Doc 03 section 10.5 already lists its states). An analysis is `completed` only when required stages including validated projection succeed; otherwise it is partial/degraded with a retryable repair action. Written as an ADR and added to the contracts.
- **Needed by:** start of Phase 4 schema design. **Decider:** user (P-008). **Status (2026-12-01): RESOLVED** - D-011 / ADR-0004 / AM-02.

### SI-07 - Quota values and the anonymous-access policy are undefined, and each document defers to another
- **Sources:** PRD FR-16, FR-19 and section 15.16 ("mandatory decisions before relevant features are built"); Doc 03 sections 5 and 16 ("values approved in implementation after resource testing"); Doc 02 section 18.2 (delegated "subject to approved product policy"); Doc 04 sections 3.1 and 6.1 (anonymous session mechanism "explicitly designed").
- **Finding:** Circular deferral; no document owns the numbers or the anonymous capability boundary, reset window, retention and claim-to-account flow.
- **Impact:** Medium-high: quota tables, enforcement, UI copy and abuse controls.
- **Proposed resolution:** You approve semantics now (what consumes quota, per-user versus per-session, reset window type, what anonymous users may see, how claim works); numbers stay configuration and are set after resource tests.
- **Needed by:** Phase 4. **Decider:** user (P-009). **Status (2026-12-01): RESOLVED** - D-012, D-021, D-022 / ADR-0005 (accepted) / AM-03.

### SI-08 - Retention, revocation, deletion and anonymous-expiry policy is not decided
- **Sources:** Doc 03 sections 5.8 and 17 ("must be clearly disclosed and approved"; initial policy "should favor user-controlled deletion and minimize retention"); PRD section 15.17; Doc 07 section 10 (privacy disclosure checklist).
- **Impact:** High for privacy and for the deletion/cleanup design.
- **Proposed resolution (for your approval):** saved analyses are kept until the user deletes them; revoking the GitHub App blocks new acquisition but does not auto-delete derived analysis (disclosed); deleting an analysis removes its PostgreSQL results, graph projection and conversations; anonymous results expire after a short configurable period.
- **Needed by:** Phase 6. **Decider:** user (P-011). **Status (2026-12-01): RESOLVED** - D-013 / ADR-0006 / AM-04; numeric defaults are configuration; open sub-question: deleting the Supabase identity with the account (Phase 3).

### SI-09 - Snapshot / analysis-run comparison has no contract, endpoint or phase
- **Sources:** PRD Scenario L, FR-10 ("changes between selected revisions"), FR-18 ("snapshot comparisons"); Doc 05 section 13 (compare only "when comparison contracts are implemented"); Doc 04 has no comparison entity or endpoint; Doc 06 has no comparison task; audit addendum section 4 says verify agreed scope and do not invent features.
- **Impact:** Medium: if in scope, it affects the data model (cross-run entity matching, Doc 02 section 7.6) and a phase has to own it.
- **Proposed resolution:** You confirm: in scope (add contract + task in Phase 11) or deferred ("where implemented capabilities permit" can legitimately mean deferred).
- **Needed by:** Phase 8 (so the model does not preclude it). **Decider:** user (P-012). **Status (2026-12-01): OPEN** - P-012.

### SI-10 - "Reports" are mentioned but not defined
- **Sources:** Doc 09 section 3 ("architecture graph and reports"); Doc 06 Phase 11 ("finding reports"); PRD section 1 and FR list have no report requirement; Doc 04 has no report or export endpoint.
- **Impact:** Medium: an export would also create a data-exposure surface.
- **Proposed resolution:** Default to in-app report views only, no file export, unless you say otherwise.
- **Needed by:** Phase 11. **Decider:** user (P-012). **Status (2026-12-01): OPEN** - P-012.

### SI-11 - Search scope: "repository content" versus persisted entities
- **Sources:** PRD FR-11 and section 15.12 ("supported repository content and analysis entities"); Doc 04 section 7 ("full-text/symbol/file/finding"); Doc 03 section 14 (persisted symbols, files, dependencies, findings only).
- **Finding:** Full-text search of source bodies is only possible if source text is stored (SI-05).
- **Proposed resolution:** Decide with SI-05. Without stored source, search covers paths, symbol names, qualified names, findings and dependencies, plus any stored snippets.
- **Needed by:** Phase 8 / Phase 10 design. **Decider:** user with SI-05. **Status (2026-12-01): NARROWED** - Narrowed by D-010 (AM-01): no search over whole-file bodies; confirm at Phase 10 design.

### SI-12 - GitHub App installation callback must prove the current user owns the installation
- **Sources:** Doc 03 section 4.2 (callback carries installation context; "callback details + state (or callback handled server-side)"); Doc 04 section 10.2; Doc 07 step 3 (callback vs setup URL).
- **Finding:** An installation ID arriving in a redirect is user-controlled input. Unless it is bound to a verified user authorization, one user could attempt to attach another account's installation. GitHub documents an option to request user authorization during installation; the exact flow must be checked against current GitHub docs in Phase 6.
- **Impact:** High (cross-user private repository access, a threat-model item in Doc 07 section 3.1).
- **Proposed resolution:** Phase 6 ADR that binds the installation to the authenticated user via a verified user-to-server authorization plus the signed `state` value, with tests for forged IDs.
- **Needed by:** start of Phase 6. **Decider:** builder proposes; user approves because it touches the authorization model (P-013). **Status (2026-12-01): DECIDED** - D-014 / AM-05: validation is mandatory; design ADR at start of Phase 6 (P-013).

### SI-13 - The specified hosting topology includes a worker service with no free tier
- **Sources:** Doc 07 step 9 and PRD section 11 (Render web service + background worker; "do not assume every provider has a free tier"); Doc 08 section 10 (selecting a paid resource needs approval).
- **Finding (verified 2026-11-30):** Render's own article states that private services and background workers start at the Starter instance type with no Free tier. Secondary sources give about $7/month for Starter and say free web services spin down after 15 minutes of inactivity with a 30-60 second cold start; these two were not confirmed on Render's official pricing page. Render restructured plans in April 2026 (Hobby $0 workspace, Pro $25/user/month per render.com/pricing.md).
- **Impact:** Medium: running the worker costs money; a sleeping API affects health checks, polling and demos.
- **Proposed resolution:** Phase 2 deploys frontend + API on free tiers only. You decide before Phase 5 deployment: pay for a Starter worker, choose another host, or run the worker locally for demos. I will re-verify current pricing at that time.
- **Needed by:** Phase 2 (web), Phase 5 (worker). **Decider:** user (P-006). **Status (2026-12-01): DECIDED** - D-015 / AM-06: no paid hosting; architecture unchanged; cost evaluation at the deployment phase. **Update (2026-12-05):** Phase 2 evaluation done (ADR-0010); D-029 replaces the no-paid-hosting posture with an approval rule; Render Free is temporary (D-031). The worker cannot run on a free Render plan (verified), so a paid or alternative host is a Phase 5 gate decision with measured memory needs, for you to approve.

### SI-14 - Neo4j Aura Free limits cap how many saved analyses can keep a graph
- **Sources:** Doc 07 step 6; Doc 03 section 17 (analyses are versioned and preserved, each with a graph projection).
- **Finding (verified 2026-11-30):** Neo4j's quotas page lists AuraDB Free at 200,000 nodes and 400,000 relationships, while a Neo4j marketing page still says 50,000 nodes and 175,000 relationships - the sources disagree, so confirm in the console. The marketing page says Free instances pause after three days of inactivity. Backup availability on Free is described inconsistently; do not rely on it.
- **Impact:** Medium-high: every retained analysis competes for one small node/relationship budget; a few mid-sized repositories could fill it.
- **Proposed resolution:** Per-analysis graph budgets (already required by bounded-projection rules), a retention rule for projections, and rebuild-from-PostgreSQL (already specified) as the recovery path. Confirm limits when the instance is created.
- **Needed by:** Phase 8. **Decider:** builder (limits config); user if a paid tier is considered. **Status (2026-12-01): DECIDED** - D-016 / AM-06: keep Neo4j; design obligations recorded; capacity evaluated at deployment.

### SI-15 - Redis Cloud free tier is small
- **Sources:** Doc 07 step 5.
- **Finding (verified 2026-11-30):** Redis's Essentials plan table lists the free plan at 30 MB, 30 concurrent connections, 5 GB monthly bandwidth and 100 ops/sec; the free plan has no replication (secondary source).
- **Impact:** Low-medium: connection budgeting for API, worker, dispatcher and rate limiting; queue payloads must stay tiny (already required).
- **Proposed resolution:** Document the connection budget in Phase 5; local Redis for development.
- **Needed by:** Phase 5. **Decider:** builder. **Status (2026-12-01): OPEN** - Informational; connection budget in Phase 5.

### SI-16 - Several provider facts are not verified yet
- **Finding:** Not verified in Phase 0: Supabase free-tier limits (pausing, connection pooling, database size), Supabase's current JWT validation mechanism (shared secret versus asymmetric signing keys), Vercel limits, GitHub Actions limits, xAI model catalog, pricing and rate limits.
- **Proposed resolution:** Verify each at the start of the phase that needs it and record the date and source in `../setup/PROVIDER_CHECKLIST.md`.
- **Needed by:** Phase 2 (Vercel/Actions), Phase 3 (Supabase), Phase 12 (xAI). **Decider:** builder. **Status (2026-12-01): DEFERRED** - Verify each provider at the start of the phase that needs it.

### SI-17 - Spec assumes Docker/Compose and a local Neo4j-capable environment; the builder's sandbox has neither
- **Sources:** Doc 02 section 16.1; Doc 07 steps 1 and 8; Doc 06 section 19.
- **Finding (TE-001):** The sandbox has no Docker, Neo4j, `psql` or `redis-server`. Redis and PostgreSQL appear installable with apt (simulated install only); the network allowlist excludes neo4j.com and container registries. The user's OS and Docker availability are unknown.
- **Impact:** Medium: Compose files, Docker builds and Neo4j integration tests cannot be run by the builder; they must be verified by the user (allowed by Doc 08 section 4.3 if exact steps are given).
- **Proposed resolution:** Ask for OS/Docker (P-005). Keep Python scripts cross-platform. Use apt PostgreSQL/Redis in the sandbox for integration tests where possible and label evidence accordingly.
- **Needed by:** Phase 1. **Decider:** user (P-005). **Status (2026-12-01): PARTLY ANSWERED** - D-007: Windows 11, Docker installed but unverified; Docker verification at Phase 1; sandbox limits unchanged (see setup/LOCAL_ENVIRONMENT_PLAN.md).

### SI-18 - No verified persistent workspace between sessions; the builder cannot push to GitHub
- **Sources:** audit addendum sections 5-6; Project Instructions section 4.
- **Finding:** See ADR-0002 and `../setup/WORKSPACE_CAPABILITIES.md`.
- **Proposed resolution:** ADR-0002 (per-phase ZIP hand-off including `.git`).
- **Needed by:** Phase 0. **Decider:** user (P-004). **Status (2026-12-01): RESOLVED** - D-019 / ADR-0002 (ZIP workflow, user-owned Git) / AM-09.

### SI-19 - Phase boundaries blur for dependency graph, reverse dependencies and history
- **Sources:** Doc 06: Phase 11 lists "Dependency graph and reverse dependencies" and "bounded history", but Phase 8 projects the graph, Phase 10 renders and queries it, and Phase 6 already retrieves bounded history.
- **Interpretation used for tracking:** import extraction in Phase 7; persistence and projection in Phase 8; graph queries/UI/reverse-dependency navigation in Phase 10; derived algorithms (cycles, unused, architecture) and history analysis in Phase 11; history acquisition in Phase 6.
- **Impact:** Low; prevents a phase from claiming work it depends on from a later phase.
- **Needed by:** Phase 7. **Decider:** builder; recorded in the traceability matrix. **Status (2026-12-01): INTERPRETATION RECORDED** - Builder interpretation in the traceability matrix.

### SI-20 - The endpoint catalogue (Doc 04 section 7) is illustrative and has known holes
- **Finding:** No endpoint family for architecture groups (Doc 05 has an Architecture view), anonymous session creation and claim-to-account, conversation list/delete, run comparison (SI-09) or reports (SI-10).
- **Proposed resolution:** Fill these through OpenAPI in the phase that owns each feature, with an ADR when a contract is new. Doc 04 section 7 already allows refinement by Doc 06 ADRs.
- **Needed by:** the owning phase. **Decider:** builder; user if a new user-facing feature is implied. **Status (2026-12-01): OPEN** - Resolved per owning phase through OpenAPI.
