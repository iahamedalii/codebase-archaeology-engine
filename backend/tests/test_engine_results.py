"""Import resolution, redaction, excerpt selection and the run's totals (ADR-0018)."""

from collections.abc import Callable, Iterator, Sequence
from uuid import uuid4

import pytest

from app.analysis import ir
from app.analysis.inventory import FileRecord
from app.analysis.redaction import redact
from app.analysis.resolution import Resolver
from app.analysis.snippets import SnippetCollector, SnippetLimits
from app.application.parsing import (
    AnalysisLimits,
    ParserFailureError,
    assemble,
    parse_files,
    parseable,
)

PATHS = [
    "src/pkg/__init__.py",
    "src/pkg/a.py",
    "src/pkg/sub/__init__.py",
    "src/pkg/sub/b.py",
    "scripts/tool.py",
    "scripts/random.py",
    "tests/test_x.py",
    "tests/helpers.py",
    "backend/app/__init__.py",
    "backend/app/x.py",
    "web/a.ts",
    "web/b/index.ts",
    "web/c.js",
    "include/fmt/core.h",
    "src/core.cc",
    "src/local.h",
    "one/util.h",
    "two/util.h",
]


@pytest.mark.parametrize(
    ("importer", "specifier", "names", "level", "expected"),
    [
        ("src/pkg/a.py", "pkg.sub.b", (), 0, ("internal", "src/pkg/sub/b.py")),
        ("tests/test_x.py", "helpers", (), 0, ("internal", "tests/helpers.py")),
        # A script beside another directory does not shadow the standard library.
        ("tests/test_x.py", "random", (), 0, ("external", None)),
        ("scripts/tool.py", "random", (), 0, ("internal", "scripts/random.py")),
        ("tests/test_x.py", "app.x", (), 0, ("internal", "backend/app/x.py")),
        ("src/pkg/sub/b.py", "..", ("a",), 2, ("internal", "src/pkg/a.py")),
        ("tests/test_x.py", "pkg", ("a",), 0, ("internal", "src/pkg/a.py")),
        ("tests/test_x.py", "pkg.nothing", (), 0, ("unresolved", None)),
        ("tests/test_x.py", "requests", (), 0, ("external", None)),
    ],
)
def test_python_imports(
    importer: str, specifier: str, names: tuple[str, ...], level: int, expected: tuple[str, object]
) -> None:
    item = ir.Import("from" if names else "import", specifier, 1, names, level)

    answer = Resolver(PATHS, java_types={}).resolve(importer, "python", item)

    assert (answer.status, answer.target) == expected


@pytest.mark.parametrize(
    ("language", "importer", "kind", "specifier", "expected"),
    [
        ("typescript", "web/c.js", "import", "./a", ("internal", "web/a.ts")),
        ("typescript", "web/a.ts", "import", "./b", ("internal", "web/b/index.ts")),
        ("typescript", "web/a.ts", "import", "./c.js", ("internal", "web/c.js")),
        ("typescript", "web/a.ts", "import", "../../x", ("unresolved", None)),
        ("typescript", "web/a.ts", "import", "@/y", ("unresolved", None)),
        ("typescript", "web/a.ts", "import", "react", ("external", None)),
        ("cpp", "src/core.cc", "include_quote", "local.h", ("internal", "src/local.h")),
        ("cpp", "src/core.cc", "include_quote", "fmt/core.h", ("internal", "include/fmt/core.h")),
        ("cpp", "src/core.cc", "include_quote", "util.h", ("ambiguous", None)),
        ("cpp", "src/core.cc", "include_quote", "fmt/no.h", ("unresolved", None)),
        ("cpp", "src/core.cc", "include_quote", "absl/x.h", ("external", None)),
        ("cpp", "src/core.cc", "include_system", "vector", ("external", None)),
    ],
)
def test_script_and_include_imports(
    language: str, importer: str, kind: str, specifier: str, expected: tuple[str, object]
) -> None:
    item = ir.Import(kind, specifier, 1)

    answer = Resolver(PATHS, java_types={}).resolve(importer, language, item)

    assert (answer.status, answer.target) == expected


@pytest.mark.parametrize(
    ("kind", "specifier", "names", "expected"),
    [
        ("import", "a.b.Outer", (), ("internal", "a/b/Outer.java")),
        ("import", "a.b.Outer.Inner", (), ("internal", "a/b/Outer.java")),
        ("static", "a.b.Outer.VALUE", (), ("internal", "a/b/Outer.java")),
        ("import", "a.b", ("*",), ("internal", None)),
        ("import", "a.b.Missing", (), ("unresolved", None)),
        ("import", "java.util.List", (), ("external", None)),
    ],
)
def test_java_imports(
    kind: str, specifier: str, names: tuple[str, ...], expected: tuple[str, object]
) -> None:
    resolver = Resolver(["a/b/Outer.java"], java_types={"a/b/Outer.java": ("a.b", ["Outer"])})

    answer = resolver.resolve("a/b/Outer.java", "java", ir.Import(kind, specifier, 1, names))

    assert (answer.status, answer.target) == expected


@pytest.mark.parametrize(
    "secret",
    [
        'password = "hunter2-very-secret"',
        "client_secret: 'abc123abc123'",
        'url = "postgres://user:p4ssw0rd@db/x"',
        "ghp_" + "a1" * 20,
        "AKIA" + "ABCD1234" * 2,
        'h = "9f86d081884c7d659a2feaa0c55ad015a3bf4f1b"',
    ],
)
def test_things_that_look_like_secrets_are_replaced(secret: str) -> None:
    assert "[redacted]" in redact(secret)


@pytest.mark.parametrize(
    "innocent",
    [
        'alphabet = "abcdefghijklmnopqrstuvwxyz0123456789"',
        "Authorization: `Bearer ${token}`",
        'name = "test_parameter_name_identifier_check_follows_the_table"',
        "def password_reset(token: str) -> None:",
    ],
)
def test_ordinary_code_is_left_alone(innocent: str) -> None:
    assert redact(innocent) == innocent


def test_redacting_a_key_block_keeps_the_line_numbers() -> None:
    marker = "-----{} RSA PRIVATE " + "KEY-----"  # split, so secret scans stay strict
    text = f"a\n{marker.format('BEGIN')}\nMIIE\nxyz\n{marker.format('END')}\nb"

    cleaned = redact(text)

    assert "MIIE" not in cleaned
    assert cleaned.count("\n") == text.count("\n")


def _symbol(start: int, end: int, parent: int | None = None) -> ir.Symbol:
    return ir.Symbol("function", "f", "f", parent, start, end, "f()")


def test_excerpts_are_capped_and_top_level_ones_come_first() -> None:
    source = "".join(f"line {n}\n" for n in range(1, 101)).encode()
    collector = SnippetCollector(SnippetLimits(5, 1_000, 2, 10_000))

    collector.add_file("a.py", source, [_symbol(1, 90), _symbol(10, 20, 0), _symbol(50, 60)])

    chosen = collector.selected()
    assert [(s.symbol_index, s.start_line, s.end_line) for s in chosen] == [(0, 1, 5), (2, 50, 54)]


def test_an_excerpt_stops_at_its_byte_cap_even_inside_one_line() -> None:
    collector = SnippetCollector(SnippetLimits(40, 100, 10, 10_000))

    collector.add_file("a.js", b"x" * 5_000, [_symbol(1, 1)])

    assert collector.selected()[0].byte_size == 100


# --- the run's totals ----------------------------------------------------------------------------


class FakeParser:
    """Two symbols and one import for every file; fails for sources that say so."""

    memory_limited = True

    def __init__(self) -> None:
        self.calls = 0

    def parse(self, language: str, source: bytes, checkpoint: Callable[[], None]) -> ir.ParsedFile:
        self.calls += 1
        if source.startswith(b"bad"):
            raise ParserFailureError("resource_limit")
        symbols = (_symbol(1, 1), _symbol(1, 1, 0))
        return ir.ParsedFile("parsed", symbols, (ir.Import("import", "os", 1),))


def _record(path: str, object_id: str) -> FileRecord:
    return FileRecord(path, "file", 10, object_id, "python", None)


def _read(blobs: dict[str, bytes]) -> Callable[[Sequence[str]], Iterator[tuple[str, bytes]]]:
    return lambda ids: ((identifier, blobs[identifier]) for identifier in ids)


def _limits(**overrides: int) -> AnalysisLimits:
    values = {"max_symbols": 1_000, "max_imports": 1_000, "max_parser_failures": 25, **overrides}
    return AnalysisLimits(
        snippets=SnippetLimits(40, 4_096, 100, 100_000), max_user_snippet_bytes=100_000, **values
    )


def test_identical_files_are_parsed_once_and_listed_twice() -> None:
    parser = FakeParser()
    records = parseable([_record("b.py", "1"), _record("a.py", "1")])

    parsed = parse_files(records, _read({"1": b"x = 1"}), parser, _limits(), lambda: None)

    assert parser.calls == 1
    assert [f.record.path for f in parsed.files] == ["a.py", "b.py"]


def test_totals_are_cut_in_path_order_and_the_cut_is_reported() -> None:
    records = parseable([_record(f"{n}.py", str(n)) for n in range(4)])
    blobs = {str(n): b"x = 1" for n in range(4)}
    limits = _limits(max_symbols=3, max_imports=2)

    parsed = parse_files(records, _read(blobs), FakeParser(), limits, lambda: None)
    rows = assemble(uuid4(), records, parsed, limits, lambda: None)

    assert (rows.coverage["symbols"]["total"], rows.coverage["symbols"]["truncated"]) == (3, True)
    assert (rows.coverage["imports"]["total"], rows.coverage["imports"]["truncated"]) == (2, True)
    assert [s["path"] for s in rows.symbols] == ["0.py", "0.py", "1.py"]
    assert rows.symbols[1]["parent_id"] == rows.symbols[0]["id"]


def test_after_too_many_failures_the_rest_is_skipped_not_attempted() -> None:
    records = parseable([_record(f"{n}.py", str(n)) for n in range(5)])
    blobs = {str(n): b"bad" for n in range(5)}
    parser = FakeParser()

    parsed = parse_files(
        records, _read(blobs), parser, _limits(max_parser_failures=1), lambda: None
    )

    assert parser.calls == 2
    assert [f.status for f in parsed.files] == ["failed", "failed", "skipped", "skipped", "skipped"]


def test_row_ids_are_the_same_when_the_work_is_repeated() -> None:
    run_id, limits = uuid4(), _limits()
    records = parseable([_record("a.py", "1")])

    def once() -> list[object]:
        parsed = parse_files(records, _read({"1": b"x = 1"}), FakeParser(), limits, lambda: None)
        rows = assemble(run_id, records, parsed, limits, lambda: None)
        return [r["id"] for r in [*rows.symbols, *rows.imports, *rows.snippets]]

    assert once() == once()
