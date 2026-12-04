# Known issues

Format: `KI-nn | severity | phase | description | disposition`. Severity: critical, high, medium, low.

Specification-level conflicts, gaps and risks are tracked separately in `SPEC_ISSUES_REGISTER.md`.

| ID | Severity | Phase | Description | Disposition |
|---|---|---|---|---|
| KI-01 | low | 1 | `npm` prints "eslint@9.39.5 ... no longer supported". ESLint 9 is pinned because `eslint-plugin-jsx-a11y` (latest 6.10.2) does not support ESLint 10 and accessibility linting is required (Doc 05 s16). | Accepted (ADR-0008). Revisit when jsx-a11y supports ESLint 10, or replace the plugin by ADR. |
| KI-02 | low | 1 | TypeScript 6.0.3 (7.0.2 exists) and jsdom 29.1.1 (31.x exists) lag for compatibility: typescript-eslint requires TS < 6.1; jsdom 30+ requires Node >= 22.22.2 and your Node is 22.19.0. | Accepted (ADR-0008). Revisit at each phase start; upgrade when the blockers clear. |
| KI-03 | low | 1 | Frontend API types are hand-written; no generator (openapi-typescript needs TypeScript 5). Drift is caught by `operations.test.ts` for operation IDs and paths only, not for every field. | Accepted for 2 endpoints. Decide a generation approach in Phase 3 or 4. |
| KI-04 | medium | 1 | Not verified by the builder: any run on Windows, Python 3.13 (sandbox had 3.12.3), Docker build/run, GitHub Actions, and browser rendering (no browser in the sandbox). | Open until you run `setup/PHASE_1_VERIFICATION.md`; CI covers 3.13 and Windows once pushed. |
| KI-05 | low | 1 | In development Flask's own server also prints a request line next to the application's access log, so each request can appear twice (console mode only). Production (gunicorn with `--access-logfile -`) can likewise print two lines. | Accepted; revisit in Phase 13 observability work. |
| KI-06 | low | 1 | Dependency locks are cross-platform but resolved on Linux; a Windows-only wheel problem would show only when you run `setup`. Lock hashes are not pinned. | Open until Windows verification; hash pinning considered in Phase 13. |
