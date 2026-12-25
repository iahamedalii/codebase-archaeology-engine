-- The database role the running API connects as (least privilege, ADR-0013 and ADR-0014).
-- Run ONCE in the Supabase SQL editor. It works before or after the migrations.
--
-- 1. Replace the password with a long random one made of letters and digits only (so it needs no
--    escaping inside a connection string). Keep it in your password manager. Never commit it.
-- 2. Do not save this query as a snippet: it contains the password.
--
-- Already created the role? Do not run this again: each migration grants what it adds.
-- Migrations keep using the "postgres" role. The API cannot change the schema or remove rows.

create schema if not exists app;

create role cae_app with login password 'REPLACE_WITH_A_LONG_RANDOM_PASSWORD';

grant usage on schema app to cae_app;

-- If the tables already exist (the migrations ran first), grant access to them now.
do $$ begin
  if to_regclass('app.users') is not null then
    grant select, insert, update on app.users to cae_app;
  end if;
  if to_regclass('app.analysis_runs') is not null then
    grant select, insert on app.repository_sources, app.analysis_runs, app.jobs,
      app.dispatch_outbox, app.usage_events, app.cleanup_intents, app.cleanup_steps
      to cae_app;
    grant update (deleted_at) on app.repository_sources to cae_app;
    grant update (deleted_at) on app.analysis_runs to cae_app;
    -- Asking for a job to be cancelled (ADR-0015); the worker settles it.
    grant update (state, state_version, cancel_requested_at, updated_at) on app.jobs to cae_app;
    grant select on app.job_attempts, app.graph_projections, app.analysis_files,
      app.source_snippets to cae_app;
  end if;
  if to_regclass('app.github_connections') is not null then
    grant select, insert on app.github_connections, app.github_connect_states to cae_app;
    grant update (status, installation_id, account_id, account_login, updated_at)
      on app.github_connections to cae_app;
    grant update (consumed_at) on app.github_connect_states to cae_app;
  end if;
  if to_regclass('app.analysis_symbols') is not null then
    grant select on app.analysis_symbols, app.analysis_imports to cae_app;
  end if;
end $$;
