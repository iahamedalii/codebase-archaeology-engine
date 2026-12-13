# Phase 4 handoff: PostgreSQL data foundations

Prepared 2026-12-12 at the end of Phase 3. **Phase 4 is not authorized by this document.** It starts only when you authorize it (pasting the starter message in `PHASE_4_STARTER_MESSAGE.md` does that).

## 1. How to use this
A new builder session reads, in order: this file; `docs/09_Project_Status_and_Continuity.md`; `docs/tracking/phase-reports/PHASE_3_REPORT.md`; ADR-0013, ADR-0003, ADR-0004, ADR-0005, ADR-0006; Document 04 sections 2, 3 and 9; Document 03 sections 6, 7, 16 and 17; Document 06 section 7 (all in `docs/spec/` and `docs/adr/`). The source ZIP is the implementation; this file is only the map.

## 2. Starting state
- **Approved:** Phases 0 to 3 (Phase 3 on 2026-12-12, D-045). Decisions D-001 to D-046; ADR-0001 to ADR-0013 accepted.
- **Repository:** `https://github.com/iahamedalii/codebase-archaeology-engine`, branch `main`. The last commit you pushed is `b0f3146` (Phase 3 plus your `caplog` test fix). The handoff ZIP adds only documentation on top of it (approval records, the Phase 4 handoff), with a fresh `SNAPSHOT_MANIFEST.sha256`.
- **Live:** API `https://cae-api-ec8f.onrender.com` (Render free), web `https://codeatlas.ahamedali.workers.dev` (Cloudflare Workers Static Assets). Smoke test 16/16. Supabase Auth and Postgres in use; `/status` shows `auth_keys` and `database` ok.
- **Your machine:** Windows 11, Python 3.13.7, Node 22.19.0, Docker. You run all tests (D-043). Builder sandbox: Python 3.12.3, no Docker, no browser, no provider access.

## 3. What exists that Phase 4 builds on
| Area | Where | Notes |
|---|---|---|
| Models | `backend/app/persistence/base.py`, `models.py` | One `User` model. Schema `app` (never `public`: Supabase exposes `public` over HTTP). Constraint naming convention is set on `Base.metadata`. |
| Engine and sessions | `persistence/database.py` | `Database.transaction()` (commit or roll back), `ping()`, `dispose()`. Pool 3 + 2 overflow, `pool_pre_ping`, `hide_parameters=True`, 5 s connect timeout. No statement timeout yet. |
| Queries | `persistence/users.py` | Parameterised SQLAlchemy; `INSERT ... ON CONFLICT DO NOTHING` for first sign-in. |
| Use cases | `backend/app/application/` | `AccountService.resolve`, `ensure_owner` (not found, never forbidden), `errors.py`. `api/errors.py` maps them to safe HTTP responses. |
| Migrations | `backend/migrations/versions/0001_create_users.py`, `env.py`, `alembic.ini` | Head is `0001`. The version table lives in schema `app`. `env.py` prints the target database without the password and refuses offline mode. |
| Runtime role | `backend/sql/runtime_role.sql` | `cae_app` can `select, insert, update` on `app.users` only. **It cannot delete rows or change the schema.** `0001` grants itself if the role exists. |
| Settings | `backend/app/config/settings.py` | `CAE_DATABASE_URL` (the API, role `cae_app`), `CAE_MIGRATION_DATABASE_URL` (migrations, role `postgres`), TLS demanded for remote hosts. |
| Test database | `backend/tests/conftest.py` | `CAE_TEST_DATABASE_URL` (local, name ends `_test`; the fixture creates it and refuses anything else), fixtures `empty_database`, `migrated_database`, `account_app`, helper `run_sql`. `CAE_REQUIRE_DB_TESTS=1` turns a skip into a failure (used in CI). `tests/test_migrations.py` runs upgrade, `alembic check` (model and migration drift), downgrade and re-upgrade. |
| Local tooling | `scripts/dev.py` | `setup`, `db` (Compose PostgreSQL on port 54329), `migrate`, `api`, `web`, `check`, `doctor`. |
| CI and deploy | `.github/workflows/ci.yml`, `deploy.yml` | CI has a PostgreSQL job. Deploy order: validate, CI, **approval**, migrate (`alembic upgrade head`, secret `MIGRATION_DATABASE_URL`), Render deploy, Cloudflare deploy, smoke test. |
| Import boundaries | `backend/tests/test_module_boundaries.py` | `persistence` imports nothing from `app`; `application` may use `auth`, `persistence`, `observability`; `api` may not import `persistence`. New modules need a rule here. |

## 4. Phase 4 scope (Document 06 section 7)
SQLAlchemy models, Alembic migrations, connection and session lifecycle, **account / source / analysis / job skeleton, quota and dispatch intent**, constraints, indexes, transactions, safe query patterns, repository and analysis ownership, migration strategy, database test environment and fixtures.

**Concepts to teach:** relational modelling, primary and foreign keys, normalization, constraints; transactions, isolation and concurrency; ORM versus SQL, query plans and indexing; migrations and schema evolution.

**Gate:** migrations from a clean database and a forward upgrade verified; test database lifecycle verified; constraints and ownership queries tested.

**Not in scope:** repository acquisition, GitHub App, Redis or RQ, workers, Neo4j, analysis, AI. Populating file, symbol, dependency, finding and history tables belongs to Phases 7 and 8; Phase 4 designs only what the approved decisions below require. Endpoints are not required by the gate; if the plan proposes any (for example a read-only usage endpoint), say so explicitly.

## 5. Approved decisions the schema must honor
- **ADR-0003 (D-010):** a `source_snippets` table with strict foreign keys to the analysis so deletion cascades completely. Designed now, populated in Phases 7 and 8. Capped excerpts only, never whole files.
- **ADR-0004 (D-011):** three separate status dimensions: job lifecycle (`queued`, `running`, `cancel_requested`, `cancelled`, `completed`, `failed`); core analysis status; graph-projection status (`pending`, `writing`, `validated`, `failed`, `cleanup`) with error fields per analysis and projection version. A graph failure never invalidates PostgreSQL results.
- **ADR-0005 (D-012, D-021, D-022):** an **append-only** `usage_events` ledger of reservations and refunds with reason codes; a refund at most once per reservation (enforce with a constraint); idempotency keys; a link from a run to its reservation; quota configuration keyed by tier name; reserve atomically in the same transaction that creates the run; rolling 24 hours, default two new analyses; reopening is free; deletion never refunds. The ledger outlives deletable data and holds no repository content. The `parsing` refund boundary is applied by Phase 5; the schema must carry what it needs.
- **ADR-0006 (D-013):** cleanup (tombstone) tables for retryable deletion across stores; cascading deletes; deletion hides the resource immediately.
- **D-046 (new):** account deletion removes the `app.users` record **and** the Supabase Auth identity, as separate retryable steps. Do not build the feature or add any Supabase secret key in Phase 4; design only the data model it will need.
- **Document 04 sections 2 and 3:** UUID identifiers, UTC `timestamptz`; an analysis run records source, requested and resolved revision, engine and configuration version, status and coverage, and is never overwritten; job attempts; a dispatch (outbox) record so a database commit and a queue failure are detectable; repository sources and access mapping. GitHub installation tables are Phase 6: include them only if the plan justifies it.
- **Document 03 sections 7 and 16:** a duplicate queue message must not start a second execution (claim by state or version transition); quota is atomic under concurrent requests.

## 6. Constraints inherited from Phase 3 (ADR-0013)
1. Every table lives in schema `app`. Do not use the Supabase Data API.
2. **Migrations must be compatible with the previous release**, because rolling the code back does not downgrade the database. Prefer expand-then-contract; a destructive migration needs a written strategy and your approval (Doc 08 section 10).
3. **Every migration that adds a table must grant `cae_app` exactly what the API needs**, in the same style as `0001` (a `do $$ ... if exists (select 1 from pg_roles where rolname = 'cae_app') ... grant ...` block). `cae_app` has no `DELETE`: any deletion feature needs an explicit decision and grant. Update `sql/runtime_role.sql` and its guard test when privileges change.
4. Migrations run in the approved Deploy workflow, never at API start-up. A free Supabase project has **no backups** and pauses when idle (KI-20), so test every migration locally from empty and on the upgrade path first.
5. Supabase connection is the IPv4 session pooler. Keep transactions short and the pool small.
6. Tests use the real PostgreSQL (no SQLite). Concurrency claims (quota reservation, claim guards, one refund per reservation) must be tested with real concurrent transactions.
7. `alembic check` must stay green: models and migrations never drift.
8. Update the OpenAPI file and its contract test if any endpoint changes, and `test_module_boundaries.py` for any new module.

## 7. Open items that touch Phase 4
- None blocks Phase 4. Before Phase 5: the hosting gate (D-031, KI-13, KI-20) and the proxy-chain procedure (KI-09). Later: P-013 (Phase 6), P-012 (Phase 8).
- KI-17 (stale manifests): verify the starting ZIP against its manifest before doing anything else.
- Internal schema design is delegated (Doc 08 section 10). The builder should still present the table list and the quota-reservation approach for your review before implementing, because a schema is expensive to undo.

## 8. Acceptance checklist (Phase 4)
- [ ] Migrations upgrade from an empty database, upgrade from `0001`, downgrade and re-upgrade (test database lifecycle).
- [ ] `alembic check` is clean; every new table is granted to `cae_app` and nothing more.
- [ ] Constraints enforced by the database itself (uniqueness, foreign keys, status checks, refund at most once), each with a test that tries to break it.
- [ ] Ownership queries tested for cross-user denial.
- [ ] Quota reservation atomic under concurrent submissions; rolling-window boundary; idempotent refund; refund cap; deletion does not refund; idempotency-key replay (ADR-0005 tests required).
- [ ] Cascade and tombstone design tested at the PostgreSQL level (ADR-0006).
- [ ] Documentation: ADR for the data model, module map, traceability (FR-02, FR-18, FR-19, NFR-04, AC-17, AC-18), status file, setup and verification steps, `.env.example` unchanged unless needed.
- [ ] Tests written and run by you; the builder's static checks recorded; nothing claimed that was not run.

## 9. Your actions in Phase 4
Probably none outside your machine: `python scripts/dev.py db`, `check`, and the Deploy workflow (approval gate) to apply migrations to Supabase. If the plan needs anything else, the builder says so first. No payment method anywhere (D-029).

## 10. Environment names (no secrets)
GitHub `production` environment: secrets `RENDER_DEPLOY_HOOK_URL`, `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `MIGRATION_DATABASE_URL`; variables `API_ORIGIN`, `WEB_ORIGIN`, `HOSTING_TIER`, `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`. Render `cae-api`: `CAE_CORS_ALLOWED_ORIGINS`, `CAE_SUPABASE_URL`, `CAE_DATABASE_URL` and the defaults in `render.yaml`. Local: `.env` (repository root) and `frontend/.env`, both git-ignored.

## 11. End of Phase 4
Same package as Phase 3: complete cumulative ZIP made with `python scripts/snapshot.py make`, checksum, report, updated status file and Project Knowledge replacement, the Phase 5 handoff and starter message, upload instructions. Then stop for approval.
