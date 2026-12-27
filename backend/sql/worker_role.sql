-- The database role the background worker connects as (least privilege, ADR-0015).
-- Run ONCE in the Supabase SQL editor, only when a worker is first deployed (Phase 6 or later).
-- It works before or after the migrations: migration 0003 grants the role what it needs.
--
-- 1. Replace the password with a long random one made of letters and digits only (so it needs no
--    escaping inside a connection string). Keep it in your password manager. Never commit it.
-- 2. Do not save this query as a snippet: it contains the password.
--
-- This role is not the API's: the API cannot remove rows or settle a job; this role can do both.
-- Already created the role? Do not run this again: each migration grants what it adds.

create schema if not exists app;

create role cae_worker with login password 'REPLACE_WITH_A_LONG_RANDOM_PASSWORD';

grant usage on schema app to cae_worker;

-- If the tables already exist (the migrations ran first), grant access to them now.
do $$ begin
  if to_regclass('app.jobs') is not null then
    grant usage on schema app to cae_worker;
    grant select on app.users, app.repository_sources, app.analysis_runs, app.jobs,
      app.job_attempts, app.dispatch_outbox, app.usage_events, app.cleanup_intents,
      app.cleanup_steps, app.graph_projections, app.analysis_files, app.source_snippets
      to cae_worker;
    -- Locking the account row (FOR NO KEY UPDATE) needs UPDATE on a column; none changes.
    grant update (updated_at) on app.users to cae_worker;
    grant update (core_status, started_at, parsing_started_at, completed_at,
      resolved_commit) on app.analysis_runs to cae_worker;
    grant update (state, stage, state_version, error_code, finished_at, updated_at,
      not_before) on app.jobs to cae_worker;
    grant insert on app.job_attempts, app.dispatch_outbox, app.usage_events
      to cae_worker;
    grant update (heartbeat_at, lease_expires_at, finished_at, outcome, error_code)
      on app.job_attempts to cae_worker;
    grant update (publish_attempts, available_at, published_at, last_error_code)
      on app.dispatch_outbox to cae_worker;
    grant update (status, attempts, next_attempt_at, completed_at, last_error_code)
      on app.cleanup_steps to cae_worker;
    grant update (completed_at) on app.cleanup_intents to cae_worker;
    grant delete on app.analysis_runs, app.repository_sources to cae_worker;
  end if;
  if to_regclass('app.github_connections') is not null then
    grant select on app.github_connections to cae_worker;
    grant insert on app.analysis_files to cae_worker;
    grant update (coverage_summary) on app.analysis_runs to cae_worker;
    grant update (visibility, provider_repo_id) on app.repository_sources to cae_worker;
  end if;
  if to_regclass('app.analysis_symbols') is not null then
    grant select, insert on app.analysis_symbols, app.analysis_imports to cae_worker;
    grant insert on app.source_snippets to cae_worker;
  end if;
  if exists (select 1 from information_schema.columns where table_schema = 'app'
             and table_name = 'graph_projections' and column_name = 'auto_repairs') then
    grant insert on app.jobs, app.graph_projections to cae_worker;
    grant update (status, node_count, edge_count, error_code, updated_at, auto_repairs,
      checked_at) on app.graph_projections to cae_worker;
  end if;
end $$;
