# Phase 7 report: analysis engine foundations

**Status: implemented, awaiting your verification.** Not approved. Date: 2026-12-25. Decisions: D-059, D-060, ADR-0018, AM-14.

## 1. Delivered
| Requirement (Doc 06 s10) | State |
|---|---|
| Parser libraries, versions and licences verified | Tree-sitter 0.27.0 and five grammars, MIT, locked |
| Adapters for Python, JavaScript, TypeScript, Java, C++ | Done; C++ partial |
| Shared intermediate representation | Done |
| Files, modules, symbols, imports, containment | Done; imports resolved to files where the text allows |
| Localised parse errors and coverage | Per file and per run |
| Controlled fixtures with expected results | Done |

Added by your approval: storage of symbols, imports and redacted excerpts; three read endpoints; a file view. Also: Redis default 16379, `dev.py` honours `CAE_DATABASE_URL` and `CAE_REDIS_URL`, `.github/modernize/` excluded.

## 2. Changed
- **New:** `analysis/{ir,engine,resolution,redaction,snippets}.py`, `analysis/languages/`, `application/{parsing,results}.py`, `persistence/results.py`, `integrations/{parser_child,parser_process}.py`, migration `0005_analysis_engine.py`, `FileDetail.tsx`, five test files, ADR-0018, `LANGUAGE_SUPPORT.md`.
- **Changed:** the acquisition job (stages `parsing`, `analysis`), job lifecycle, models, role SQL, settings, composition, API and OpenAPI 0.4.0, engine version 0.7.0, run page and API client, `compose.yaml`, `scripts/{dev,snapshot,verify_phase0}.py`, locks, `.env.example`. No file removed.
- **New settings:** `CAE_PARSE_*`, `CAE_ANALYSIS_MAX_*`, `CAE_SNIPPET_*` (defaults in `.env.example`).

## 3. How it works
Job: acquire, list, **parse** (child process, charged from here), **analyse** (resolve imports, choose excerpts), store in one fenced transaction, remove the copy.

## 4. Concepts
- **Syntax is not meaning.** A syntax tree gives declarations and import text. Which function a call reaches needs types and runtime behaviour, which is why calls are not claimed.
- **Error-tolerant parsing.** Tree-sitter returns a tree with error nodes, so one bad region costs those lines, not the file.
- **Isolating native code.** An out-of-memory abort cannot be caught in Python. A process boundary turns it into one failed file.
- **Idempotent writes.** Ids derived from content position (UUIDv5) let a retried job write the same rows.
- Trade-off: excerpts must be chosen during the job, so caps decide what later features can see.

## 5. Verification
Builder evidence: TE-054, including what was **NOT RUN** (Windows, Docker, browser, CI, deploy, full backend suite). Your steps: `../../setup/PHASE_7_VERIFICATION.md`.

## 6. Gate (Doc 06 s10)
Fixtures, symbols and imports, error localisation, unsupported syntax and coverage are tested by the builder's runs. The gate is met only after your verification.

## 7. Limitations and risks
KI-46 (Windows memory limit never run), KI-47 to KI-52. No new provider, credential or cost.
