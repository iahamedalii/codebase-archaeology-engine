"""Shell (``.sh``): functions, and the scripts run in place with ``source`` or ``.``."""

from tree_sitter import Node

from app.analysis.languages.common import Extraction

_COMPUTED = frozenset({"simple_expansion", "expansion", "command_substitution"})


def _target(extraction: Extraction, argument: Node) -> str:
    """The path as written, without quotes. A computed one keeps its variables."""
    text = extraction.text(argument, 502)
    if argument.type in ("string", "raw_string") and len(text) >= 2:
        return text[1:-1]
    return text


def visitor(extraction: Extraction):  # type: ignore[no-untyped-def]
    def visit(node: Node, parent: int | None) -> int | None:
        if node.type == "function_definition":
            body = node.child_by_field_name("body")
            return extraction.add_symbol(
                "function",
                extraction.text(node.child_by_field_name("name")),
                parent,
                start=node,
                end=node,
                signature=extraction.signature(node, body),
            )
        if node.type == "command":
            name = node.child_by_field_name("name")
            if extraction.text(name) in ("source", "."):
                argument = node.child_by_field_name("argument")
                if argument is not None and argument.type not in _COMPUTED:
                    extraction.add_import("source", _target(extraction, argument), node)
                elif argument is not None:
                    extraction.add_import("source", extraction.text(argument, 500), node)
        return parent

    return visit
