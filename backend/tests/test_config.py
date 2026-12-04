import pytest
from pydantic import ValidationError

from app.config import Settings


def test_defaults_are_safe() -> None:
    s = Settings(_env_file=None)
    assert s.env == "development"
    assert s.log_format == "json"
    assert s.max_request_bytes == 1_048_576
    assert not s.is_production


def test_environment_variables_override_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CAE_ENV", "production")
    monkeypatch.setenv("CAE_LOG_LEVEL", "WARNING")
    monkeypatch.setenv("CAE_MAX_REQUEST_BYTES", "2048")
    s = Settings(_env_file=None)
    assert s.is_production
    assert s.log_level == "WARNING"
    assert s.max_request_bytes == 2048


@pytest.mark.parametrize(
    ("name", "value"),
    [("CAE_ENV", "staging"), ("CAE_LOG_LEVEL", "TRACE"), ("CAE_MAX_REQUEST_BYTES", "10")],
)
def test_invalid_values_fail_at_startup(
    monkeypatch: pytest.MonkeyPatch, name: str, value: str
) -> None:
    monkeypatch.setenv(name, value)
    with pytest.raises(ValidationError):
        Settings(_env_file=None)


def test_unrelated_environment_variables_are_ignored(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SOMETHING_ELSE", "1")
    Settings(_env_file=None)


def test_settings_are_immutable() -> None:
    s = Settings(_env_file=None)
    with pytest.raises(ValidationError):
        s.env = "production"  # type: ignore[misc]
