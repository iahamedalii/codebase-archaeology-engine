-- The database role the running API connects as (least privilege, ADR-0013).
-- Run ONCE in the Supabase SQL editor. It works before or after the first migration.
--
-- 1. Replace the password with a long random one made of letters and digits only (so it needs no
--    escaping inside a connection string). Keep it in your password manager. Never commit it.
-- 2. Do not save this query as a snippet: it contains the password.
--
-- Migrations keep using the "postgres" role; the API can only read and write account rows.

create schema if not exists app;

create role cae_app with login password 'REPLACE_WITH_A_LONG_RANDOM_PASSWORD';

grant usage on schema app to cae_app;

-- If the table already exists (the migration ran first), grant access to it now.
do $$ begin
  if to_regclass('app.users') is not null then
    grant select, insert, update on app.users to cae_app;
  end if;
end $$;
