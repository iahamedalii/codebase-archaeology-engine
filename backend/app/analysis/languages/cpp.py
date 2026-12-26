"""C++ and C: namespaces, types, functions, member declarations and includes. Syntax only.

One extractor for both grammars, which share these node types. C adds function-like macros and
typedefs of pointers and function pointers; a C header also lists its function prototypes, which
are its interface.

The preprocessor is not run, so macros are not expanded: code that leans on them is often read
only partly, and the file says so (``partial``).
"""

from tree_sitter import Node

from app.analysis.languages.common import Extraction, field_text

_TYPES = {"class_specifier": "class", "struct_specifier": "struct", "union_specifier": "union"}
_CLASS_KINDS = ("class", "struct", "union")
_BASE_TYPES = ("type_identifier", "qualified_identifier", "template_type")


def _function_declarator(node: Node) -> Node | None:
    """Follow pointer and reference wrappers down to the part that has the parameters."""
    current = node.child_by_field_name("declarator")
    for _ in range(20):
        if current is None or current.type in ("function_declarator", "operator_cast"):
            return current
        current = current.child_by_field_name("declarator") or next(
            (c for c in current.named_children if c.type.endswith("declarator")), None
        )
    return None


def _declared_function(declarator: Node) -> Node | None:
    """None for ``void (*name)(int)``: that declares a variable holding a function's address.

    A function that returns such a pointer nests a second parameter list inside; that one is it.
    """
    for _ in range(20):
        inner = declarator.child_by_field_name("declarator")
        if inner is None or inner.type != "parenthesized_declarator":
            return declarator
        nested = None
        pending = list(inner.named_children)
        while pending and nested is None:
            child = pending.pop()
            if child.type == "function_declarator":
                nested = child
            elif child.type.endswith("declarator"):
                pending.extend(child.named_children)
        if nested is None:
            return None
        declarator = nested
    return None


def _function(extraction: Extraction, node: Node, parent: int | None) -> int | None:
    declarator = _function_declarator(node)
    if declarator is not None and declarator.type == "function_declarator":
        declarator = _declared_function(declarator)
    if declarator is None:
        return parent
    if declarator.type == "operator_cast":
        written = extraction.text(declarator).split("(")[0].strip()
    else:
        written = extraction.text(declarator.child_by_field_name("declarator"))
    written = " ".join(written.split())
    scope, separator, name = written.rpartition("::")
    holder = extraction.kind_of(parent)
    in_class = holder in _CLASS_KINDS or bool(separator)
    owner = scope.rpartition("::")[2] if separator else ""
    if not separator and holder in _CLASS_KINDS and parent is not None:
        owner = extraction.symbols[parent].name
    if not in_class:
        kind = "function"
    elif name.split("<")[0] == owner.split("<")[0]:
        kind = "constructor"
    else:
        kind = "method"
    qualified = None
    if separator:  # defined outside its class: keep the written scope inside the namespace
        prefix = "" if parent is None else f"{extraction.symbols[parent].qualified_name}::"
        qualified = f"{prefix}{written}"
    return extraction.add_symbol(
        kind,
        name,
        parent,
        start=node,
        end=node,
        signature=extraction.signature(node, node.child_by_field_name("body")),
        qualified_name=qualified,
    )


def _bases(extraction: Extraction, node: Node) -> list[str]:
    return [
        extraction.text(base)
        for clause in node.named_children
        if clause.type == "base_class_clause"
        for base in clause.named_children
        if base.type in _BASE_TYPES
    ]


_TOP_LEVEL = frozenset(
    {
        "translation_unit",
        "preproc_ifdef",
        "preproc_if",
        "preproc_else",
        "preproc_elif",
        "linkage_specification",
        "declaration_list",
    }
)


def _typedef_name(extraction: Extraction, declarator: Node) -> str:
    """The new name inside ``*name``, ``name[4]`` or ``(*name)(int)``."""
    pending = [declarator]
    for node in pending:  # grows while read: breadth first, over the declarator only
        if node.type in ("type_identifier", "primitive_type"):
            return extraction.text(node)
        if len(pending) > 50:
            break
        pending.extend(c for c in node.named_children if c.type != "parameter_list")
    return ""


def visitor(  # type: ignore[no-untyped-def]
    extraction: Extraction, *, c: bool = False, prototypes: bool = False
):
    def named(kind: str, name: str, parent: int | None, node: Node) -> int | None:
        return extraction.add_symbol(
            kind,
            name,
            parent,
            start=node,
            end=node,
            signature=extraction.signature(node, node.child_by_field_name("body")),
            bases=_bases(extraction, node),
        )

    def visit(node: Node, parent: int | None) -> int | None:
        kind = node.type
        body = node.child_by_field_name("body")
        if kind == "namespace_definition":
            name = field_text(extraction, node, "name") or "(anonymous)"
            return named("namespace", name, parent, node)
        if kind in _TYPES and body is not None:
            return named(_TYPES[kind], field_text(extraction, node, "name"), parent, node)
        if kind == "enum_specifier" and body is not None:
            return named("enum", field_text(extraction, node, "name"), parent, node)
        if kind == "function_definition":
            return _function(extraction, node, parent)
        if kind in ("field_declaration", "declaration"):
            # Members declared in a class body. Free prototypes are left out: they would list
            # every function twice, once from the header.
            holder = node.parent
            if (
                not c  # a C struct has no member functions: ``BIT(flag);`` is a macro
                and extraction.kind_of(parent) in _CLASS_KINDS
                and holder is not None
                and holder.type in ("field_declaration_list", "template_declaration")
            ) or (
                prototypes
                and kind == "declaration"
                and parent is None
                and holder is not None
                and holder.type in _TOP_LEVEL
            ):
                _function(extraction, node, parent)
        elif kind == "preproc_function_def" and c:
            extraction.add_symbol(
                "macro",
                field_text(extraction, node, "name"),
                parent,
                start=node,
                end=node,
                signature=extraction.signature(node, node.child_by_field_name("value")),
            )
        elif kind == "type_definition" and c:
            for declarator in node.children_by_field_name("declarator"):
                named("type_alias", _typedef_name(extraction, declarator), parent, node)
        elif kind == "alias_declaration":
            named("type_alias", field_text(extraction, node, "name"), parent, node)
        elif kind == "type_definition":
            alias = node.child_by_field_name("declarator")
            if alias is not None and alias.type == "type_identifier":
                named("type_alias", extraction.text(alias), parent, node)
        elif kind == "preproc_include":
            path = node.child_by_field_name("path")
            if path is not None and path.type in ("string_literal", "system_lib_string"):
                target = extraction.text(path, 502)[1:-1]
                how = "include_quote" if path.type == "string_literal" else "include_system"
                extraction.add_import(how, target, node)
        return parent

    return visit


def c_visitor(extraction: Extraction):  # type: ignore[no-untyped-def]
    return visitor(extraction, c=True)


def c_header_visitor(extraction: Extraction):  # type: ignore[no-untyped-def]
    return visitor(extraction, c=True, prototypes=True)
