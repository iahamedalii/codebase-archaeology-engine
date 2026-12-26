# ADR-0018: Analysis engine foundations: parser, isolation, representation and storage

- **Status:** Accepted
- **Date:** 2026-12-24
- **Phase:** 7
- **Approval:** approved by user on 2026-12-24 (D-060)
- **Related:** Doc 02 s7; Doc 01 s6; ADR-0003 (snippets), ADR-0014 (charging), ADR-0017 (acquisition); FR-05, FR-06

## Context
Five languages must be parsed from untrusted bytes, without running anything, on a worker with 512 MB. The temporary copy of the repository is gone when the job ends, so whatever is shown or retrieved later must be stored by the job.

## Decision
**Parser.** Tree-sitter 0.27.0 with the official Python, JavaScript, TypeScript (and TSX), Java and C++ grammars (MIT, wheels for Windows and Linux). It reads syntax only.

**Isolation.** The grammar is native code and ends its process when memory runs out; a crafted 1 MB C++ file needed about 3 GB. So it runs in a child process (`integrations/parser_child.py`):

- Memory: 256 MB above what the child starts with. `RLIMIT_AS` on Linux, a Job Object process limit on Windows. macOS has no limit (a warning is logged, coverage says so).
- Time: 10 s per file. Cancel and shutdown are checked while waiting.
- A file that kills the child is tried once more in a fresh child, because memory is not returned between files. 25 failed files end parsing for the run; the rest are `skipped`.
- The child gets only the environment it needs to start (no credential). It answers in JSON, and every field is type-checked on the way back.

**Representation** (`analysis/ir.py`). Per file: status (`parsed`, `partial`, `failed`, `skipped`), unreadable line count; symbols (kind, name, qualified name, containing symbol, lines, signature, declared bases, annotations); imports (kind, written specifier, names, line).

**Import resolution** (`analysis/resolution.py`) uses only the text and the file list: `internal`, `external`, `ambiguous`, `unresolved`. No build configuration is read.

**Storage** (migration `0005`): `analysis_symbols`, `analysis_imports`, parse columns on `analysis_files`, `symbol_id` on `source_snippets`. Ids are derived from run, path and position, so a retry writes the same rows. Everything is written in the one fenced transaction.

**Excerpts** (completes ADR-0003): symbol definitions only, at most 40 lines and 4 KB each, 2,000 and 2 MB per run, 20 MB per account; top-level declarations first. The whole file is redacted before an excerpt is cut. Caps on rows: 50,000 symbols and 50,000 imports per run.

**Charging** (ADR-0014): the `parsing` stage is entered only when there is something to parse. A parser that cannot start is a platform failure and is refunded.

## Alternatives considered
- Python's `ast` for Python: not error-tolerant, can crash the interpreter on deep nesting, one language only.
- One package bundling many grammars: far more native code than five languages need.
- Parsing inside the worker with a smaller file cap: a cap small enough to be safe (about 64 KB) would drop ordinary files.

## Consequences
C++ support is partial (no preprocessor). Calls and references are not extracted, so nothing about unused code can be claimed yet (Phase 11 needs an engine version bump and re-analysis). The Windows memory limit uses `ctypes` and has not been run by the builder (KI-46).

## Verification
`tests/test_engine_extraction.py`, `test_engine_results.py`, `test_parser_process.py`, `test_analysis_job.py`; smoke runs against public repositories (TE-054).

## Affected artifacts
Migration `0005`, role SQL, OpenAPI 0.4.0, engine version 0.7.0, frontend run page, `LANGUAGE_SUPPORT.md`, AM-14.

## Addendum, Phase 7.5 (2026-12-25, D-061, AM-16)
- **C and Shell** are parsed with `tree-sitter-c` 0.24.2 and `tree-sitter-bash` 0.25.1 (MIT) in the same limited child. Migration `0006` allows the `macro` symbol kind and the `source` import kind.
- **`.h` files.** C++ if the text outside comments and literals has C++ constructs (`analysis/headers.py`, linear patterns); otherwise C. A C header the C grammar cannot fully read is also tried with the C++ grammar, and the result with fewer unreadable lines is kept. In a measurement on redis, curl, numpy and fmt this gave the lowest or tied share of unreadable lines.
- **C symbols:** functions, structs, unions, enums, typedefs, function-like macros; prototypes in C headers. C structs have no methods.
- Engine version 0.7.5; OpenAPI 0.5.0 (file excerpt endpoint, `has_excerpt`).
