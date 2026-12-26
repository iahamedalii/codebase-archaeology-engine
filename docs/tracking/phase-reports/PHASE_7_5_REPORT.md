# Phase 7.5 report: C, Shell, document excerpts

**Status: implemented, awaiting your verification.** Date: 2026-12-25. Decisions: D-061; AM-15, AM-16. Phase 7 is approved together with this.

## 1. Delivered
| Requested | Result |
|---|---|
| Two stale tests | Fixed |
| C and C headers, symbols and imports | Done; C is partial |
| Shell symbols and imports | Done; good with gaps |
| Redacted excerpts of configuration, build and document files, shown in the UI | Done; images and binaries stay names only |
| Ctrl+C on Windows (KI-36) | 5 s queue wait on Windows only; **unverified there** |

Also: redaction of unquoted secrets (a gap in Phase 7).

## 2. Changed
- **New:** `analysis/{headers,documents}.py`, `analysis/languages/shell.py`, migration `0006`, `tests/test_worker_idle_wait.py`.
- **Changed:** C++ extractor (now C too), engine, inventory, redaction, resolution, parsing, acquisition job, results, API (`GET .../files/{file_id}/excerpt`, `has_excerpt`), OpenAPI 0.5.0, engine 0.7.5, settings (`CAE_DOCUMENT_*`, `CAE_WORKER_IDLE_WAIT_SECONDS`), worker entry point, frontend file view, locks, docs. No file removed.

## 3. Concepts
- **One grammar is not one language.** `.h` is shared by C and C++; the choice uses the text, then the parse with fewer errors.
- **Redaction differs by file type.** In code an unquoted value is an expression; in YAML or shell it is the value itself.
- **Signals and blocking reads.** POSIX interrupts a blocking read so a handler runs at once; Windows does not, so the worker returns from the read regularly.

## 4. Verification
TE-057, including what was **NOT RUN**. Your steps: `../../setup/PHASE_7_5_VERIFICATION.md`.

## 5. Limitations
KI-36 (until you test), KI-47, KI-49, KI-50, KI-53 to KI-55.
