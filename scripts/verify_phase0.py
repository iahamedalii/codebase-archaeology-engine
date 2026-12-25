#!/usr/bin/env python3
"""Phase 0 verification (standard library only; works on Linux, macOS, Windows).

Checks:
  1. Spec baseline in docs/spec matches SPEC_MANIFEST.sha256 (line endings normalised) and has no extra files.
  2. Required Phase 0 files exist.
  3. Relative Markdown links resolve.
  4. No secret-looking strings are committed.
  5. Every PRD FR/NFR id and product acceptance criterion is present in the traceability matrix.
  6. Tracker has phases 0..14 matching Document 06.
  7. Every SI-nn referenced anywhere is defined in the issues register.
  8. .gitignore / .gitattributes contain required protections.
  9. Scope guard: no application code in Phase 0.
 10. Cross-references: ADRs have a status; every referenced D-/P-/AM-/ADR-/TE- identifier is defined.
 11. Git (only if a .git directory exists): working tree clean (warning only). A delivery ZIP has no .git; that is expected.

Exit code 0 = all checks passed, 1 = at least one failure. Warnings do not fail the run.
"""
import hashlib
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
results = []


def report(status, name, detail=""):
    results.append(status)
    print(f"[{status}] {name}" + (f" -- {detail}" if detail else ""))


def check(name, ok, detail=""):
    report("PASS" if ok else "FAIL", name, detail)


def read(p):
    return Path(p).read_text(encoding="utf-8")


def sha_lf(p):
    return hashlib.sha256(Path(p).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


# Directories that are never part of the project snapshot (mirrors EXCLUDE_DIRS in snapshot.py), so the
# checks give the same answer in a clean checkout and in a working tree with installed dependencies.
SKIP_DIRS = {".git", ".hg", ".svn", "node_modules", ".venv", "venv", "__pycache__", ".pytest_cache",
             ".mypy_cache", ".ruff_cache", "dist", "build", "coverage", ".vite", ".wrangler"}


def all_files():
    for p in ROOT.rglob("*"):
        parts = p.relative_to(ROOT).parts
        if parts[:2] == (".github", "modernize"):  # an editor extension's runtime files
            continue
        if p.is_file() and not SKIP_DIRS & set(parts[:-1]):
            yield p


# 1. spec manifest
spec = ROOT / "docs" / "spec"
manifest = spec / "SPEC_MANIFEST.sha256"
if not manifest.exists():
    check("spec manifest exists", False, str(manifest))
else:
    listed = {}
    for line in read(manifest).splitlines():
        if line.strip():
            h, name = line.split(None, 1)
            listed[name.strip().lstrip("*")] = h
    bad = [n for n, h in listed.items() if not (spec / n).exists() or sha_lf(spec / n) != h]
    extra = sorted(p.name for p in spec.glob("*.md") if p.name not in listed)
    check("spec baseline matches manifest", not bad, f"{len(listed)} files" if not bad else f"mismatch/missing: {bad}")
    check("no unlisted files in docs/spec", not extra, ", ".join(extra))
    check("spec baseline has 9 documents", len(listed) == 9, f"found {len(listed)}")

# 2. required files
required = """README.md AGENTS.md .gitignore .gitattributes .editorconfig
docs/README.md docs/CONVENTIONS.md docs/DECISION_LOG.md docs/09_Project_Status_and_Continuity.md
docs/adr/0000-template.md docs/adr/0001-specification-governance-and-tracking.md docs/adr/0002-workspace-persistence-and-delivery.md
docs/adr/0003-limited-source-snippet-persistence.md docs/adr/0004-authoritative-store-and-graph-projection-status.md
docs/adr/0005-access-quotas-and-quota-accounting.md docs/adr/0006-retention-deletion-and-github-app-disconnect.md
docs/tracking/SPEC_AMENDMENTS.md docs/setup/LOCAL_ENVIRONMENT_PLAN.md scripts/snapshot.py
docs/tracking/ROADMAP_TRACKER.md docs/tracking/REQUIREMENTS_TRACEABILITY.md docs/tracking/CAPABILITY_COVERAGE.md
docs/tracking/SPEC_ISSUES_REGISTER.md docs/tracking/KNOWN_ISSUES.md docs/tracking/TEST_EVIDENCE.md
docs/tracking/phase-reports/PHASE_0_REPORT.md docs/setup/WORKSPACE_CAPABILITIES.md docs/setup/PROVIDER_CHECKLIST.md
.github/PULL_REQUEST_TEMPLATE.md .github/ISSUE_TEMPLATE/task.md .github/ISSUE_TEMPLATE/bug.md
.github/ISSUE_TEMPLATE/decision.md .github/ISSUE_TEMPLATE/config.yml scripts/verify_phase0.py""".split()
missing = [f for f in required if not (ROOT / f).exists()]
check("required Phase 0 files exist", not missing, f"missing: {missing}" if missing else f"{len(required)} files")

# 3. relative markdown links
broken = []
for p in all_files():
    if p.suffix != ".md":
        continue
    text = re.sub(r"```.*?```", "", read(p), flags=re.S)
    text = re.sub(r"`[^`\n]*`", "", text)
    for target in re.findall(r"\]\(([^)\s]+)\)", text):
        if re.match(r"^(https?:|mailto:|#)", target):
            continue
        t = target.split("#")[0]
        if t and not (p.parent / t).exists():
            broken.append(f"{p.relative_to(ROOT)} -> {target}")
check("relative markdown links resolve", not broken, "; ".join(broken[:5]))

# 4. secret scan
patterns = {
    "private key block": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}\b"),
    "GitHub fine-grained token": re.compile(r"\bgithub_pat_[A-Za-z0-9_]{30,}\b"),
    "API key (sk-/xai- style)": re.compile(r"\b(?:sk|xai)-[A-Za-z0-9]{20,}\b"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
}
hits = []
for p in all_files():
    try:
        text = read(p)
    except (UnicodeDecodeError, OSError):
        continue
    for label, rx in patterns.items():
        if rx.search(text):
            hits.append(f"{p.relative_to(ROOT)}: {label}")
check("no secret-like strings", not hits, "; ".join(hits))

# 5. requirement traceability completeness
prd = read(spec / "01_PRD_GitHub_Codebase_Archaeology.md")
trace = read(ROOT / "docs/tracking/REQUIREMENTS_TRACEABILITY.md")
prd_ids = set(re.findall(r"^### ((?:N?FR)-\d+)", prd, flags=re.M))
trace_ids = set(re.findall(r"^\| ((?:N?FR)-\d+) \|", trace, flags=re.M))
check("traceability covers every PRD FR/NFR", prd_ids == trace_ids and len(prd_ids) == 35,
      f"PRD={len(prd_ids)} matrix={len(trace_ids)} missing={sorted(prd_ids - trace_ids)} extra={sorted(trace_ids - prd_ids)}")
sec12 = prd.split("## 12.", 1)[1].split("## 13.", 1)[0]
n_ac = len(re.findall(r"^\d+\. ", sec12, flags=re.M))
m_ac = len(re.findall(r"^\| AC-\d+ \|", trace, flags=re.M))
check("traceability covers every PRD acceptance criterion", n_ac == m_ac == 22, f"PRD={n_ac} matrix={m_ac}")

# 6. tracker phases
roadmap = read(spec / "06_Implementation_Roadmap_and_Acceptance_Gates.md")
tracker = read(ROOT / "docs/tracking/ROADMAP_TRACKER.md")
spec_phases = set(re.findall(r"^## \d+\. Phase (\d+) ", roadmap, flags=re.M))
trk_phases = set(re.findall(r"^## Phase (\d+) ", tracker, flags=re.M))
check("tracker phases 0..14 match Document 06", spec_phases == trk_phases == {str(i) for i in range(15)},
      f"spec={sorted(spec_phases, key=int)} tracker={sorted(trk_phases, key=int)}")

# 7. SI references
register = read(ROOT / "docs/tracking/SPEC_ISSUES_REGISTER.md")
defined = set(re.findall(r"^### (SI-\d+)", register, flags=re.M))
used = set()
for p in all_files():
    if p.suffix == ".md" and "spec" not in p.relative_to(ROOT).parts:
        used |= set(re.findall(r"\bSI-\d+\b", read(p)))
check("every referenced SI-nn is defined", used <= defined and len(defined) == 20,
      f"defined={len(defined)} undefined refs={sorted(used - defined)}")

# 8. ignore rules
gi = read(ROOT / ".gitignore")
need = [".env", "*.pem", "node_modules/", "__pycache__/"]
check(".gitignore protects secrets and build output", all(n in gi for n in need), f"required: {need}")
check(".gitattributes normalises line endings", "eol=lf" in read(ROOT / ".gitattributes"))

# 9. scope guard
code_ext = {".py", ".js", ".jsx", ".ts", ".tsx", ".java", ".cpp", ".cc", ".h", ".hpp", ".sql"}
# Phase 0 allowed no application code. Since Phase 0 approval (D-025) and Phase 1 authorisation, code is
# allowed only in scripts/, backend/ and frontend/ (Phase 1 scope). Anything elsewhere is still an offender.
allowed_code_roots = {"scripts", "backend", "frontend"}
offenders = [str(p.relative_to(ROOT)) for p in all_files()
             if p.suffix in code_ext and p.relative_to(ROOT).parts[0] not in allowed_code_roots]
check("scope guard: application code only in scripts/, backend/, frontend/", not offenders, ", ".join(offenders[:10]))

# 10. cross-references (decisions, amendments, ADRs, evidence)
nonspec = [p for p in all_files() if p.suffix == ".md" and "spec" not in p.relative_to(ROOT).parts]
alltext = {p: read(p) for p in nonspec}
adr_files = sorted((ROOT / "docs/adr").glob("[0-9][0-9][0-9][0-9]-*.md"))
no_status = [f.name for f in adr_files if not re.search(r"^- \*\*Status:\*\*", read(f), flags=re.M)]
check("every ADR declares a status", not no_status, ", ".join(no_status))

decision_log = read(ROOT / "docs/DECISION_LOG.md")
d_rows = re.findall(r"^\| (D-\d+) \|", decision_log, flags=re.M)
check("decision ids are unique", len(d_rows) == len(set(d_rows)) and len(d_rows) >= 17, f"{len(d_rows)} decisions")
amend_ids = set(re.findall(r"^### (AM-\d+)", read(ROOT / "docs/tracking/SPEC_AMENDMENTS.md"), flags=re.M))
adr_nums = {f.name[:4] for f in adr_files}
evidence_ids = set(re.findall(r"^## (TE-\d+)", read(ROOT / "docs/tracking/TEST_EVIDENCE.md"), flags=re.M))
used_d, used_p, used_am, used_adr, used_te = set(), set(), set(), set(), set()
for text in alltext.values():
    used_d |= set(re.findall(r"\bD-\d{3}\b", text))
    used_p |= set(re.findall(r"\bP-\d{3}\b", text))
    used_am |= set(re.findall(r"\bAM-\d{2}\b", text))
    used_adr |= {m for m in re.findall(r"\bADR-(\d{4})\b", text)}
    used_te |= set(re.findall(r"\bTE-\d{3}\b", text))
bad_d = sorted(used_d - set(d_rows))
bad_p = sorted(x for x in used_p if x not in decision_log)
check("every referenced D-nnn is defined", not bad_d, str(bad_d))
check("every referenced P-nnn appears in the decision log", not bad_p, str(bad_p))
check("every referenced AM-nn is defined", used_am <= amend_ids and len(amend_ids) >= 9, f"defined={len(amend_ids)} undefined={sorted(used_am - amend_ids)}")
bad_adr = sorted(x for x in used_adr if x != "NNNN" and x not in adr_nums)
check("every referenced ADR-nnnn exists", not bad_adr, str(bad_adr))
check("every referenced TE-nnn is recorded in TEST_EVIDENCE", used_te <= evidence_ids, f"undefined={sorted(used_te - evidence_ids)}")

# 11. git cleanliness and attribution (warnings only)
if (ROOT / ".git").exists():
    try:
        out = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True, check=True).stdout
        if out.strip():
            report("WARN", "git working tree has uncommitted changes", f"{len(out.splitlines())} paths")
        else:
            check("git working tree clean", True)
    except Exception as e:  # git missing or not a repo
        report("WARN", "git status unavailable", str(e))
else:
    report("INFO", "no .git directory", "expected in a delivery ZIP; Git is managed by the project owner (D-019)")

fails = results.count("FAIL")
print(f"\n{results.count('PASS')} passed, {fails} failed, {results.count('WARN')} warnings")
sys.exit(1 if fails else 0)
