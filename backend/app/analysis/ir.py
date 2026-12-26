"""What the engine extracts, in one shape for every language (ADR-0018).

Names, signatures and specifiers come from repository content and are untrusted text. Everything is
length-capped here, at the source, and stripped of NUL characters (PostgreSQL cannot store them).

``to_wire`` and ``from_wire`` carry a result from the parser process to the worker as JSON. The
reader checks every type: the parser runs native code over hostile input, so its output is not
trusted either.
"""

from dataclasses import asdict, dataclass
from typing import Any

PARSE_PARSED = "parsed"
PARSE_PARTIAL = "partial"  # some lines could not be read as this language
PARSE_FAILED = "failed"
PARSE_SKIPPED = "skipped"
PARSE_STATUSES = (PARSE_PARSED, PARSE_PARTIAL, PARSE_FAILED, PARSE_SKIPPED)

NOTE_RESOURCE_LIMIT = "resource_limit"  # the parser ran out of memory or died
NOTE_TIMEOUT = "timeout"
NOTE_EXTRACTOR = "extractor_error"
NOTE_TOO_MANY_FAILURES = "too_many_failures"

SYMBOL_KINDS = (
    "class",
    "interface",
    "struct",
    "union",
    "enum",
    "record",
    "annotation",
    "type_alias",
    "namespace",
    "function",
    "method",
    "constructor",
    "macro",  # a C function-like macro
)
IMPORT_KINDS = (
    "import",
    "from",
    "require",
    "dynamic",
    "reexport",
    "static",
    "include_quote",
    "include_system",
    "source",  # a shell script running another in place
)

MAX_NAME = 200
MAX_QUALIFIED_NAME = 500
MAX_SIGNATURE = 300
MAX_SPECIFIER = 500
MAX_LIST_ITEMS = 20
MAX_SYMBOLS_PER_FILE = 5_000
MAX_IMPORTS_PER_FILE = 2_000


def clean(text: str, limit: int) -> str:
    return text.replace("\x00", "")[:limit]


@dataclass(frozen=True)
class Symbol:
    kind: str
    name: str
    qualified_name: str
    parent: int | None  # index of the containing symbol in the same file; always smaller
    start_line: int  # 1-based, inclusive
    end_line: int
    signature: str
    bases: tuple[str, ...] = ()
    annotations: tuple[str, ...] = ()


@dataclass(frozen=True)
class Import:
    kind: str
    specifier: str  # as written
    line: int
    names: tuple[str, ...] = ()
    level: int = 0  # leading dots of a relative Python import


@dataclass(frozen=True)
class ParsedFile:
    status: str
    symbols: tuple[Symbol, ...] = ()
    imports: tuple[Import, ...] = ()
    error_lines: int = 0
    package: str | None = None  # Java
    truncated: bool = False  # the per-file caps cut something off


def to_wire(result: ParsedFile) -> dict[str, Any]:
    return asdict(result)


def _text(value: Any, limit: int) -> str:
    if not isinstance(value, str):
        raise ValueError("expected text")
    return clean(value.encode("utf-8", "replace").decode("utf-8"), limit)


def _number(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value < 2**31:
        raise ValueError("expected a small non-negative number")
    return value


def _texts(value: Any) -> tuple[str, ...]:
    if not isinstance(value, (list, tuple)):  # JSON gives lists; ``to_wire`` gives tuples
        raise ValueError("expected a list")
    return tuple(_text(item, MAX_NAME) for item in value[:MAX_LIST_ITEMS])


def _symbol(index: int, raw: Any) -> Symbol:
    kind = _text(raw["kind"], 16)
    parent = None if raw["parent"] is None else _number(raw["parent"])
    if kind not in SYMBOL_KINDS or (parent is not None and parent >= index):
        raise ValueError("impossible symbol")
    start = max(1, _number(raw["start_line"]))
    return Symbol(
        kind=kind,
        name=_text(raw["name"], MAX_NAME),
        qualified_name=_text(raw["qualified_name"], MAX_QUALIFIED_NAME),
        parent=parent,
        start_line=start,
        end_line=max(start, _number(raw["end_line"])),
        signature=_text(raw["signature"], MAX_SIGNATURE),
        bases=_texts(raw["bases"]),
        annotations=_texts(raw["annotations"]),
    )


def _import(raw: Any) -> Import:
    kind = _text(raw["kind"], 16)
    if kind not in IMPORT_KINDS:
        raise ValueError("unknown import kind")
    return Import(
        kind=kind,
        specifier=_text(raw["specifier"], MAX_SPECIFIER),
        line=max(1, _number(raw["line"])),
        names=_texts(raw["names"]),
        level=_number(raw["level"]),
    )


def from_wire(raw: Any) -> ParsedFile:
    """Raises ``ValueError``, ``KeyError`` or ``TypeError`` for anything that does not fit."""
    status = _text(raw["status"], 16)
    if status not in PARSE_STATUSES:
        raise ValueError("unknown status")
    symbols = raw["symbols"][:MAX_SYMBOLS_PER_FILE]
    imports = raw["imports"][:MAX_IMPORTS_PER_FILE]
    return ParsedFile(
        status=status,
        symbols=tuple(_symbol(index, item) for index, item in enumerate(symbols)),
        imports=tuple(_import(item) for item in imports),
        error_lines=_number(raw["error_lines"]),
        package=None if raw["package"] is None else _text(raw["package"], MAX_QUALIFIED_NAME),
        truncated=bool(raw["truncated"]),
    )
