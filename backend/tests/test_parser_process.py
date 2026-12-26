"""The isolated parser process: it must contain a hostile file, on Linux and on Windows."""

import sys
from collections.abc import Iterator
from pathlib import Path

import pytest

from app.application.parsing import ParserFailureError, ParserUnavailableError
from app.config.process_env import inherited_process_environment
from app.integrations import parser_process
from app.integrations.parser_process import ParserProcess

# A megabyte that costs the C++ grammar about 3 GB if nothing stops it.
HOSTILE = b"a<" * (512 * 1024)


@pytest.fixture
def parser() -> Iterator[ParserProcess]:
    with ParserProcess(
        memory_mb=256, timeout_seconds=30, environment=inherited_process_environment()
    ) as process:
        yield process


def _nothing() -> None:
    return None


def test_it_parses(parser: ParserProcess) -> None:
    result = parser.parse("python", b"def f():\n    pass\n", _nothing)

    assert [s.name for s in result.symbols] == ["f"]


@pytest.mark.skipif(sys.platform == "darwin", reason="no memory limit is applied on macOS")
def test_a_file_that_exhausts_memory_fails_alone(parser: ParserProcess) -> None:
    parser.parse("python", b"x = 1\n", _nothing)
    assert parser.memory_limited is True

    with pytest.raises(ParserFailureError) as failure:
        parser.parse("cpp", HOSTILE, _nothing)

    assert failure.value.note in ("resource_limit", "timeout")
    assert parser.parse("python", b"class A: pass\n", _nothing).symbols[0].name == "A"


def test_a_file_that_takes_too_long_is_given_up() -> None:
    with ParserProcess(
        memory_mb=256, timeout_seconds=0.01, environment=inherited_process_environment()
    ) as parser:
        with pytest.raises(ParserFailureError) as failure:
            parser.parse("cpp", b"a<" * (64 * 1024), _nothing)

        assert failure.value.note == "timeout"


class Stop(BaseException):
    pass


def test_a_cancel_stops_the_parser_mid_file(parser: ParserProcess) -> None:
    def checkpoint() -> None:
        raise Stop

    parser.parse("python", b"x = 1\n", _nothing)  # start the child first
    with pytest.raises(Stop):
        parser.parse("cpp", HOSTILE, checkpoint)

    assert parser.parse("python", b"x = 1\n", _nothing).status == "parsed"


def test_the_parser_is_given_no_secrets(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAE_DATABASE_URL", "postgresql://secret")

    assert not [k for k in inherited_process_environment() if k.startswith("CAE_")]


def test_a_parser_that_cannot_start_is_the_platforms_fault(
    parser: ParserProcess, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(parser_process, "_CHILD", Path("no-such-script.py"))

    with pytest.raises(ParserUnavailableError):
        parser.parse("python", b"", _nothing)


@pytest.mark.parametrize("grammar", ["c", "c_header", "bash"])
def test_hostile_input_to_the_newer_grammars_is_contained(
    parser: ParserProcess, grammar: str
) -> None:
    try:
        parser.parse(grammar, b"(" * (1024 * 1024), _nothing)
    except ParserFailureError as failure:
        assert failure.note in ("resource_limit", "timeout")

    assert parser.parse("python", b"x = 1\n", _nothing).status == "parsed"
