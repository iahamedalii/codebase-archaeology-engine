"""Enforces the layering in docs/MODULE_MAP.md by reading imports (no code is executed)."""

import ast
from pathlib import Path

APP = Path(__file__).resolve().parent.parent / "app"

# package -> app packages it may import (besides itself). Top-level modules (app/__init__, wsgi,
# version) compose the application and may import anything.
ALLOWED: dict[str, set[str]] = {
    "config": set(),
    "observability": set(),
    "auth": set(),
    "persistence": set(),
    # Pure rules about repository content.
    "analysis": set(),
    "application": {"analysis", "auth", "persistence", "observability"},
    "api": {"config", "observability", "auth", "application"},
    # Adapters to Redis, git, GitHub and the filesystem. They implement the application's ports.
    "integrations": {"analysis", "application"},
    # The worker process: composition roots may reach every layer below them.
    "workers": {
        "config",
        "observability",
        "auth",
        "persistence",
        "application",
        "integrations",
        "composition",
    },
}


def _imported_app_packages(path: Path) -> set[str]:
    found: set[str] = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        names: list[str] = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module]
        for name in names:
            parts = name.split(".")
            if parts[0] == "app" and len(parts) > 1:
                found.add(parts[1])
    return found


def test_packages_only_import_what_the_module_map_allows() -> None:
    violations: list[str] = []
    for package, allowed in ALLOWED.items():
        for path in (APP / package).rglob("*.py"):
            illegal = _imported_app_packages(path) - allowed - {package, "version"}
            if illegal:
                violations.append(f"{path.relative_to(APP)} imports {sorted(illegal)}")
    assert violations == []


def test_only_the_config_package_reads_the_environment() -> None:
    offenders = [
        str(p.relative_to(APP))
        for p in APP.rglob("*.py")
        if "config" not in p.parts and "os.environ" in p.read_text(encoding="utf-8")
    ]
    assert offenders == []


def test_flask_is_not_imported_by_config_or_observability() -> None:
    for package in (
        "config",
        "observability",
        "auth",
        "persistence",
        "application",
        "integrations",
        "workers",
    ):
        for path in (APP / package).rglob("*.py"):
            text = path.read_text(encoding="utf-8")
            assert "import flask" not in text and "from flask" not in text, path
