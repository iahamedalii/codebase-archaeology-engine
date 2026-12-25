"""Java: types, methods, constructors, the package and imports. Annotations are recorded."""

from tree_sitter import Node

from app.analysis.languages.common import Extraction, field_text

_TYPES = {
    "class_declaration": "class",
    "interface_declaration": "interface",
    "enum_declaration": "enum",
    "record_declaration": "record",
    "annotation_type_declaration": "annotation",
}
_CALLABLES = {
    "method_declaration": "method",
    "constructor_declaration": "constructor",
    "compact_constructor_declaration": "constructor",
}
_NAMES = ("identifier", "scoped_identifier")


def _annotations(extraction: Extraction, node: Node) -> list[str]:
    return [
        field_text(extraction, annotation, "name")
        for modifiers in node.named_children
        if modifiers.type == "modifiers"
        for annotation in modifiers.named_children
        if annotation.type in ("marker_annotation", "annotation")
    ]


def _bases(extraction: Extraction, node: Node) -> list[str]:
    bases: list[str] = []
    for child in node.named_children:
        if child.type == "superclass":
            bases += [extraction.text(item) for item in child.named_children]
        elif child.type in ("super_interfaces", "extends_interfaces"):
            for types in child.named_children:
                bases += [extraction.text(item) for item in types.named_children]
    return bases


def visitor(extraction: Extraction):  # type: ignore[no-untyped-def]
    def visit(node: Node, parent: int | None) -> int | None:
        kind = node.type
        if kind in _TYPES or kind in _CALLABLES:
            is_type = kind in _TYPES
            return extraction.add_symbol(
                _TYPES[kind] if is_type else _CALLABLES[kind],
                field_text(extraction, node, "name"),
                parent,
                start=node,
                end=node,
                signature=extraction.signature(node, node.child_by_field_name("body")),
                bases=_bases(extraction, node) if is_type else [],
                annotations=_annotations(extraction, node),
            )
        if kind == "package_declaration":
            for child in node.named_children:
                if child.type in _NAMES:
                    extraction.package = extraction.text(child, 500)
        elif kind == "import_declaration":
            target = next((c for c in node.named_children if c.type in _NAMES), None)
            static = any(child.type == "static" for child in node.children)
            wildcard = any(child.type == "asterisk" for child in node.named_children)
            extraction.add_import(
                "static" if static else "import",
                extraction.text(target, 500),
                node,
                names=["*"] if wildcard else [],
            )
        return parent

    return visit
