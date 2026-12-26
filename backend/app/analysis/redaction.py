"""Replace things that look like secrets before any source text is stored (ADR-0003 clause 5).

Best effort, not a guarantee: known credential formats, assignments to secret-like names, and long
high-entropy string literals. Files that usually hold secrets are never read at all
(``inventory``). Replacements keep the number of lines, so line numbers stay true.

``loose`` adds rules for unquoted values, as configuration, documents and shell scripts write
them. They are not applied to program code, where an unquoted value is an expression.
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
    r"([a-zA-Z][a-zA-Z0-9+.-]{0,20}://[^\s:/@'\"]{0,100}:)(?!\$)[^\s@/'\"]{3,200}(@)"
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


# In any language: a C macro, and a bearer token in a header line.
_DEFINED = re.compile(
    r"(#[ \t]{0,10}define[ \t]{1,10}\w{0,40}"
    r"(?:password|passwd|secret|token|api_?key|private_?key|credential)\w{0,40}[ \t]{1,10}[\"'])"
    r"([^\"'\r\n]{4,500})([\"'])",
    re.IGNORECASE,
)
_BEARER = re.compile(
    r"(\bbearer[ \t]{1,10})(?=[A-Za-z0-9._~+/=-]{0,500}\d)[A-Za-z0-9._~+/=-]{12,500}", re.I
)

# Loose rules. name = value, name: value, name := value (the value unquoted).
_SENSITIVE_KEY = (
    r"(?:password|passwd|pwd|secret|token|api[_-]?key|access[_-]?key|private[_-]?key|"
    r"client[_-]?secret|credential|authorization)"
)
_UNQUOTED = re.compile(
    rf"({_SENSITIVE_KEY}[A-Za-z0-9_.-]{{0,40}}[\"']?[ \t]{{0,10}}(?::=|\?=|\+=|=|:)[ \t]{{0,10}})"
    # The last four are shell's ``${NAME:-default}`` and friends.
    r"(?![\"'`$\[{<*(|>+?=-]|https?://|bearer\b)([^\s\"'`,;#]{4,500})",
    re.IGNORECASE,
)
# Dockerfile ``ENV NAME value``, and ``--password value``.
_SPACED = re.compile(
    rf"((?:^[ \t]{{0,20}}(?:ENV|ARG)[ \t]{{1,10}}\w{{0,40}}{_SENSITIVE_KEY}\w{{0,40}}[ \t]{{1,10}}"
    rf"|--{_SENSITIVE_KEY}(?:[ \t]{{1,10}}|=)))"
    r"(?![\"'`$\[{<=-])([^\s\"'`]{4,500})",
    re.IGNORECASE | re.MULTILINE,
)
_USER_PASSWORD = re.compile(
    r"((?:^|[ \t])(?:-u|--user)[ \t]{1,10}[^\s:'\"]{1,100}:)([^\s'\"$]{3,200})", re.MULTILINE
)


def _replace_if_secret(match: re.Match[str]) -> str:
    """Leave ordinary words alone: ``secrets: inherit``, ``password: enter``."""
    value = match[2]
    if value == PLACEHOLDER or (len(value) < 8 and value.isalpha()):
        return match[0]
    return f"{match[1]}{PLACEHOLDER}"


def _entropy(text: str) -> float:
    total = len(text)
    return -sum(n / total * math.log2(n / total) for n in Counter(text).values())


# Character tables are high in entropy and are not secrets.
_ALPHABETS = ("abcdefgh", "ABCDEFGH", "01234567", "ijklmnop", "IJKLMNOP")


_VARIABLE = re.compile(r"\$[A-Za-z_]\w*|\$[0-9@*#]")
_KEYWORD = re.compile(r"[A-Z][A-Z_-]*")


def _assigned(match: "re.Match[str]") -> str:
    value = match[2]
    if "${" in value or ("{" in value and "}" in value) or "%s" in value:
        return match[0]  # a template that builds a value, not the value
    if value.startswith("$(") or _VARIABLE.fullmatch(value):
        return match[0]  # read from somewhere else while the program runs
    if "token" in match[1].lower() and _KEYWORD.fullmatch(value):
        return match[0]  # ``"token": "BYSCORE"`` names a word of a grammar
    return f"{match[1]}{PLACEHOLDER}{match[3]}"


def _random_looking(value: str) -> bool:
    if any(run in value for run in _ALPHABETS):
        return False
    if not (any(c.isdigit() for c in value) and any(c.isalpha() for c in value)):
        return False  # words and long identifiers are not secrets
    return _entropy(value) >= (3.5 if _HEX.fullmatch(value) else 4.3)


def redact(text: str, *, loose: bool = False) -> str:
    text = _PRIVATE_KEY.sub(lambda m: PLACEHOLDER + "\n" * m.group(0).count("\n"), text)
    text = _KNOWN.sub(PLACEHOLDER, text)
    text = _URL_PASSWORD.sub(rf"\g<1>{PLACEHOLDER}\g<2>", text)
    text = _ASSIGNED.sub(_assigned, text)
    text = _DEFINED.sub(rf"\g<1>{PLACEHOLDER}\g<3>", text)
    text = _BEARER.sub(rf"\g<1>{PLACEHOLDER}", text)
    if loose:
        text = _UNQUOTED.sub(_replace_if_secret, text)
        text = _SPACED.sub(_replace_if_secret, text)
        text = _USER_PASSWORD.sub(rf"\g<1>{PLACEHOLDER}", text)
    return _LITERAL.sub(
        lambda m: f"{m[1]}{PLACEHOLDER}{m[1]}" if _random_looking(m[2]) else m[0], text
    )
