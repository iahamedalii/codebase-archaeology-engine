"""The only variables a child process (git) inherits. Everything else it gets is set explicitly.

Lives here because only the configuration package reads the environment.
"""

import os

_INHERITED = (
    "PATH",
    "PATHEXT",
    "SYSTEMROOT",
    "SystemRoot",
    "WINDIR",
    "COMSPEC",
    "TEMP",
    "TMP",
    "TMPDIR",
)


def inherited_process_environment() -> dict[str, str]:
    return {name: os.environ[name] for name in _INHERITED if name in os.environ}
