"""Which file of the repository does an import name? (Doc 02 s7.8, ADR-0018)

Only what the written text and the list of files can answer. No build configuration is read
(``tsconfig`` paths, classpaths, include directories), so the answer is one of:

* ``internal``   a file (or, for a Java wildcard, a package) in this repository
* ``external``   nothing in the repository could be meant: a library or the standard library
* ``ambiguous``  several files could be meant
* ``unresolved`` it points into the repository but no file answers to it
"""

import posixpath
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass

from app.analysis import ir

INTERNAL = "internal"
EXTERNAL = "external"
AMBIGUOUS = "ambiguous"
UNRESOLVED = "unresolved"
RESOLUTIONS = (INTERNAL, EXTERNAL, AMBIGUOUS, UNRESOLVED)

_SCRIPT_EXTENSIONS = (".ts", ".tsx", ".d.ts", ".js", ".jsx", ".mjs", ".cjs", ".mts", ".cts")
_TYPESCRIPT_FOR = {
    ".js": (".ts", ".tsx"),
    ".jsx": (".tsx",),
    ".mjs": (".mts",),
    ".cjs": (".cts",),
}
_ALIAS_PREFIXES = ("@/", "~/", "#")


@dataclass(frozen=True)
class Resolution:
    status: str
    target: str | None = None  # the path of the file meant, when there is exactly one


_EXTERNAL = Resolution(EXTERNAL)
_UNRESOLVED = Resolution(UNRESOLVED)
_AMBIGUOUS = Resolution(AMBIGUOUS)


def _one_of(found: Sequence[str]) -> Resolution | None:
    if not found:
        return None
    return Resolution(INTERNAL, found[0]) if len(found) == 1 else _AMBIGUOUS


class Resolver:
    def __init__(
        self,
        paths: Iterable[str],
        *,
        java_types: Mapping[str, tuple[str | None, Sequence[str]]],
    ) -> None:
        """``paths``: every file of the commit. ``java_types``: path to (package, its types)."""
        self._paths = frozenset(paths)
        self._by_name: dict[str, list[str]] = {}
        self._directories: set[str] = set()
        for path in sorted(self._paths):
            self._by_name.setdefault(posixpath.basename(path), []).append(path)
            self._directories.update(path.split("/")[:-1])
        self._index_python()
        self._index_java(java_types)

    def resolve(self, path: str, language: str, item: ir.Import) -> Resolution:
        if language == "python":
            return self._python(path, item)
        if language in ("javascript", "typescript"):
            return self._script(path, item.specifier)
        if language == "java":
            return self._java(item)
        if language in ("c", "cpp"):
            return self._include(path, item)
        if language == "shell":
            return self._source(path, item.specifier)
        return _UNRESOLVED

    # --- Python ------------------------------------------------------------------------------

    def _index_python(self) -> None:
        self._modules: dict[str, list[str]] = {}
        # (directory, name) -> file: a script's neighbours, importable only from beside it.
        self._beside: dict[tuple[str, str], str] = {}
        self._top_level: set[str] = set()
        # .py before .pyi: a stub describes the module, the source is the module.
        python = sorted(
            (p for p in self._paths if p.endswith((".py", ".pyi"))),
            key=lambda p: (p.endswith(".pyi"), p),
        )
        for path in python:
            parts = path.rsplit(".", 1)[0].split("/")
            directories = parts[:-1]
            if parts[-1] == "__init__":
                parts = parts[:-1]
            # The import root: the first directory upwards that is not itself a package.
            root = len(directories)
            while root and "/".join(directories[:root]) + "/__init__.py" in self._paths:
                root -= 1
            names = {".".join(parts)}
            if root < len(directories) or len(parts) > len(directories) + 1:
                names.add(".".join(parts[root:]))  # named from the package's root
            elif parts and len(parts) > len(directories):
                self._beside.setdefault(("/".join(directories), parts[-1]), path)
            elif parts and root == len(directories):
                names.add(parts[-1])  # a package whose parent directory is the import root
            if parts[:1] == ["src"]:
                names.add(".".join(parts[1:]))
            for name in names - {""}:
                known = self._modules.setdefault(name, [])
                stem = path.rsplit(".", 1)[0]
                if not any(other.rsplit(".", 1)[0] == stem for other in known):
                    known.append(path)
                self._top_level.add(name.split(".")[0])

    def _module(self, importer: str, name: str) -> Resolution | None:
        neighbour = self._beside.get((posixpath.dirname(importer), name))
        if neighbour is not None:
            return Resolution(INTERNAL, neighbour)
        found = self._modules.get(name, [])
        if len(found) > 1:
            # Prefer the one that shares most of the importer's directories.
            def shared(path: str) -> int:
                pairs = zip(path.split("/")[:-1], importer.split("/")[:-1], strict=False)
                count = 0
                for one, other in pairs:
                    if one != other:
                        break
                    count += 1
                return count

            best = max(shared(p) for p in found)
            found = [p for p in found if shared(p) == best]
        return _one_of(found)

    def _python_file(self, parts: Sequence[str]) -> str | None:
        base = "/".join(parts)
        prefix = f"{base}/" if base else ""
        for candidate in (f"{base}.py", f"{base}.pyi", f"{prefix}__init__.py"):
            if candidate in self._paths:
                return candidate
        return None

    def _python(self, path: str, item: ir.Import) -> Resolution:
        name = item.names[0] if item.kind == "from" and item.names else None
        if item.level:
            parts = path.split("/")[:-1]
            if item.level - 1 > len(parts):
                return _UNRESOLVED
            parts = parts[: len(parts) - (item.level - 1)]
            module = item.specifier[item.level :]
            parts += module.split(".") if module else []
            if name and name != "*":
                submodule = self._python_file([*parts, name])
                if submodule is not None:
                    return Resolution(INTERNAL, submodule)
            found = self._python_file(parts)
            return _UNRESOLVED if found is None else Resolution(INTERNAL, found)
        if name and name != "*":
            submodule_answer = self._module(path, f"{item.specifier}.{name}")
            if submodule_answer is not None:
                return submodule_answer
        answer = self._module(path, item.specifier)
        if answer is not None:
            return answer
        return _UNRESOLVED if item.specifier.split(".")[0] in self._top_level else _EXTERNAL

    # --- JavaScript and TypeScript -------------------------------------------------------------

    def _script(self, path: str, specifier: str) -> Resolution:
        if not specifier.startswith("."):
            if specifier.startswith(("/", *_ALIAS_PREFIXES)):
                return _UNRESOLVED  # an alias only the build configuration can explain
            return _EXTERNAL
        base = posixpath.normpath(posixpath.join(posixpath.dirname(path), specifier))
        if base == ".." or base.startswith("../"):
            return _UNRESOLVED
        prefix = "" if base == "." else f"{base}/"
        candidates = [base]
        stem, extension = posixpath.splitext(base)
        candidates += [stem + other for other in _TYPESCRIPT_FOR.get(extension, ())]
        candidates += [base + extension for extension in _SCRIPT_EXTENSIONS]
        candidates += [f"{prefix}index{extension}" for extension in _SCRIPT_EXTENSIONS]
        for candidate in candidates:
            if candidate in self._paths:
                return Resolution(INTERNAL, candidate)
        return _UNRESOLVED

    # --- Java ------------------------------------------------------------------------------------

    def _index_java(self, java_types: Mapping[str, tuple[str | None, Sequence[str]]]) -> None:
        self._classes: dict[str, list[str]] = {}
        self._packages: set[str] = set()
        for path, (package, names) in sorted(java_types.items()):
            if package:
                self._packages.add(package)
            for name in names:
                full = f"{package}.{name}" if package else name
                self._classes.setdefault(full, []).append(path)

    def _java(self, item: ir.Import) -> Resolution:
        name = item.specifier
        wildcard = item.names == ("*",)
        if wildcard and name in self._packages:
            return Resolution(INTERNAL)  # a package is many files
        # A nested class or a static member: drop segments until a top-level class answers.
        parts = name.split(".")
        while parts:
            answer = _one_of(self._classes.get(".".join(parts), []))
            if answer is not None:
                return answer
            if not (item.kind == "static" or parts[-1][:1].isupper()):
                break
            parts.pop()
        package = name if wildcard else name.rsplit(".", 1)[0]
        return _UNRESOLVED if package in self._packages else _EXTERNAL

    # --- C++ -------------------------------------------------------------------------------------

    def _suffix(self, target: str) -> list[str]:
        return [
            p
            for p in self._by_name.get(posixpath.basename(target), [])
            if p == target or p.endswith(f"/{target}")
        ]

    def _include(self, path: str, item: ir.Import) -> Resolution:
        target = item.specifier
        if item.kind == "include_system":
            if "/" not in target:
                return _EXTERNAL
            return _one_of(self._suffix(target)) or _EXTERNAL
        beside = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
        for candidate in (beside, target):
            if candidate in self._paths:
                return Resolution(INTERNAL, candidate)
        found = _one_of(self._suffix(target))
        if found is not None:
            return found
        first, separator, _ = target.partition("/")
        if separator and first not in (".", "..") and first not in self._directories:
            return _EXTERNAL  # "absl/types/any.h" in a repository with no absl directory
        return _UNRESOLVED

    # --- Shell -----------------------------------------------------------------------------------

    def _source(self, path: str, target: str) -> Resolution:
        if target.startswith(("/", "~")):
            return _EXTERNAL  # a file of the machine the script runs on
        if any(character in target for character in "$`*?("):
            return _UNRESOLVED  # built while the script runs
        for base in (posixpath.dirname(path), ""):  # beside the script, else from the top
            candidate = posixpath.normpath(posixpath.join(base, target))
            if candidate in self._paths:
                return Resolution(INTERNAL, candidate)
        return _UNRESOLVED
