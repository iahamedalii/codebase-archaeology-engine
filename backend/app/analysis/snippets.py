"""Capped excerpts of symbol definitions (ADR-0003). Never whole files by default.

The copy of the repository is gone when the job ends, so what is shown later must be chosen now.
Top-level definitions are kept first, then members, each in path order.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from app.analysis import ir
from app.analysis.redaction import PLACEHOLDER, redact


@dataclass(frozen=True)
class SnippetLimits:
    max_lines: int
    max_bytes: int
    max_per_run: int
    max_run_bytes: int


@dataclass(frozen=True)
class Snippet:
    path: str
    symbol_index: int
    start_line: int
    end_line: int
    content: str

    @property
    def byte_size(self) -> int:
        return len(self.content.encode("utf-8"))

    @property
    def redacted(self) -> bool:
        return PLACEHOLDER in self.content


def _excerpt(lines: Sequence[str], symbol: ir.Symbol, limits: SnippetLimits) -> tuple[str, int]:
    """The first lines of the definition within both caps: (text, last line number)."""
    taken: list[str] = []
    size = 0
    last = min(symbol.end_line, symbol.start_line + limits.max_lines - 1, len(lines))
    for line in lines[symbol.start_line - 1 : last]:
        cost = len(line.encode("utf-8")) + 1
        if size + cost > limits.max_bytes:
            if not taken:  # one enormous line: cut it
                taken.append(line.encode("utf-8")[: limits.max_bytes].decode("utf-8", "ignore"))
            break
        taken.append(line)
        size += cost
    return "\n".join(taken), symbol.start_line + len(taken) - 1


class _Bucket:
    def __init__(self, limits: SnippetLimits) -> None:
        self.items: list[Snippet] = []
        self.size = 0
        self._limits = limits

    @property
    def full(self) -> bool:
        return (
            len(self.items) >= self._limits.max_per_run or self.size >= self._limits.max_run_bytes
        )

    def add(self, snippet: Snippet) -> None:
        if not self.full and self.size + snippet.byte_size <= self._limits.max_run_bytes:
            self.items.append(snippet)
            self.size += snippet.byte_size


class SnippetCollector:
    def __init__(self, limits: SnippetLimits) -> None:
        self._limits = limits
        self._top = _Bucket(limits)
        self._nested = _Bucket(limits)

    def add_file(
        self, path: str, source: bytes, symbols: Sequence[ir.Symbol], *, loose: bool = False
    ) -> None:
        if not symbols or (self._top.full and self._nested.full):
            return
        # The whole file is redacted first, so a secret that starts above an excerpt is caught.
        text = redact(source.decode("utf-8", "replace").replace("\x00", ""), loose=loose)
        lines = [line.removesuffix("\r") for line in text.split("\n")]
        for index, symbol in enumerate(symbols):
            bucket = self._top if symbol.parent is None else self._nested
            if bucket.full:
                continue
            content, end = _excerpt(lines, symbol, self._limits)
            if content.strip():
                bucket.add(Snippet(path, index, symbol.start_line, end, content))

    def selected(self) -> list[Snippet]:
        chosen: list[Snippet] = []
        size = 0
        for snippet in [*self._top.items, *self._nested.items]:
            if len(chosen) >= self._limits.max_per_run:
                break
            if size + snippet.byte_size <= self._limits.max_run_bytes:
                chosen.append(snippet)
                size += snippet.byte_size
        return chosen
