# Phase 3 verification (yours to run, D-043)

The builder ran no tests. Do `PHASE_3_SETUP.md` sections 1 to 8 first.

## A. Automated checks (Windows PowerShell)
```powershell
python scripts/dev.py setup
python scripts/dev.py db
python scripts/dev.py check          # must print that database tests use the local test database
python scripts/verify_phase0.py
```
Expected: no failures. Database tests must **not** show as skipped (`pytest` prints a skip count; the one pre-existing skip on Windows is expected). Send the builder the full output of any failure.

## B. Sign-in in the browser (local)
1. `/account` while signed out → you land on **Sign in**.
2. Continue with Google → Account page shows your name, email, "Google".
3. Sign out → `/account` sends you to Sign in again.
4. Continue with GitHub → works. With the **same verified email**, Supabase links both to one account (same account id). That is expected.
5. A second person or second account sees only their own details.
6. Cancel on the provider's screen → "Sign-in was cancelled."
7. Suspend yourself (setup section 12, but on the local database) → Account shows "This account is suspended." Reactivate.

```powershell
docker compose exec db psql -U cae -d cae -c "update app.users set status='suspended'"
docker compose exec db psql -U cae -d cae -c "update app.users set status='active'"
```

## C. API refusals
```powershell
curl.exe -i http://127.0.0.1:5000/api/v1/users/me                                  # 401 UNAUTHENTICATED
curl.exe -i -H "Authorization: Bearer nonsense" http://127.0.0.1:5000/api/v1/users/me   # 401 INVALID_TOKEN
```

## D. GitHub Actions
After pushing: CI green, including the new job **Backend with PostgreSQL**.

## E. Deployed (setup sections 9 to 11)
1. Deploy workflow green; its log shows `Migrating database` before the API deploy.
2. `python scripts/smoke_test.py --api-origin https://cae-api-ec8f.onrender.com --web-origin https://codeatlas.ahamedali.workers.dev` → **16 passed, 0 failed**.
3. Status page: Ready, with `auth_keys` and `database` ok.
4. Repeat B1 to B6 on the live site. Keep the browser console open: **no Content-Security-Policy errors**.

## Report back
Output of A, results of B to E, and anything that behaved differently. Remove emails, passwords and tokens first.
