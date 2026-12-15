# Phase 4 verification (yours to run, D-043)

The builder ran no tests. Nothing visible changes in this phase: you are verifying a schema, its rules and the deployment of one migration. No new account, setting or cost is involved.

## A. Update your folder
Extract the ZIP over your project folder, overwriting files. No file was removed or renamed in this phase, and your `.env`, `frontend/.env` and `.git` are not in the ZIP, so they stay as they are. Then, before committing:

```powershell
python scripts/snapshot.py verify   # PASS
git status                          # review the changes
```

## B. Automated checks (PowerShell, Docker Desktop running)
```powershell
python scripts/dev.py setup
python scripts/dev.py db
python scripts/dev.py check
python scripts/verify_phase0.py
```
Expected:
- `check` prints `Database tests will use the local test database on port 54329.` and ends with `All checks passed.`
- Database tests are **not** skipped (the one pre-existing Windows skip is expected).
- The database tests rebuild the schema many times, so the backend run takes noticeably longer than in Phase 3.
- `verify_phase0.py`: 20/20.

The tests create a local role named `cae_app` (no login) in your Compose PostgreSQL. That is expected. If you later run `sql/runtime_role.sql` against that same local server, its `create role` line will say the role exists.

## C. The migration on your local development database
This uses the `CAE_DATABASE_URL` already in your `.env` from Phase 3.

```powershell
python scripts/dev.py migrate
docker compose exec db psql -U cae -d cae -c "\dt app.*"
docker compose exec db psql -U cae -d cae -c "select version_num from app.alembic_version"
```
Expected: 13 tables, version `0002`. Then check that sign-in still works: `python scripts/dev.py api` and `python scripts/dev.py web`, sign in, open the Account page.

## D. Push and CI
Commit and push. CI must be green, including **Backend with PostgreSQL** (PostgreSQL 17).

## E. Deploy
1. Open the Supabase dashboard first and confirm the project is **not paused** (KI-20).
2. Run the **Deploy** workflow and approve it. Its log must show `Migrating database` and succeed before the API deploy.
3. `python scripts/smoke_test.py --api-origin https://cae-api-ec8f.onrender.com --web-origin https://codeatlas.ahamedali.workers.dev` → **16 passed, 0 failed**.
4. `/status` shows Ready. Sign in on the live site and open the Account page.
5. In the Supabase SQL editor (read-only checks):

```sql
select version_num from app.alembic_version;                       -- 0002
select count(*) from information_schema.tables where table_schema = 'app';   -- 13
select has_table_privilege('cae_app', 'app.usage_events', 'insert') as can_insert,
       has_table_privilege('cae_app', 'app.usage_events', 'delete') as can_delete,
       has_column_privilege('cae_app', 'app.analysis_runs', 'core_status', 'update') as can_update_status;
-- can_insert = true, can_delete = false, can_update_status = false
```

The migration only adds things, so the previous API release keeps working if a rollback is needed. Do not downgrade the production database.

## Report back
The output of B (and any failure in full), and the results of C to E. Remove emails, passwords and connection strings first.
