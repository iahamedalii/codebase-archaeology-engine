# Phase 7 handoff: analysis engine foundations

Prepared 2026-12-23 at the end of Phase 6. **Phase 7 is not authorized by this document**, and Phase 6 is not approved until you say so. If verification leads to fixes, use the snapshot that contains them.

## 1. Read first
This file; `docs/09_Project_Status_and_Continuity.md`; `tracking/phase-reports/PHASE_6_REPORT.md`; ADR-0017, ADR-0015, ADR-0014, ADR-0003, ADR-0004; Documents 02 s7, 01 s6, 06 s10, 06a s2. The source ZIP is the implementation.

## 2. Starting state
Phases 0 to 5 approved; Phase 6 implemented and, when Phase 7 starts, verified. Schema `0004`. Live: API, frontend, Supabase. No worker or hosted Redis. Production submission is refused by `Settings`.

## 3. Scope and gate (Doc 06 s10)
Verify parser libraries and grammar versions and licences; language adapters for Python, JavaScript, TypeScript, Java and C++; a shared intermediate representation; files, modules, symbols, imports, containment; localised parse errors and coverage; controlled fixtures with expected results. **Gate:** fixtures, symbols and imports, error localisation, unsupported syntax and coverage tested; support levels honest.

## 4. What Phase 6 left ready
| Piece | Where |
|---|---|
| Included files with language, in `analysis_files` | `analysis/inventory.py` (`exclusion is None`) |
| File bytes without a checkout | `Git.heads` reads the first bytes; add a full-blob reader beside it |
| The job, before the copy is removed | `application/acquisition.py`: parse between `inventory` and `persistence` |
| `context.enter_stage("parsing")` starts the charged phase | ADR-0014: enter it only when parsing really starts |
| Coverage to extend | `inventory.coverage` (`analysis: not_available` today) |
| Fixture repository builder | `backend/tests/git_fixtures.py` |

## 5. Settle before code
1. **Hosting and Redis** (D-058), using your `docker stats` figures; verify prices then. Any cost needs approval (D-029).
2. **Parser choice** (Tree-sitter is the candidate): wheels for Windows and Linux, licences, memory.
3. **Opening submission in production:** remove the `Settings` guard only with a worker, hosted Redis, the `cae_worker` role (`backend/sql/worker_role.sql`) and the proxy-chain result (KI-09).
4. **Snippets and secret redaction** (ADR-0003) and schema for symbols and dependencies (ADR-0004).

## 6. Rules carried in
Never execute or import repository code; parsers receive bytes. Parse memory must be bounded (run it in the forked job). `pytest` turns warnings into errors. You run all tests; ask before assuming sandbox permissions again. Migrations stay compatible with the previous release.

## 7. Open items
KI-09, KI-19, KI-22, KI-23, KI-28, KI-29, KI-36 (if not confirmed), KI-38 to KI-43.
