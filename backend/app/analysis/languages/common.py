"""What every extractor needs: a non-recursive walk, safe text, symbols and imports.

The walk uses a tree cursor and its own stack, so deeply nested input cannot exhaust Python's.
"""

from collections.abc import Callable, Sequence

from tree_sitter import Node

from app.analysis import ir

# How much source a signature is cut from before whitespace is collapsed.
_SIGNATURE_SOURCE_BYTES = 2_000


class Extraction:
    def __init__(self, source: bytes, *, separator: str = ".") -> None:
        self.source = source
        self.separator = separator
        self.package: str | None = None
        self.symbols: list[ir.Symbol] = []
        self.imports: list[ir.Import] = []
        self.truncated = False

    def text(self, node: Node | None, limit: int = ir.MAX_NAME) -> str:
        if node is None:
            return ""
        # Cut the bytes first: a node can be the whole file.
        raw = self.source[node.start_byte : min(node.end_byte, node.start_byte + limit * 4)]
        return ir.clean(raw.decode("utf-8", "replace"), limit)

    def signature(self, start: Node, body: Node | None, end: Node | None = None) -> str:
        """The declaration up to its body, on one line."""
        stop = body.start_byte if body is not None else (end or start).end_byte
        raw = self.source[start.start_byte : min(stop, start.start_byte + _SIGNATURE_SOURCE_BYTES)]
        flat = " ".join(raw.decode("utf-8", "replace").split())
        if body is None:
            flat = flat.rstrip(";").rstrip()
        else:
            flat = flat.rstrip(" {:=").rstrip()
            if flat.endswith("=>"):
                flat = flat[:-2].rstrip()
        return ir.clean(flat, ir.MAX_SIGNATURE)

    def kind_of(self, index: int | None) -> str | None:
        return None if index is None else self.symbols[index].kind

    def add_symbol(
        self,
        kind: str,
        name: str,
        parent: int | None,
        *,
        start: Node,
        end: Node,
        signature: str,
        bases: Sequence[str] = (),
        annotations: Sequence[str] = (),
        qualified_name: str | None = None,
    ) -> int | None:
        """The new symbol's index, or the parent's when there is nothing (more) to add."""
        name = " ".join(name.split())  # a template argument list can span lines
        if not name:
            return parent
        if len(self.symbols) >= ir.MAX_SYMBOLS_PER_FILE:
            self.truncated = True
            return parent
        if qualified_name is None:
            prefix = self.package if parent is None else self.symbols[parent].qualified_name
            qualified_name = name if not prefix else f"{prefix}{self.separator}{name}"
        qualified_name = " ".join(qualified_name.split())
        self.symbols.append(
            ir.Symbol(
                kind=kind,
                name=ir.clean(name, ir.MAX_NAME),
                qualified_name=ir.clean(qualified_name, ir.MAX_QUALIFIED_NAME),
                parent=parent,
                start_line=start.start_point[0] + 1,
                end_line=_last_line(start, end),
                signature=signature,
                bases=tuple(bases[: ir.MAX_LIST_ITEMS]),
                annotations=tuple(annotations[: ir.MAX_LIST_ITEMS]),
            )
        )
        return len(self.symbols) - 1

    def add_import(
        self,
        kind: str,
        specifier: str,
        node: Node,
        *,
        names: Sequence[str] = (),
        level: int = 0,
    ) -> None:
        if not specifier:
            return
        if len(self.imports) >= ir.MAX_IMPORTS_PER_FILE:
            self.truncated = True
            return
        self.imports.append(
            ir.Import(
                kind=kind,
                specifier=ir.clean(specifier, ir.MAX_SPECIFIER),
                line=node.start_point[0] + 1,
                names=tuple(names[: ir.MAX_LIST_ITEMS]),
                level=level,
            )
        )


def _last_line(start: Node, end: Node) -> int:
    """1-based. A preprocessor line includes its newline, which is not a line of its own."""
    row, column = end.end_point
    return row if column == 0 and row > start.start_point[0] else row + 1


# visit(node, containing symbol) -> the containing symbol for the node's children
Visitor = Callable[[Node, int | None], int | None]


def walk(root: Node, visit: Visitor) -> None:
    cursor = root.walk()
    parents: list[int | None] = [None]
    while True:
        node = cursor.node
        if node is None:  # not reachable: a cursor always has a node
            return
        inside = visit(node, parents[-1]) if node.is_named else parents[-1]
        if cursor.goto_first_child():
            parents.append(inside)
            continue
        while not cursor.goto_next_sibling():
            if not cursor.goto_parent():
                return
            parents.pop()


def error_line_count(root: Node) -> int:
    """How many lines fall inside something the grammar could not read."""
    if not root.has_error:
        return 0
    spans: list[tuple[int, int]] = []
    pending = [root]
    while pending:
        node = pending.pop()
        if node.is_error or node.is_missing:
            spans.append((node.start_point[0], node.end_point[0]))
        elif node.has_error:
            pending.extend(node.children)
    total, reached = 0, -1
    for first, last in sorted(spans):
        if last > reached:
            total += last - max(first - 1, reached)
            reached = last
    return max(total, 1)


def field_text(extraction: Extraction, node: Node, name: str) -> str:
    return extraction.text(node.child_by_field_name(name))
