# Phase 3 setup: Supabase, Google, GitHub, database

Everything here is on free plans (D-029). **Do not add a payment method.** Never paste a password, client secret or connection string into chat, Git or a screenshot. Dashboard menu names change; if one differs, look for the closest wording.

Your two addresses: web `https://codeatlas.ahamedali.workers.dev`, API `https://cae-api-ec8f.onrender.com`.

## 1. Supabase project
1. <https://supabase.com/dashboard> → **New project** on the Free plan. Region: **Singapore** (next to the Render API).
2. Database password: generate a long one of letters and digits only; save it in your password manager.
3. Note the **project URL** `https://<ref>.supabase.co` (public).

## 2. Signing keys (required)
1. Project Settings → **JWT Keys**. The *current* key must be asymmetric (ECC/Ed25519 or RSA). If it is the legacy HS256 shared secret, follow the page's steps to migrate and rotate.
2. Check: open `https://<ref>.supabase.co/auth/v1/.well-known/jwks.json`. `keys` must not be empty.

## 3. Publishable key
Project Settings → **API Keys** → copy the **publishable** key (`sb_publishable_...`). Do not copy or use the secret key; nothing needs it.

## 4. Redirect addresses
Authentication → **URL Configuration**:
- Site URL: `https://codeatlas.ahamedali.workers.dev`
- Redirect URLs (exactly these two, no wildcards): `http://127.0.0.1:5173/auth/callback` and `https://codeatlas.ahamedali.workers.dev/auth/callback`

## 5. Sign-in methods
Authentication → **Sign In / Providers**: turn the **Email** provider **off**, leave anonymous sign-ins **off**, leave new sign-ups allowed. (The API refuses non-Google, non-GitHub tokens anyway.)

Each provider page shows a **Callback URL** like `https://<ref>.supabase.co/auth/v1/callback`. Copy it for the next two steps.

## 6. Google
1. <https://console.cloud.google.com> → create a project (no billing account needed).
2. **Google Auth Platform** (OAuth consent screen): audience **External**, app name, your support email. Only the basic scopes (`openid`, email, profile).
3. Publishing status: **Testing** admits only the test users you list. Publish it before friends sign in.
4. Clients → **Create client** → Web application. Authorized redirect URI: the Supabase callback URL.
5. Paste the Client ID and secret into Supabase's **Google** provider, enable, save.

## 7. GitHub (sign-in only)
This is an **OAuth App**, not the GitHub App that Phase 6 will use for repositories.
1. <https://github.com/settings/developers> → **OAuth Apps** → **New OAuth App**.
2. Homepage URL: your web address. Authorization callback URL: the Supabase callback URL. Leave Device Flow off.
3. Generate a client secret; paste ID and secret into Supabase's **GitHub** provider, enable, save.

## 8. Local run
Docker Desktop must be running. In the repository root, create `.env` (git-ignored):

```
CAE_SUPABASE_URL=https://<ref>.supabase.co
CAE_DATABASE_URL=postgresql://cae:cae-local-only@127.0.0.1:54329/cae
```

and `frontend/.env` (git-ignored):

```
VITE_SUPABASE_URL=https://<ref>.supabase.co
VITE_SUPABASE_PUBLISHABLE_KEY=sb_publishable_...
```

Then:

```powershell
python scripts/dev.py setup     # installs the new dependencies
python scripts/dev.py db        # local PostgreSQL on port 54329
python scripts/dev.py migrate   # creates app.users
python scripts/dev.py api       # terminal 1
python scripts/dev.py web       # terminal 2, then open http://127.0.0.1:5173
```

Keep your Supabase database password out of `.env`: local development uses the local database.

## 9. Production database role (before the first Phase 3 deploy)
Supabase → **SQL Editor**: run `backend/sql/runtime_role.sql` after replacing the placeholder password. Do not save the query.

## 10. Connection strings
Supabase → **Connect** → **Session pooler** (port **5432**). It looks like `postgresql://postgres.<ref>:[PASSWORD]@aws-<n>-<region>.pooler.supabase.com:5432/postgres`. Not the "direct" string (IPv6 only) and not port 6543.

| Where | Name | Value |
|---|---|---|
| GitHub → Settings → Environments → `production` → **secret** | `MIGRATION_DATABASE_URL` | session pooler string, user `postgres.<ref>`, the project's database password |
| same → **variable** | `SUPABASE_URL` | `https://<ref>.supabase.co` |
| same → **variable** | `SUPABASE_PUBLISHABLE_KEY` | `sb_publishable_...` |
| Render → `cae-api` → Environment | `CAE_SUPABASE_URL` | `https://<ref>.supabase.co` |
| Render → `cae-api` → Environment | `CAE_DATABASE_URL` | the same pooler string with user **`cae_app.<ref>`** and the password from step 9 |

## 11. Deploy
Set everything in section 10 **first**. Then commit, push, wait for CI to pass, and run **Actions → Deploy** on `main`. The workflow migrates the database, deploys the API, then the web app, then runs the smoke test (16 checks).

## 12. Administration
Run in the Supabase SQL Editor.

```sql
select id, email, provider, status, created_at from app.users order by created_at;
update app.users set status = 'suspended' where email = 'person@example.com';  -- takes effect at once
update app.users set status = 'active'    where email = 'person@example.com';
```

To remove someone: `delete from app.users where email = '...';` **and** delete the user under Authentication → Users (otherwise signing in again recreates the account).

## 13. Troubleshooting
| Symptom | Check |
|---|---|
| Readiness `auth_keys: failing` | Section 2 (empty key list), `CAE_SUPABASE_URL` spelling, project paused |
| Readiness `database: failing` | Project paused; wrong password; user must be `cae_app.<ref>`; session pooler host; role script not run |
| Provider says redirect URI mismatch | Google/GitHub must hold the **Supabase** callback URL, not your web address |
| Sign-in returns to the wrong site | Section 4 redirect URLs |
| "Sign-in is not configured in this build" | `VITE_` variables missing when the frontend was built |
| Browser console shows a Content-Security-Policy block | Report the blocked address to the builder |
| Project paused (about 7 idle days) | Supabase dashboard → restore |

## 14. Revoking
Rotate the database passwords (Supabase → Database settings; `alter role cae_app password '...'`), delete the OAuth clients at Google and GitHub, and remove the variables above.
