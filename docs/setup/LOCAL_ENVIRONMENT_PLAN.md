# Local environment plan (Windows 11 + Docker) and delivery workflow

Decisions D-007 (Windows 11, Docker installed) and D-019 (you own Git and GitHub; ZIP-based delivery). **Docker is not assumed to be working until you verify it** (Phase 1 start). Nothing in this file is required for Phase 0 approval.

## Who does what

| Task | You | Me (sandbox) | When |
|---|---|---|---|
| Git, GitHub, commits, identity, remotes, pushes, tags | Yes, all of it | Never | Always |
| Update your permanent folder from a delivered ZIP, review, commit, push | Yes | Never | Each phase end |
| Provide the latest project snapshot (`python scripts/snapshot.py make`) | Yes | - | Each phase start |
| Install Python 3.9+ (needed for the scripts), Node LTS at the versions I pin | Yes | - | Phase 1 start |
| Verify Docker Desktop works (commands below) | Yes | - | Phase 1 start |
| Write code, Dockerfiles, Compose files, scripts, tests, docs | - | Yes | Phase 1 onward |
| Run tests that need no Docker (unit, parser, API with apt-installed PostgreSQL/Redis) | Re-run on Windows | Yes (Linux sandbox) | Phase 1 onward |
| Run Docker/Compose, Neo4j and Windows-specific verification | Yes | Cannot | Each phase gate |
| Create accounts, cloud resources, API keys, secrets | Yes, guided step by step | Cannot, and must never see secrets | Phase where needed |

## Your Git and update workflow (ADR-0002)

**First time (Phase 0 ZIP -> your permanent folder).** Extract the final Phase 0 ZIP into an empty folder, then run these yourself; the GitHub repository already exists and is empty:
```
git init -b main
git add .
git status
git commit -m "docs(p0): establish project baseline"
git remote add origin https://github.com/<your-username>/codebase-archaeology-engine.git
git push -u origin main
```
`git status` should list project files and **no `.env` file**. Git Credential Manager signs you in through the browser; never paste a token in chat.

**Each later phase.**
1. Extract the delivered ZIP into a temporary folder; compare its SHA-256 with the sidecar (`certutil -hashfile <zip> SHA256` in PowerShell or cmd).
2. Optionally run `python scripts/snapshot.py verify --root <temporary folder>`; it must say PASS.
3. Copy the extracted files over your permanent folder, then delete the files listed under "removed" in the phase report. Your `.env` files, `node_modules` and virtual environments are not in the ZIP and are left alone.
4. Review with `git status` and `git diff`, run the verification steps from the phase report, commit under your identity, push.
5. At the start of the next phase, run `python scripts/snapshot.py make` in your permanent folder and give me the ZIP it creates. If you changed nothing since my delivery, re-uploading my delivery ZIP is enough.

Until Python is installed (a Phase 1 prerequisite), steps 2 and 5 can be skipped for Phase 0: say "unchanged since delivery, hash <sha256>" and re-upload the delivered ZIP.

## Docker verification (run at Phase 1 start; paste the output, never any secrets)
```
docker --version
docker compose version
docker info
docker run --rm hello-world
wsl --status
```
What to look for: the first two print versions. `docker info` printing a Server section means the Docker engine is running; an error about connecting to the daemon means Docker Desktop is not running. `hello-world` prints a short success message. Docker Desktop on Windows commonly uses the WSL 2 backend, so `wsl --status` helps me diagnose problems; I will interpret the output rather than assume.

## Windows considerations I will design for
- No bash-only scripts; cross-platform tooling (Python, npm scripts, PowerShell where needed) and documented commands for PowerShell.
- Line endings are normalised by `.gitattributes`; the snapshot and spec checksums ignore CRLF differences.
- Path-length and case-insensitivity differences matter for the repository-acquisition tests (path traversal, symlink handling). Symlink-escape tests may need to run inside a Linux container.
- Where the project folder lives (Windows filesystem versus inside WSL) and how Compose services are started will be decided and explained in Phase 1.
