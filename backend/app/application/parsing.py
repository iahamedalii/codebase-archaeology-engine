"""From a commit's files to symbols, imports and excerpts (Doc 02 s7, ADR-0018).

Two steps, matching the job's two stages: ``parse_files`` runs every supported file through the
parser; ``assemble`` resolves imports and shapes the rows to store. Every total is capped while it
is collected, so a repository built to be enormous cannot grow this process without limit.
"""

import hashlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Protocol
from uuid import UUID, uuid5

from app.analysis import ir
from app.analysis.inventory import FileRecord
from app.analysis.redaction import redact
from app.analysis.resolution import RESOLUTIONS, Resolver
from app.analysis.snippets import SnippetCollector, SnippetLimits

# Files are read from git this many at a time and parsed afterwards, so git is never left waiting.
READ_BATCH = 20
_MAX_TOP_TYPES = 100
_TYPE_KINDS = frozenset({"class", "interface", "enum", "record", "annotation"})
PARSEABLE = frozenset({"python", "javascript", "typescript", "java", "cpp"})


class ParserFailureError(Exception):
    """This one file could not be parsed; ``note`` says why."""

    def __init__(self, note: str) -> None:
        super().__init__(note)
        self.note = note


class ParserUnavailableError(Exception):
    """The parser cannot be started at all: the platform's fault, never the repository's."""


class Parser(Protocol):
    @property
    def memory_limited(self) -> bool | None: ...

    def parse(
        self, language: str, source: bytes, checkpoint: Callable[[], None]
    ) -> ir.ParsedFile: ...


@dataclass(frozen=True)
class AnalysisLimits:
    max_symbols: int
    max_imports: int
    max_parser_failures: int
    snippets: SnippetLimits
    max_user_snippet_bytes: int


@dataclass(frozen=True)
class FileResult:
    record: FileRecord
    status: str
    note: str | None = None
    error_lines: int = 0
    symbols: tuple[ir.Symbol, ...] = ()
    imports: tuple[ir.Import, ...] = ()


@dataclass
class Parsed:
    files: list[FileResult] = field(default_factory=list)
    java_types: dict[str, tuple[str | None, list[str]]] = field(default_factory=dict)
    snippets: SnippetCollector | None = None
    symbols_truncated: bool = False
    imports_truncated: bool = False


def parseable(records: Sequence[FileRecord]) -> list[FileRecord]:
    """The files the engine will read, in path order (so a cap always cuts the same place)."""
    return sorted(
        (
            r
            for r in records
            if r.exclusion is None and r.kind == "file" and r.language in PARSEABLE
        ),
        key=lambda r: r.path,
    )


def grammar_for(record: FileRecord) -> str:
    if record.language == "typescript" and record.path.lower().endswith(".tsx"):
        return "tsx"
    return record.language or ""


def parse_files(
    records: Sequence[FileRecord],
    read: Callable[[Sequence[str]], Iterator[tuple[str, bytes]]],
    parser: Parser,
    limits: AnalysisLimits,
    checkpoint: Callable[[], None],
) -> Parsed:
    """``records`` must come from ``parseable``. ``read(object_ids)`` yields their bytes."""
    parsed = Parsed(snippets=SnippetCollector(limits.snippets))
    cache: dict[tuple[str, str], ir.ParsedFile | str] = {}
    failures = symbols = imports = 0
    for start in range(0, len(records), READ_BATCH):
        batch = records[start : start + READ_BATCH]
        sources = dict(read(sorted({r.object_id for r in batch})))
        for record in batch:
            checkpoint()
            key = (record.object_id, grammar_for(record))
            outcome = cache.get(key)
            if outcome is None:
                if failures > limits.max_parser_failures:
                    parsed.files.append(
                        FileResult(record, ir.PARSE_SKIPPED, ir.NOTE_TOO_MANY_FAILURES)
                    )
                    continue
                try:
                    outcome = parser.parse(key[1], sources[record.object_id], checkpoint)
                except ParserFailureError as failure:
                    failures += 1
                    outcome = failure.note
                else:
                    outcome = _bounded(outcome, limits)
                cache[key] = outcome
            if isinstance(outcome, str):
                parsed.files.append(FileResult(record, ir.PARSE_FAILED, outcome))
                continue

            kept_symbols = outcome.symbols[: max(0, limits.max_symbols - symbols)]
            kept_imports = outcome.imports[: max(0, limits.max_imports - imports)]
            symbols += len(kept_symbols)
            imports += len(kept_imports)
            parsed.symbols_truncated |= len(kept_symbols) < len(outcome.symbols) or (
                outcome.truncated and len(outcome.symbols) >= ir.MAX_SYMBOLS_PER_FILE
            )
            parsed.imports_truncated |= len(kept_imports) < len(outcome.imports) or (
                outcome.truncated and len(outcome.imports) >= ir.MAX_IMPORTS_PER_FILE
            )
            if record.language == "java":
                names = [
                    s.name for s in outcome.symbols if s.parent is None and s.kind in _TYPE_KINDS
                ]
                parsed.java_types[record.path] = (outcome.package, names[:_MAX_TOP_TYPES])
            if parsed.snippets is not None:
                parsed.snippets.add_file(record.path, sources[record.object_id], kept_symbols)
            parsed.files.append(
                FileResult(
                    record,
                    outcome.status,
                    error_lines=outcome.error_lines,
                    symbols=kept_symbols,
                    imports=kept_imports,
                )
            )
    return parsed


def _bounded(result: ir.ParsedFile, limits: AnalysisLimits) -> ir.ParsedFile:
    """Nothing past the run's caps is worth keeping in the cache."""
    return replace(
        result,
        symbols=result.symbols[: limits.max_symbols],
        imports=result.imports[: limits.max_imports],
        truncated=result.truncated
        or len(result.symbols) > limits.max_symbols
        or len(result.imports) > limits.max_imports,
    )


# --- rows ------------------------------------------------------------------------------------


@dataclass
class AnalysisRows:
    """What to store. ``file_id`` is left to the store: it is looked up by ``path``."""

    files: dict[str, dict[str, Any]]  # path -> parse columns
    symbols: list[dict[str, Any]]
    imports: list[dict[str, Any]]
    snippets: list[dict[str, Any]]
    coverage: dict[str, Any]
    max_user_snippet_bytes: int


def assemble(
    run_id: UUID,
    records: Sequence[FileRecord],
    parsed: Parsed,
    limits: AnalysisLimits,
    checkpoint: Callable[[], None],
) -> AnalysisRows:
    """Resolve imports, give every row an id that is the same on a retry, and count."""
    resolver = Resolver((r.path for r in records if r.kind == "file"), java_types=parsed.java_types)
    files: dict[str, dict[str, Any]] = {}
    symbols: list[dict[str, Any]] = []
    imports: list[dict[str, Any]] = []
    symbol_ids: dict[tuple[str, int], UUID] = {}
    by_kind: dict[str, int] = {}
    by_resolution = dict.fromkeys(RESOLUTIONS, 0)
    by_language: dict[str, dict[str, int]] = {}
    totals = dict.fromkeys(ir.PARSE_STATUSES, 0)

    for result in parsed.files:
        checkpoint()
        path, language = result.record.path, result.record.language or ""
        totals[result.status] += 1
        counts = by_language.setdefault(
            language, {**dict.fromkeys(ir.PARSE_STATUSES, 0), "symbols": 0, "imports": 0}
        )
        counts[result.status] += 1
        counts["symbols"] += len(result.symbols)
        counts["imports"] += len(result.imports)
        files[path] = {
            "parse_status": result.status,
            "parse_note": result.note,
            "error_lines": result.error_lines,
            "symbol_count": len(result.symbols),
            "import_count": len(result.imports),
        }
        for index, symbol in enumerate(result.symbols):
            identifier = uuid5(run_id, f"symbol\0{path}\0{index}")
            symbol_ids[path, index] = identifier
            by_kind[symbol.kind] = by_kind.get(symbol.kind, 0) + 1
            symbols.append(
                {
                    "id": identifier,
                    "path": path,
                    "parent_id": None if symbol.parent is None else symbol_ids[path, symbol.parent],
                    "ordinal": len(symbols),
                    "kind": symbol.kind,
                    "name": redact(symbol.name),
                    "qualified_name": redact(symbol.qualified_name),
                    # A default argument or a decorator can hold a credential.
                    "signature": redact(symbol.signature),
                    "bases": [redact(value) for value in symbol.bases],
                    "annotations": [redact(value) for value in symbol.annotations],
                    "start_line": symbol.start_line,
                    "end_line": symbol.end_line,
                }
            )
        for index, item in enumerate(result.imports):
            resolution = resolver.resolve(path, language, item)
            by_resolution[resolution.status] += 1
            imports.append(
                {
                    "id": uuid5(run_id, f"import\0{path}\0{index}"),
                    "path": path,
                    "ordinal": len(imports),
                    "line": item.line,
                    "kind": item.kind,
                    "specifier": redact(item.specifier),
                    "names": list(item.names),
                    "resolution": resolution.status,
                    "target_path": resolution.target,
                }
            )

    snippets = []
    for snippet in [] if parsed.snippets is None else parsed.snippets.selected():
        symbol_id = symbol_ids.get((snippet.path, snippet.symbol_index))
        if symbol_id is None:
            continue
        snippets.append(
            {
                "id": uuid5(run_id, f"snippet\0{symbol_id}"),
                "path": snippet.path,
                "symbol_id": symbol_id,
                "kind": "symbol_definition",
                "start_line": snippet.start_line,
                "end_line": snippet.end_line,
                "content": snippet.content,
                "content_sha256": hashlib.sha256(snippet.content.encode("utf-8")).hexdigest(),
                "byte_size": snippet.byte_size,
                "redacted": snippet.redacted,
            }
        )

    coverage: dict[str, Any] = {
        "parsing": {
            "files": len(parsed.files),
            **totals,
            "by_language": by_language,
        },
        "symbols": {
            "total": len(symbols),
            "by_kind": dict(sorted(by_kind.items())),
            "truncated": parsed.symbols_truncated,
        },
        "imports": {
            "total": len(imports),
            "by_resolution": by_resolution,
            "truncated": parsed.imports_truncated,
        },
    }
    return AnalysisRows(files, symbols, imports, snippets, coverage, limits.max_user_snippet_bytes)


def snippet_coverage(stored: Sequence[Mapping[str, Any]], selected: int) -> dict[str, Any]:
    """Counted after the account's own cap has had its say."""
    return {
        "total": len(stored),
        "bytes": sum(int(s["byte_size"]) for s in stored),
        "redacted": sum(1 for s in stored if s["redacted"]),
        "left_out_by_account_limit": selected - len(stored),
    }
