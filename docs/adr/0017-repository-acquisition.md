# ADR-0017: Repository acquisition without a checkout

- **Status:** Accepted (approved with the Phase 6 plan, 2026-12-22, D-058; hosting part amends D-050)
- **Phase:** 6

## Decision
1. **Input is never fetched.** Only an owner and a name are taken from it; the server builds `https://github.com/<owner>/<name>.git` and `api.github.com` addresses itself.
2. **git** runs with: https only, no redirects, no hooks, no templates, no system or user configuration, no prompts, a minimal environment, tokens in environment configuration (never in arguments or addresses), its own process group, and a poll that kills the whole tree on cancel, stop, time or size. Its messages are classified and dropped.
3. **Bare fetch, no checkout** (departs from the "checkout" wording of Doc 03 s8, AM-13). Files are read from git's object store, so symlinks, traversal, reserved names, filters and hooks never reach the filesystem. Later phases parse bytes, not files.
4. **Revisions** are resolved with `git ls-remote` (no REST quota); a commit is the full hash. A retry copies the commit the first attempt recorded.
5. **Limits** (configuration): repository 200 MB (GitHub's reported size when available, and the fetched data), workspace 500 MB, 20,000 tree entries, 1 MB per file, 5 minutes per git command, history depth 100. Over a repository limit the run fails before parsing (refunded); an oversized file is left out and listed.
6. **Inventory:** each entry is included or left out with one reason. Files with secret-like names are never read (ADR-0003). Submodules and LFS pointers are reported, not fetched. Unsafe or non-UTF-8 names are counted, not stored. No content is stored.
7. **Cleanup:** the run's directory is removed on every ending; the worker sweeps directories older than the maximum job runtime plus 10 minutes; read-only git files are handled.
8. **A Phase 6 run ends `core_completed` as "acquired, not analysed"** (`coverage.analysis = not_available`, no parsing stage). Production therefore refuses `CAE_ANALYSIS_SUBMISSION_ENABLED` until Phase 7.
9. **Hosting:** none yet. The worker runs locally, in Docker capped at 512 MB; the paid-or-free decision is taken in Phase 7 with measured clone and parse memory.
10. **Cooldown (ADR-0005 clause 16):** 3 non-platform failures of one repository name within an hour refuse new runs of it for the rest of that hour.

## SSRF
Hosts are constants and redirects are refused, so a user cannot aim a request. DNS rebinding against github.com would have to defeat TLS certificate verification. No separate resolved-address check is made (it would not bind git's own lookup).

## Consequences
A renamed repository must be submitted under its new name. Repositories that fail git's object checks are not specially rejected (`fsckObjects` is off, as old public repositories often fail it).
