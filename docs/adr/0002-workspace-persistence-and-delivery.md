# ADR-0002: ZIP-based delivery workflow - the user owns Git and GitHub

- **Status:** Accepted - the workflow was decided by the user on 2026-12-01 (D-019). The wording below was drafted by the builder and has not yet been reviewed by the user (P-018). This ADR supersedes the earlier draft, in which the builder delivered a `.git` history and corrected commit attribution.
- **Date:** 2026-11-30 (rewritten 2026-12-01)
- **Phase:** 0 (permanent workflow for all phases)
- **Approval:** workflow decided by the user (D-019); wording review requested (P-018)
- **Related:** SI-17, SI-18; AM-09; D-003, D-007, D-008, D-019, D-020; supersedes D-009 and P-014

## Context
What I verified about my working environment (TE-001, `docs/setup/WORKSPACE_CAPABILITIES.md`):
- My sandbox can create files, run commands, install Python and npm packages, and create ZIP archives, and it has a delivery folder that returns files to you.
- Project Knowledge is a read-only copy of the specification, not a workspace I can write to.
- The environment describes my working directory as resetting between tasks. Whether anything survives into a later session is unverified, so I assume nothing does.
- I have no GitHub credentials, and none should ever be pasted into chat.
- My sandbox has no Docker and no Neo4j.

What you decided on 2026-12-01: you want to stop dealing with repository administration. You own the GitHub repository and all Git operations on your Windows computer, under your own identity. The builder does not need a remote, credentials or permission to push.

## Decision
1. **You own Git and GitHub.** Everything about the repository's version control is yours: initialising the repository, your Git identity, commits, branches, tags, remotes, pushes and history.
2. **The builder never touches that.** The builder does not create remotes, does not push, does not rewrite history, does not change or propose commit attribution, does not configure any Git identity, and does not ask for GitHub access or credentials.
3. **The builder works in its sandbox** on the project snapshot you provide at the start of each phase. Any scratch Git data or tooling inside the sandbox is working material only and is never delivered.
4. **Delivery at the end of every phase** (and whenever you ask): one complete project ZIP containing all project files, documentation, tests, tracking and the continuity update. The ZIP **excludes the `.git` directory and anything secret-like** (`.env` files, keys, credentials, caches, `node_modules`, virtual environments and other ZIPs). The exclusion rules live in `scripts/snapshot.py` and mirror `.gitignore`.
5. **Integrity.** Every ZIP contains `SNAPSHOT_MANIFEST.sha256`: a SHA-256 for every file in the ZIP except the manifest itself (line endings normalised, so Windows conversion does not matter). Outside the ZIP I provide a sidecar SHA-256 of the ZIP and a verification report, because a ZIP cannot contain its own hash.
6. **Your update procedure** (you perform it; the builder never does):
   - Extract the ZIP into a temporary folder and compare its SHA-256 with the sidecar.
   - Update your permanent local project folder from the extracted files. The phase report lists files **removed** since the previous snapshot so you can delete them.
   - Review the changes in your own Git (`git status`, `git diff`), run the phase's verification steps, commit under your own identity and push.
7. **Resuming a phase.** At the start of each phase you give me the latest project snapshot. Build it with `python scripts/snapshot.py make` (it also excludes `.git` and secrets). If nothing changed since my last delivery, re-uploading that delivery ZIP is enough. I run `python scripts/snapshot.py verify` and report one of: identical to the last delivery, or the exact files you changed. Your local edits are authoritative; I inspect them before building on them and never overwrite them silently. If I need Git facts (for example recent commit messages) I will ask you to paste the output of a command such as `git log --oneline -20`.
8. **A fresh Git history.** You will start a new local history under your own identity from the finalized Phase 0 ZIP. The seven commits in my sandbox (authored as Claude) were scratch, are not delivered and are discarded when the session ends. The earlier archive that contained `.git` is obsolete and should be deleted.
9. **Suggested commit messages and tags.** Each phase report proposes Conventional Commits messages with the phase as scope (for example `feat(p5): ...`) and a tag name such as `phase-5-approved`. They are suggestions; what you commit, how you word it and whether you credit AI assistance are entirely your decisions.
10. **Verification I cannot perform** (anything needing Docker, Neo4j, real provider accounts or credentials, or Windows-specific behavior) is written as exact steps for you and recorded as `not run` until you run it. Where possible I use apt-installed PostgreSQL and Redis in my sandbox for integration tests and label that evidence as sandbox evidence.
11. **Project Knowledge copy.** After each phase you replace Document 09 in Project Knowledge with `docs/09_Project_Status_and_Continuity.md` from the delivery, so the two never diverge.

## Rationale
- It removes an entire class of problems (credentials in my sandbox, commit attribution, force-push risks, diverging remotes) by giving one party ownership of version control.
- A ZIP plus a per-file manifest is verifiable on any machine and does not depend on any sandbox surviving.
- Excluding `.git` and secrets by rule, in a script, is safer than excluding them by habit.

## What this means for the actual project
First time (Phase 0 -> your permanent folder), commands you run yourself; the remote already exists and is empty:
```
git init -b main
git add .
git status
git commit -m "docs(p0): establish project baseline"
git remote add origin https://github.com/<your-username>/codebase-archaeology-engine.git
git push -u origin main
```
Check `git status` before committing: it should list the project files and no `.env` file. Git Credential Manager (installed with Git for Windows) handles the GitHub sign-in in your browser; no tokens in chat.

Every later phase: I deliver a ZIP, you update your folder, review, commit and push. At the next phase start you give me the snapshot. You will need Python (3.9 or newer) for `scripts/snapshot.py`; it becomes a Phase 1 prerequisite. Until then, "unchanged since delivery X, hash Y" plus re-uploading the delivered ZIP works.

## Alternatives considered
- **I push to GitHub with a token:** needs a secret in my sandbox; rejected (Document 08 section 7).
- **Deliver a ZIP that includes `.git` and have me manage attribution** (the previous draft): rejected by you; it kept repository administration in the loop.
- **Patches or Git bundles instead of full ZIPs:** lighter, but easier to apply wrongly on Windows and harder to inspect.
- **I clone your public repository at the start of a session:** rejected; the builder needs no GitHub access.
- **Rely on sandbox persistence:** unverified; a silent loss would destroy work.

## Consequences
- The builder has no commit history for your repository. Facts that live only in Git must be pasted by you when needed. Document 08 section 4.1 asks the builder to inspect Git status and history; snapshot verification plus the tracking documents replace that (AM-09).
- A deleted file in a later phase is only removed from your folder if you act on the "removed files" list in the phase report. `scripts/snapshot.py verify` lists files that are missing, modified or extra, which catches mistakes.
- If you edit files between phases, the snapshot you provide must include those edits, otherwise I would be working from stale files. The manifest check exists to catch this.
- Python becomes a prerequisite on your machine at Phase 1.

## Verification
- `scripts/snapshot.py` tested: build, exclusions (`.git`, `.env*`, keys, caches, ZIPs), manifest verify, tamper detection, CRLF robustness, refusal to package secret-like content (TE-009).
- The final Phase 0 ZIP is extracted into an empty directory and verified with `snapshot.py verify` and `verify_phase0.py`, and contains no `.git` (TE-010).

## Affected artifacts
`docs/CONVENTIONS.md`, `AGENTS.md`, `docs/09_Project_Status_and_Continuity.md`, `docs/setup/LOCAL_ENVIRONMENT_PLAN.md`, `docs/setup/WORKSPACE_CAPABILITIES.md`, `docs/tracking/SPEC_AMENDMENTS.md` (AM-09), every phase report.
