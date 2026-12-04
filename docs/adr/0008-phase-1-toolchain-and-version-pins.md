# ADR-0008: Phase 1 toolchain and version pins

- **Status:** Accepted (delegated)
- **Date:** 2026-12-03
- **Phase:** 1
- **Approval:** not required (delegated, Document 08 section 10)
- **Related:** SI-16; NFR-10, NFR-12; Doc 02 s3.5, s3.6; Doc 07 s2

## Context
Versions were verified on 2026-12-03 against npm, PyPI and the GitHub repositories of the actions used, not from memory. Your machine is Windows 11 with Python 3.13.7 and Node 22.19.0; the sandbox has Python 3.12.3 and Node 22.23.

## Decision
**Runtimes.** Python 3.12 and 3.13 (`requires-python >=3.12,<3.14`). Node `^22.13.0 || ^24.0.0` (`engine-strict`).

**Backend (exact versions are in the lock files).** Flask 3.1.3, pydantic 2.14.4, pydantic-settings 2.16.3, gunicorn 27.0.1 (Linux only), pytest 9.2.0, ruff 0.17.6, mypy 2.4.1.
- `requirements.in` (ranges) -> `requirements.txt` (exact, cross-platform lock generated with `uv pip compile --universal`, so Windows-only packages such as `colorama` carry markers). Developers install with plain `pip -r`; uv is needed only to regenerate locks.
- `ruff` is both linter and formatter; `mypy --strict` with the pydantic plugin.

**Frontend (exact, saved with `save-exact`).** React 19.3.1, Vite 8.4.1, `@vitejs/plugin-react` 6.3.1, Tailwind 4.3.5 (`@tailwindcss/vite`), React Router 7.18.7, TanStack Query 5.108.4, Vitest 5.1.2, Testing Library, Prettier 3.10.1.

**Deliberately not the newest, and why**
| Package | Pinned | Newest seen | Reason |
|---|---|---|---|
| TypeScript | 6.0.3 | 7.0.2 | typescript-eslint 8.74 declares support for `<6.1.0` only |
| ESLint | 9.39.5 | 10.x | `eslint-plugin-jsx-a11y` 6.10.2 (latest) supports ESLint up to 9; accessibility linting is a Doc 05 requirement. npm prints a notice that ESLint 9 is no longer supported (KI-01) |
| jsdom | 29.1.1 | 31.0.1 | jsdom 30+ requires Node >= 22.22.2; your Node is 22.19.0 |
| `@types/node` | 22.20.7 | 26 | match the Node 22 runtime |
| openapi-typescript | not used | 7.13.0 | requires TypeScript 5; API types are hand-written and checked against the contract (below) |

**API contract.** `backend/openapi/openapi.json` is hand-maintained. Backend test: documented routes equal Flask routes. Frontend test: documented operation IDs and paths equal `API_OPERATIONS`. Type generation is deferred until a generator supports TypeScript 6 or the endpoint count justifies another approach (revisit in Phase 3/4).

**Logging.** Standard library `logging` with a small JSON formatter; no logging dependency.

**CI.** `actions/checkout`, `actions/setup-node`, `actions/setup-python` at v7 (latest tags; Node 24 runtime). Runners pinned to `ubuntu-24.04` and `windows-2025` rather than `ubuntu-latest`, which now points at a newer image and would change silently. Windows is included because Windows 11 is the primary platform (D-007).

## Alternatives considered
Poetry or uv as the user-facing manager (more to install on Windows); `pip freeze` locks (platform-specific, would break on Windows); Biome instead of ESLint+Prettier (weaker a11y rules); `happy-dom` instead of jsdom (less complete DOM).

## Consequences
Reproducible installs on both platforms. Three pins lag the newest release for concrete compatibility reasons; each must be revisited when the blocking package updates (tracked in KNOWN_ISSUES).

## Verification
Clean-copy `python scripts/dev.py setup` then `check` in the sandbox (TE-016). Windows install and checks are for you to run (`docs/setup/PHASE_1_VERIFICATION.md`).

## Affected artifacts
`backend/requirements*.in/.txt`, `backend/pyproject.toml`, `frontend/package.json`, `.github/workflows/ci.yml`, SI-16.
