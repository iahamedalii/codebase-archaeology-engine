"""JavaScript, TypeScript and TSX: one extractor, because TypeScript extends the same grammar.

Besides declarations it records what CommonJS and prototype code does: ``name = function`` and
``a.b = function`` assignments. ``require`` and ``import()`` are followed only for literal text.
"""

from tree_sitter import Node

from app.analysis.languages.common import Extraction, field_text

_FUNCTION_VALUES = frozenset({"arrow_function", "function_expression", "generator_function"})


def _string(extraction: Extraction, node: Node | None) -> str:
    """The content of a plain string literal; empty for anything computed."""
    if node is None or node.type not in ("string", "template_string"):
        return ""
    if any(child.type == "template_substitution" for child in node.children):
        return ""
    return extraction.text(node, 502)[1:-1]


def _heritage(extraction: Extraction, node: Node) -> list[str]:
    bases: list[str] = []
    for heritage in node.named_children:
        if heritage.type != "class_heritage":
            continue
        for clause in heritage.named_children:
            if clause.type == "extends_clause":
                bases += [
                    extraction.text(value) for value in clause.children_by_field_name("value")
                ]
            elif clause.type == "implements_clause":
                bases += [extraction.text(value) for value in clause.named_children]
            else:
                bases.append(extraction.text(clause))
    return bases


def _imported_names(extraction: Extraction, statement: Node) -> list[str]:
    names: list[str] = []
    for clause in statement.named_children:
        if clause.type != "import_clause":
            continue
        for child in clause.named_children:
            if child.type == "identifier":
                names.append("default")
            elif child.type == "namespace_import":
                names.append("*")
            elif child.type == "named_imports":
                names += [
                    field_text(extraction, specifier, "name")
                    for specifier in child.named_children
                    if specifier.type == "import_specifier"
                ]
    return names


def _import(extraction: Extraction, node: Node) -> None:
    source = node.child_by_field_name("source")
    if source is not None:
        names = _imported_names(extraction, node)
        extraction.add_import("import", _string(extraction, source), node, names=names)
        return
    for child in node.named_children:  # TypeScript: import x = require("y")
        if child.type == "import_require_clause":
            target = _string(extraction, child.child_by_field_name("source"))
            extraction.add_import("require", target, node)


def _reexport(extraction: Extraction, node: Node) -> None:
    source = node.child_by_field_name("source")
    if source is None:
        return
    names = [
        field_text(extraction, specifier, "name")
        for clause in node.named_children
        if clause.type == "export_clause"
        for specifier in clause.named_children
        if specifier.type == "export_specifier"
    ]
    extraction.add_import("reexport", _string(extraction, source), node, names=names or ["*"])


def _call(extraction: Extraction, node: Node) -> None:
    function = node.child_by_field_name("function")
    arguments = node.child_by_field_name("arguments")
    if function is None or arguments is None or not arguments.named_children:
        return
    target = _string(extraction, arguments.named_children[0])
    if function.type == "import":
        extraction.add_import("dynamic", target, node)
    elif function.type == "identifier" and extraction.text(function) == "require":
        extraction.add_import("require", target, node)


def visitor(extraction: Extraction):  # type: ignore[no-untyped-def]
    def symbol(
        kind: str,
        name: str,
        parent: int | None,
        node: Node,
        *,
        start: Node | None = None,
        body: Node | None = None,
        bases: list[str] | None = None,
        qualified_name: str | None = None,
    ) -> int | None:
        first = start or node
        return extraction.add_symbol(
            kind,
            name,
            parent,
            start=first,
            end=node,
            signature=extraction.signature(first, body or node.child_by_field_name("body"), node),
            bases=bases or [],
            qualified_name=qualified_name,
        )

    def visit(node: Node, parent: int | None) -> int | None:
        kind = node.type
        name = node.child_by_field_name("name")
        if kind in ("function_declaration", "generator_function_declaration", "function_signature"):
            return symbol("function", extraction.text(name), parent, node)
        if kind in ("class_declaration", "abstract_class_declaration", "class"):
            if name is None:
                return parent
            return symbol(
                "class", extraction.text(name), parent, node, bases=_heritage(extraction, node)
            )
        if kind in ("method_definition", "method_signature", "abstract_method_signature"):
            holder = node.parent
            if holder is None or holder.type not in ("class_body", "interface_body"):
                return parent  # a method of an object literal is not a declaration
            text = extraction.text(name)
            return symbol("constructor" if text == "constructor" else "method", text, parent, node)
        if kind in ("public_field_definition", "field_definition"):
            value = node.child_by_field_name("value")
            if value is not None and value.type in _FUNCTION_VALUES:
                field = name or node.child_by_field_name("property")
                return symbol(
                    "method",
                    extraction.text(field),
                    parent,
                    node,
                    body=value.child_by_field_name("body"),
                )
        elif kind == "variable_declarator":
            value = node.child_by_field_name("value")
            if value is None or name is None or name.type != "identifier":
                return parent
            if value.type in _FUNCTION_VALUES or (
                value.type == "class" and value.child_by_field_name("name") is None
            ):
                declaration = node.parent
                return symbol(
                    "class" if value.type == "class" else "function",
                    extraction.text(name),
                    parent,
                    node,
                    start=declaration,
                    body=value.child_by_field_name("body"),
                )
        elif kind == "assignment_expression":
            left = node.child_by_field_name("left")
            right = node.child_by_field_name("right")
            if (
                left is not None
                and right is not None
                and left.type == "member_expression"
                and right.type in _FUNCTION_VALUES
            ):
                return symbol(
                    "function",
                    field_text(extraction, left, "property"),
                    parent,
                    node,
                    body=right.child_by_field_name("body"),
                    qualified_name=extraction.text(left, 500),
                )
        elif kind == "interface_declaration":
            bases = [
                extraction.text(base)
                for clause in node.named_children
                if clause.type == "extends_type_clause"
                for base in clause.named_children
            ]
            return symbol("interface", extraction.text(name), parent, node, bases=bases)
        elif kind == "type_alias_declaration":
            return symbol("type_alias", extraction.text(name), parent, node)
        elif kind == "enum_declaration":
            return symbol("enum", extraction.text(name), parent, node)
        elif kind in ("internal_module", "module"):
            if name is not None:
                return symbol("namespace", extraction.text(name).strip("\"'"), parent, node)
        elif kind == "import_statement":
            _import(extraction, node)
        elif kind == "export_statement":
            _reexport(extraction, node)
        elif kind == "call_expression":
            _call(extraction, node)
        return parent

    return visit
