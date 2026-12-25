"""Python: classes, functions, methods and import statements."""

from tree_sitter import Node

from app.analysis.languages.common import Extraction, field_text


def _decorated(extraction: Extraction, node: Node) -> tuple[Node, list[str]]:
    """The node that starts the definition, and its decorators."""
    parent = node.parent
    if parent is None or parent.type != "decorated_definition":
        return node, []
    decorators = [
        extraction.text(child).lstrip("@").strip()
        for child in parent.children
        if child.type == "decorator"
    ]
    return parent, decorators


def _imported_name(extraction: Extraction, node: Node) -> str:
    if node.type == "aliased_import":
        return field_text(extraction, node, "name")
    return extraction.text(node)


def _from_import(extraction: Extraction, node: Node) -> None:
    module = node.child_by_field_name("module_name")
    level, specifier = 0, extraction.text(module, 500)
    if module is not None and module.type == "relative_import":
        for child in module.children:
            if child.type == "import_prefix":
                level = len(extraction.text(child).strip())
    names = [
        _imported_name(extraction, child) for child in node.children_by_field_name("name")
    ] or ["*"]
    # One entry per name: "from package import a, b" can reach two different files.
    for name in names:
        extraction.add_import("from", specifier, node, names=[name], level=level)


def visitor(extraction: Extraction):  # type: ignore[no-untyped-def]
    def visit(node: Node, parent: int | None) -> int | None:
        kind = node.type
        if kind == "class_definition":
            start, decorators = _decorated(extraction, node)
            superclasses = node.child_by_field_name("superclasses")
            bases = (
                []
                if superclasses is None
                else [
                    extraction.text(child)
                    for child in superclasses.named_children
                    if child.type not in ("keyword_argument", "comment")
                ]
            )
            return extraction.add_symbol(
                "class",
                field_text(extraction, node, "name"),
                parent,
                start=start,
                end=node,
                signature=extraction.signature(node, node.child_by_field_name("body")),
                bases=bases,
                annotations=decorators,
            )
        if kind == "function_definition":
            start, decorators = _decorated(extraction, node)
            return extraction.add_symbol(
                "method" if extraction.kind_of(parent) == "class" else "function",
                field_text(extraction, node, "name"),
                parent,
                start=start,
                end=node,
                signature=extraction.signature(node, node.child_by_field_name("body")),
                annotations=decorators,
            )
        if kind == "import_statement":
            for child in node.children_by_field_name("name"):
                extraction.add_import("import", _imported_name(extraction, child), node)
        elif kind == "import_from_statement":
            _from_import(extraction, node)
        elif kind == "future_import_statement":
            extraction.add_import("from", "__future__", node)
        return parent

    return visit
