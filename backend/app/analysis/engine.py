"""Bytes of one source file in, ``ParsedFile`` out (ADR-0018).

This runs inside the parser process only (``app.integrations.parser_child``). It reads bytes; it
never executes, imports or preprocesses anything from the repository.
"""

from collections.abc import Callable
from functools import cache
from typing import Any

import tree_sitter_bash
import tree_sitter_c
import tree_sitter_cpp
import tree_sitter_java
import tree_sitter_javascript
import tree_sitter_python
import tree_sitter_typescript
from tree_sitter import Language, Parser

from app.analysis import ir
from app.analysis.languages import cpp, java, javascript, python, shell
from app.analysis.languages.common import Extraction, error_line_count, walk

# grammar key -> (grammar, extractor, qualified-name separator)
_GRAMMARS: dict[str, tuple[Callable[[], object], Callable[[Extraction], Any], str]] = {
    "python": (tree_sitter_python.language, python.visitor, "."),
    "javascript": (tree_sitter_javascript.language, javascript.visitor, "."),
    "typescript": (tree_sitter_typescript.language_typescript, javascript.visitor, "."),
    "tsx": (tree_sitter_typescript.language_tsx, javascript.visitor, "."),
    "java": (tree_sitter_java.language, java.visitor, "."),
    "cpp": (tree_sitter_cpp.language, cpp.visitor, "::"),
    "c": (tree_sitter_c.language, cpp.c_visitor, "."),
    "c_header": (tree_sitter_c.language, cpp.c_header_visitor, "."),
    # A header the C grammar stumbles on is often read better by the C++ one (``parse``).
    "c_header_as_cpp": (tree_sitter_cpp.language, cpp.c_header_visitor, "."),
    "bash": (tree_sitter_bash.language, shell.visitor, "."),
}
GRAMMAR_KEYS = tuple(_GRAMMARS)


@cache
def _parser(key: str) -> Parser:
    return Parser(Language(_GRAMMARS[key][0]()))


def load_all() -> None:
    """Load every grammar up front, so a memory limit set afterwards covers parsing only."""
    for key in _GRAMMARS:
        _parser(key)


def parse(key: str, source: bytes) -> ir.ParsedFile:
    result = _parse(key, source)
    if key == "c_header" and result.error_lines:
        second = _parse("c_header_as_cpp", source)
        if second.error_lines < result.error_lines:
            return second
    return result


def _parse(key: str, source: bytes) -> ir.ParsedFile:
    _, visitor, separator = _GRAMMARS[key]
    tree = _parser(key).parse(source)
    extraction = Extraction(source, separator=separator)
    walk(tree.root_node, visitor(extraction))
    errors = error_line_count(tree.root_node)
    return ir.ParsedFile(
        status=ir.PARSE_PARTIAL if errors else ir.PARSE_PARSED,
        symbols=tuple(extraction.symbols),
        imports=tuple(extraction.imports),
        error_lines=errors,
        package=extraction.package,
        truncated=extraction.truncated,
    )
