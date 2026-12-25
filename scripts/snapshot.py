#!/usr/bin/env python3
"""Snapshot tooling for the ZIP-based delivery workflow (ADR-0002). Standard library only.

  python scripts/snapshot.py make [--out DIR] [--name FILE.zip]
        Build a snapshot ZIP of the project (plus FILE.zip.sha256). Never includes .git, secrets, caches or
        other ZIP files. The ZIP contains SNAPSHOT_MANIFEST.sha256: a SHA-256 for every file except itself.
  python scripts/snapshot.py verify [--root DIR]
        Compare a folder with the SNAPSHOT_MANIFEST.sha256 it contains: lists missing, modified and extra files.
  python scripts/snapshot.py changes OLD_MANIFEST [NEW_MANIFEST_OR_FOLDER]
        List files added, modified and removed between two manifests (or a manifest and a folder).

Exclusion rules mirror .gitignore (plus .git itself); keep the two in sync. Text files are hashed with
CRLF normalised to LF, so Windows line-ending conversion does not cause false differences.
"""
import argparse
import datetime
import fnmatch
import hashlib
import re
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFEST = "SNAPSHOT_MANIFEST.sha256"
EXCLUDE_DIRS = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache",
                ".mypy_cache", ".ruff_cache", "dist", "build", "coverage", "htmlcov", ".vite", "tmp",
                ".workspaces", ".idea", "secrets", ".wrangler"}
EXCLUDE_SUFFIXES = {".pem", ".key", ".p12", ".pyc", ".pyo", ".log", ".zip"}
EXCLUDE_NAMES = {".DS_Store", "Thumbs.db", ".coverage"}
# Whole folders by path: VS Code extension runtime files hold local user paths.
EXCLUDE_PREFIXES = ((".github", "modernize"),)
SECRET_PATTERNS = [re.compile(p) for p in (
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----", r"\bgh[pousr]_[A-Za-z0-9]{30,}\b", r"\bgithub_pat_[A-Za-z0-9_]{30,}\b",
    r"\b(?:sk|xai)-[A-Za-z0-9]{20,}\b", r"\bAKIA[0-9A-Z]{16}\b",
    r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}",
    r"api\.render\.com/deploy/srv-[A-Za-z0-9]+\?key=[A-Za-z0-9_-]{16,}")]


def excluded(rel):
    parts = rel.parts
    if any(p in EXCLUDE_DIRS for p in parts[:-1]):
        return True
    if any(parts[:len(prefix)] == prefix for prefix in EXCLUDE_PREFIXES):
        return True
    name = parts[-1]
    if ".vscode" in parts[:-1] and name != "extensions.json":
        return True
    if name in EXCLUDE_NAMES or name == MANIFEST:
        return True
    if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
        return True
    if name == ".dev.vars" or name.startswith(".dev.vars."):  # Wrangler's local secrets file
        return True
    if fnmatch.fnmatch(name, "probe-*.json") or fnmatch.fnmatch(name, "render-logs*"):  # proxy procedure
        return True  # (they contain client IP addresses)
    if Path(name).suffix.lower() in EXCLUDE_SUFFIXES or fnmatch.fnmatch(name, "credentials*.json"):
        return True
    return False


def collect(root):
    return sorted(p for p in root.rglob("*") if p.is_file() and not excluded(p.relative_to(root)))


def file_hash(path):
    data = path.read_bytes()
    if b"\0" not in data[:8192]:
        data = data.replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()


def build_manifest(root):
    return {p.relative_to(root).as_posix(): file_hash(p) for p in collect(root)}


def read_manifest(path):
    out = {}
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        if line.strip():
            h, name = line.split(None, 1)
            out[name.strip()] = h
    return out


def manifest_text(m):
    return "".join(f"{h}  {n}\n" for n, h in sorted(m.items()))


def diff(old, new):
    added = sorted(set(new) - set(old))
    removed = sorted(set(old) - set(new))
    modified = sorted(n for n in set(old) & set(new) if old[n] != new[n])
    return added, modified, removed


def cmd_make(args):
    root = ROOT
    files = collect(root)
    hits = []
    for p in files:
        try:
            text = p.read_text(encoding="utf-8")
        except (UnicodeDecodeError, OSError):
            continue
        hits += [f"{p.relative_to(root).as_posix()}" for rx in SECRET_PATTERNS if rx.search(text)]
    if hits:
        print("REFUSING to build: secret-like content in:", ", ".join(sorted(set(hits))))
        return 1
    m = {p.relative_to(root).as_posix(): file_hash(p) for p in files}
    mtext = manifest_text(m)
    out_dir = Path(args.out).resolve() if args.out else root.parent
    out_dir.mkdir(parents=True, exist_ok=True)
    name = args.name or f"codebase-archaeology-engine_snapshot_{datetime.datetime.now(datetime.timezone.utc):%Y%m%d}.zip"
    zpath = out_dir / name
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED) as z:
        for p in files:
            z.write(p, p.relative_to(root).as_posix())
        zi = zipfile.ZipInfo(MANIFEST, date_time=datetime.datetime.now().timetuple()[:6])
        zi.external_attr = 0o644 << 16
        z.writestr(zi, mtext)
    digest = hashlib.sha256(zpath.read_bytes()).hexdigest()
    (out_dir / (name + ".sha256")).write_text(f"{digest}  {name}\n", encoding="utf-8")
    print(f"snapshot : {zpath}\nfiles    : {len(files)} (+ {MANIFEST})\nzip sha256: {digest}\nsnapshot id (sha256 of manifest): "
          f"{hashlib.sha256(mtext.encode()).hexdigest()}")
    return 0


def cmd_verify(args):
    root = Path(args.root).resolve() if args.root else ROOT
    mp = root / MANIFEST
    if not mp.exists():
        print(f"FAIL: {mp} not found")
        return 1
    old, new = read_manifest(mp), build_manifest(root)
    added, modified, removed = diff(old, new)
    print(f"manifest lists {len(old)} files; folder has {len(new)} eligible files")
    for label, items in (("MISSING (in manifest, not in folder)", removed), ("MODIFIED", modified), ("EXTRA (in folder, not in manifest)", added)):
        for n in items:
            print(f"  {label}: {n}")
    ok = not (added or modified or removed)
    print("PASS: folder matches the manifest exactly" if ok else "DIFFERENCES FOUND")
    return 0 if ok else 1


def cmd_changes(args):
    old = read_manifest(args.old)
    new_arg = Path(args.new) if args.new else ROOT
    new = read_manifest(new_arg) if new_arg.is_file() else build_manifest(new_arg)
    added, modified, removed = diff(old, new)
    for title, items in (("Added", added), ("Modified", modified), ("Removed (delete these locally)", removed)):
        print(f"## {title} ({len(items)})")
        for n in items:
            print(f"- {n}")
        print()
    return 0


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("make"); m.add_argument("--out"); m.add_argument("--name"); m.set_defaults(fn=cmd_make)
    v = sub.add_parser("verify"); v.add_argument("--root"); v.set_defaults(fn=cmd_verify)
    c = sub.add_parser("changes"); c.add_argument("old"); c.add_argument("new", nargs="?"); c.set_defaults(fn=cmd_changes)
    args = ap.parse_args()
    sys.exit(args.fn(args))


if __name__ == "__main__":
    main()
