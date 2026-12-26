"""Readable excerpts of configuration, build and documentation files (ADR-0003 exception, AM-15).

These are not parsed. One excerpt per file, from the top, redacted, at most ``max_bytes``; a file
smaller than that is therefore kept whole. Secret-named files and lockfiles never get here: the
listing excludes them first.
"""

from app.analysis.redaction import redact

_EXTENSIONS = frozenset({"json", "toml", "yaml", "yml", "md", "rst", "txt"})
_NAMES = frozenset({"makefile", "gnumakefile", "dockerfile"})


def is_document(path: str) -> bool:
    name = path.rsplit("/", 1)[-1].lower()
    if name in _NAMES or name.startswith("dockerfile.") or name.endswith(".dockerfile"):
        return True
    return "." in name and name.rsplit(".", 1)[1] in _EXTENSIONS


def order(path: str) -> tuple[int, str]:
    """Shallowest first: the README and build files at the top matter most."""
    return path.count("/"), path


def excerpt(head: bytes, *, max_bytes: int) -> tuple[str, int] | None:
    """(text, its last line number), from the first bytes of a file; None if nothing to show.

    ``head`` should be longer than ``max_bytes``, so a secret lying across the cut is seen whole
    before it is replaced.
    """
    text = redact(head.decode("utf-8", "replace").replace("\x00", ""), loose=True)
    taken: list[str] = []
    size = 0
    for line in text.split("\n"):
        line = line.removesuffix("\r")
        cost = len(line.encode("utf-8")) + 1
        if size + cost > max_bytes:
            if not taken:  # one enormous line: cut it
                taken.append(line.encode("utf-8")[:max_bytes].decode("utf-8", "ignore"))
            break
        taken.append(line)
        size += cost
    while taken and not taken[-1].strip():
        taken.pop()
    return ("\n".join(taken), len(taken)) if taken else None
