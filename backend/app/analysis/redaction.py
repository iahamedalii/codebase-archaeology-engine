"""Replace things that look like secrets before any source text is stored (ADR-0003 clause 5).

Best effort, not a guarantee: known credential formats, assignments to secret-like names, and long
high-entropy string literals. Files that usually hold secrets are never read at all
(``inventory``). Replacements keep the number of lines, so line numbers stay true.
"""

import math
import re
from collections import Counter

PLACEHOLDER = "[redacted]"

_PRIVATE_KEY = re.compile(
    r"-----BEGIN [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----"
    r".*?(?:-----END [A-Z0-9 ]{0,40}PRIVATE KEY(?: BLOCK)?-----|\Z)",
    re.DOTALL,
)
_KNOWN = re.compile(
    r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{20,255}\b"
    r"|\bgithub_pat_[A-Za-z0-9_]{20,255}\b"
    r"|\bxox[abprs]-[A-Za-z0-9-]{10,255}"
    r"|\bAIza[0-9A-Za-z_-]{35}\b"
    r"|\b(?:sk|rk|pk)_(?:live|test)_[A-Za-z0-9]{16,255}\b"
    r"|\b(?:sk|xai)-[A-Za-z0-9_-]{20,255}"
    r"|\beyJ[A-Za-z0-9_-]{8,4096}\.[A-Za-z0-9_-]{8,4096}\.[A-Za-z0-9_-]{8,4096}"
)
# scheme://user:password@host
_URL_PASSWORD = re.compile(
    r"([a-zA-Z][a-zA-Z0-9+.-]{0,20}://[^\s:/@'\"]{0,100}:)[^\s@/'\"]{3,200}(@)"
)
# password = "...", api_key: '...'
_ASSIGNED = re.compile(
    r"((?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|"
    r"client[_-]?secret|authorization)[A-Za-z0-9_]{0,30}[\"']?\s{0,10}(?::|=|=>|:=)\s{0,10}"
    r"[\"'`])([^\"'`\r\n]{6,500})([\"'`])",
    re.IGNORECASE,
)
_LITERAL = re.compile(r"([\"'`])([A-Za-z0-9+/_=-]{32,500})\1")
_HEX = re.compile(r"[0-9a-fA-F]+")


def _entropy(text: str) -> float:
    total = len(text)
    return -sum(n / total * math.log2(n / total) for n in Counter(text).values())


# Character tables are high in entropy and are not secrets.
_ALPHABETS = ("abcdefgh", "ABCDEFGH", "01234567", "ijklmnop", "IJKLMNOP")


def _assigned(match: "re.Match[str]") -> str:
    value = match[2]
    if "${" in value or ("{" in value and "}" in value) or "%s" in value:
        return match[0]  # a template that builds a value, not the value
    return f"{match[1]}{PLACEHOLDER}{match[3]}"


def _random_looking(value: str) -> bool:
    if any(run in value for run in _ALPHABETS):
        return False
    if not (any(c.isdigit() for c in value) and any(c.isalpha() for c in value)):
        return False  # words and long identifiers are not secrets
    return _entropy(value) >= (3.5 if _HEX.fullmatch(value) else 4.3)


def redact(text: str) -> str:
    text = _PRIVATE_KEY.sub(lambda m: PLACEHOLDER + "\n" * m.group(0).count("\n"), text)
    text = _KNOWN.sub(PLACEHOLDER, text)
    text = _URL_PASSWORD.sub(rf"\g<1>{PLACEHOLDER}\g<2>", text)
    text = _ASSIGNED.sub(_assigned, text)
    return _LITERAL.sub(
        lambda m: f"{m[1]}{PLACEHOLDER}{m[1]}" if _random_looking(m[2]) else m[0], text
    )
