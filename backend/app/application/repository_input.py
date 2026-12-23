"""Turning what a person typed into a repository name, safely (ADR-0017, Doc 03 s5).

The text is **never fetched**. Only an owner and a name are taken from it, and the server builds
every address itself from those two checked parts. So there is no URL for an attacker to aim.
"""

import re

from app.application.errors import InvalidRequestError

MAX_INPUT_LENGTH = 300
_HOSTS = ("github.com", "www.github.com")
# GitHub's own rules: owners are letters, digits and single hyphens; names also allow "." and "_".
_OWNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}")
_NAME = re.compile(r"[A-Za-z0-9._-]{1,100}")
_HINT = "Enter a repository such as https://github.com/owner/name."


def parse_repository(text: str) -> tuple[str, str]:
    """(owner, name) from ``https://github.com/o/n``, ``github.com/o/n`` or ``o/n``."""
    value = text.strip()
    if not value or len(value) > MAX_INPUT_LENGTH or not value.isascii():
        raise InvalidRequestError(_HINT)
    lowered = value.lower()
    if lowered.startswith("https://"):
        value = value[len("https://") :]
        host, _, value = value.partition("/")
        if host.lower() not in _HOSTS:
            raise InvalidRequestError("Only repositories on github.com can be analysed.")
    elif "://" in value or "@" in value:
        raise InvalidRequestError("Use an https://github.com address.")
    else:
        first, _, rest = value.partition("/")
        if first.lower() in _HOSTS:
            value = rest
    parts = value.removesuffix("/").split("/")
    if len(parts) != 2:
        raise InvalidRequestError(_HINT)
    owner, name = parts
    name = name.removesuffix(".git")
    if not _OWNER.fullmatch(owner) or not _NAME.fullmatch(name) or name in (".", ".."):
        raise InvalidRequestError(_HINT)
    return owner, name
