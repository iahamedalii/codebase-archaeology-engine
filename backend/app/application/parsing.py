"""From a commit's files to symbols, imports and excerpts (Doc 02 s7, ADR-0018).

Two steps, matching the job's two stages: ``parse_files`` runs every supported file through the
parser; ``assemble`` resolves imports and shapes the rows to store. ``collect_documents`` takes
excerpts of files that are read but not parsed. Every total is capped while it is collected, so a
repository built to be enormous cannot grow this process without limit.
"""

import hashlib
from collections.abc import Callable, Iterator, Mapping, Sequence
from dataclasses import dataclass, field, replace
from typing import Any, Protocol
from uuid import UUID, uuid5

from app.analysis import documents, headers, ir
from app.analysis.inventory import FileRecord
from app.analysis.redaction import PLACEHOLDER, redact
from app.analysis.resolution import RESOLUTIONS, Resolver
from app.analysis.snippets import SnippetCollector, SnippetLimits

# Files are read from git this many at a time and parsed afterwards, so git is never left waiting.
READ_BATCH = 20
_MAX_TOP_TYPES = 100
_TYPE_KINDS = frozenset({"class", "interface", "enum", "record", "annotation"})
PARSEABLE = frozenset({"python", "javascript", "typescript", "java", "c", "cpp", "shell"})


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
    document_max_bytes: int
    document_max_run_bytes: int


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
    """``record.language`` must already be settled (see ``_settled``)."""
    if record.language == "typescript" and record.path.lower().endswith(".tsx"):
        return "tsx"
    if record.language == "c" and record.path.lower().endswith(".h"):
        return "c_header"
    if record.language == "shell":
        return "bash"
    return record.language or ""


def _settled(record: FileRecord, source: bytes) -> FileRecord:
    """A ``.h`` file is listed as C; its text may say it is C++."""
    if record.language == "c" and record.path.lower().endswith(".h") and headers.is_cpp(source):
        return replace(record, language="cpp")
    return record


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
        for listed in batch:
            checkpoint()
            record = _settled(listed, sources[listed.object_id])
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
                parsed.snippets.add_file(
                    record.path,
                    sources[record.object_id],
                    kept_symbols,
                    loose=record.language == "shell",
                )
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
    languages: dict[str, str] = field(default_factory=dict)  # parsed files, as settled
    eligible_documents: int = 0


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
    languages: dict[str, str] = {}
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
        loose = language == "shell"
        languages[path] = language
        files[path] = {
            "language": language,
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
                    "name": redact(symbol.name, loose=loose),
                    "qualified_name": redact(symbol.qualified_name, loose=loose),
                    # A default argument or a decorator can hold a credential.
                    "signature": redact(symbol.signature, loose=loose),
                    "bases": [redact(value, loose=loose) for value in symbol.bases],
                    "annotations": [redact(value, loose=loose) for value in symbol.annotations],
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
                    "specifier": redact(item.specifier, loose=loose),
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
            _snippet_row(
                uuid5(run_id, f"snippet\0{symbol_id}"),
                snippet.path,
                symbol_id,
                "symbol_definition",
                (snippet.start_line, snippet.end_line),
                snippet.content,
                redacted=snippet.redacted,
            )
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
    return AnalysisRows(
        files, symbols, imports, snippets, coverage, limits.max_user_snippet_bytes, languages
    )


def wanted_documents(records: Sequence[FileRecord]) -> list[FileRecord]:
    """Files to show as text, shallowest first (so a cap keeps the ones at the top)."""
    return sorted(
        (
            r
            for r in records
            if r.exclusion is None
            and r.kind == "file"
            and r.language is None
            and r.size > 0
            and documents.is_document(r.path)
        ),
        key=lambda r: documents.order(r.path),
    )


def collect_documents(
    run_id: UUID,
    records: Sequence[FileRecord],
    read: Callable[[Sequence[str]], Iterator[tuple[str, bytes]]],
    limits: AnalysisLimits,
    checkpoint: Callable[[], None],
) -> list[dict[str, Any]]:
    """One excerpt row per document until the run's allowance is used.

    ``records`` must come from ``wanted_documents``; ``read`` yields the first bytes of each, and
    should give twice ``document_max_bytes`` so a secret lying across the cut is seen whole.
    """
    rows: list[dict[str, Any]] = []
    used = 0
    for start in range(0, len(records), READ_BATCH):
        batch = records[start : start + READ_BATCH]
        heads = dict(read(sorted({r.object_id for r in batch})))
        for record in batch:
            checkpoint()
            found = documents.excerpt(heads[record.object_id], max_bytes=limits.document_max_bytes)
            if found is None:
                continue
            content, end_line = found
            size = len(content.encode("utf-8"))
            if used + size > limits.document_max_run_bytes:
                return rows
            used += size
            rows.append(
                _snippet_row(
                    uuid5(run_id, f"file\0{record.path}"),
                    record.path,
                    None,
                    "file_excerpt",
                    (1, end_line),
                    content,
                    redacted=PLACEHOLDER in content,
                )
            )
    return rows


def _snippet_row(
    identifier: UUID,
    path: str,
    symbol_id: UUID | None,
    kind: str,
    lines: tuple[int, int],
    content: str,
    *,
    redacted: bool,
) -> dict[str, Any]:
    encoded = content.encode("utf-8")
    return {
        "id": identifier,
        "path": path,
        "symbol_id": symbol_id,
        "kind": kind,
        "start_line": lines[0],
        "end_line": lines[1],
        "content": content,
        "content_sha256": hashlib.sha256(encoded).hexdigest(),
        "byte_size": len(encoded),
        "redacted": redacted,
    }


def excerpt_coverage(
    selected: Sequence[Mapping[str, Any]], stored: Sequence[Mapping[str, Any]], eligible: int
) -> dict[str, Any]:
    """Counted after the account's own cap has had its say.

    ``eligible`` is the number of documents the run could have shown.
    """
    symbols = [s for s in stored if s["kind"] == "symbol_definition"]
    files = [s for s in stored if s["kind"] == "file_excerpt"]
    return {
        "snippets": {
            "total": len(symbols),
            "bytes": sum(int(s["byte_size"]) for s in symbols),
            "redacted": sum(1 for s in symbols if s["redacted"]),
            "left_out_by_account_limit": sum(
                1 for s in selected if s["kind"] == "symbol_definition"
            )
            - len(symbols),
        },
        "documents": {
            "eligible": eligible,
            "kept": len(files),
            "redacted": sum(1 for s in files if s["redacted"]),
        },
    }
