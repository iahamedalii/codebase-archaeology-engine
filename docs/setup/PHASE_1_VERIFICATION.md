# Phase 1 verification (run on your Windows 11 machine)

Goal of the gate: a clean clone installs and runs from the documented steps, and the basic tests and lint pass. Everything below is for you to run; the builder could only run the Linux-sandbox equivalent (TE-014 to TE-017). Use PowerShell in the project folder. Never paste secrets into chat; none are needed in Phase 1.

## 0. Put the delivery in place
1. Extract `codebase-archaeology-engine_phase1.zip` into a new empty folder (for example `C:\dev\cae-phase1-check`). Testing in a fresh folder is the "clean clone" check.
2. `python scripts/snapshot.py verify` -> expected `PASS`.
3. `python scripts/verify_phase0.py` -> expected `20 passed, 0 failed, 0 warnings` (plus an info line about no `.git`).

## 1. Tools
```powershell
python scripts/dev.py doctor
```
Expected (your versions): `[ok] Python 3.13.7`, `[ok] Node.js 22.19.0`, `[ok] npm`, `[ok] git`, `[ok] docker` (or `info` if Docker is not on PATH), `[info] virtual environment` (not created yet).

## 2. Install
```powershell
python scripts/dev.py setup
```
Expected: pip installs from `backend/requirements-dev.txt`, `npm ci` installs the frontend, then `Setup complete.` If PowerShell blocks `.venv` scripts you do not need to activate it: the runner calls `.venv\Scripts\python.exe` directly.

## 3. All checks
```powershell
python scripts/dev.py check
```
Expected: ruff `All checks passed!`, `22 files already formatted`, mypy `Success: no issues found`, pytest `31 passed`, then the frontend `tsc`, eslint, prettier (`All matched files use Prettier code style!`), vitest `22 passed`, a Vite production build, and finally `All checks passed.` The first ESLint run prints no output when clean; `npm` may print a notice that ESLint 9 is no longer supported (KI-01, expected).

## 4. Run the application
Terminal 1: `python scripts/dev.py api` (log lines like `request completed http_method=GET ...`).
Terminal 2: `python scripts/dev.py web`, then open <http://127.0.0.1:5173>.

Inspect:
- Home page: heading, short description, and the sentence that analysis is not available yet.
- "System status": Health shows `Alive (ok)`, service `cae-api`, version `0.1.0`; Readiness shows `Ready` and "No dependency checks are registered yet." Press Tab: a visible focus outline appears; the first Tab stop is a "Skip to content" link.
- API directly: <http://127.0.0.1:5000/api/v1/health> and `/api/v1/ready` return JSON; <http://127.0.0.1:5000/api/v1/nothing> returns the error envelope with a `correlation_id` that equals the `X-Correlation-ID` response header (browser developer tools, Network tab).
- Stop the API (Ctrl+C in terminal 1) and press "Check again": both sections show `The API is not available right now.` Start the API again and press the button: status recovers.
- Look at the design: no icons, no shadows, no gradients, near-monochrome with a single blue accent.

## 5. Container check (optional, needs Docker Desktop running)
```powershell
docker info
docker compose up --build
```
Then open <http://127.0.0.1:8000/api/v1/ready>. Expected: `{"status":"ready","checks":{}}`. The container log shows one JSON object per line. Stop with Ctrl+C, then `docker compose down`. Please also report whether `docker info` now succeeds (it was not re-run after Docker Desktop started).

## 6. After the CI workflow is pushed (your Git)
Push to GitHub and open the Actions tab: workflow `CI` has four jobs (Backend x3, Frontend x2, API container health check, Repository scripts). Report any red job with its log excerpt (redact secrets).

## Common problems
| Symptom | Safe fix |
|---|---|
| `python` not found | Use `py scripts/dev.py ...` (Windows launcher) or reinstall Python with "Add to PATH" |
| `doctor` says Node unsupported | Install Node 22.13+ or 24+ LTS |
| `npm ci` fails with `EBADENGINE` | Same: Node version out of range |
| Port 5000 or 5173 in use | Close the other program; ports are fixed (`strictPort`) so the proxy stays correct |
| Status page says API not available while the API runs | The API must listen on 127.0.0.1:5000; set `API_PROXY_TARGET` if you changed it |
| Compose cannot connect to Docker | Start Docker Desktop, wait until it says running, retry |

## What is NOT verified by the builder
Windows execution of any command; Docker build and run; GitHub Actions execution; browser rendering and visual design (no browser was available; only DOM-level tests ran).
