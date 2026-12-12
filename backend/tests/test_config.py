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
    # Production also requires identity and database settings (ADR-0013).
    monkeypatch.setenv("CAE_SUPABASE_URL", "https://project.supabase.co")
    monkeypatch.setenv("CAE_DATABASE_URL", "postgresql://u:p@db.example.test:5432/app")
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


def test_cross_origin_and_proxy_defaults_are_closed() -> None:
    s = Settings(_env_file=None)
    assert s.cors_allowed_origins == ()
    assert s.trusted_proxy_count == 0
    assert s.log_forwarded_headers is False
    assert s.build_commit is None


def test_cors_origins_are_read_from_a_comma_separated_variable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("CAE_CORS_ALLOWED_ORIGINS", " https://a.example ,https://b.example:8443,, ")
    s = Settings(_env_file=None)
    assert s.cors_allowed_origins == ("https://a.example", "https://b.example:8443")


def test_duplicate_origins_are_collapsed() -> None:
    s = Settings(_env_file=None, cors_allowed_origins="https://a.example,https://a.example")
    assert s.cors_allowed_origins == ("https://a.example",)


@pytest.mark.parametrize(
    "origin",
    [
        "*",
        "https://*.example",
        "https://a.example/",
        "https://a.example/path",
        "a.example",
        "ftp://a.example",
        "https://",
        "https://a.example:abc",
        "https://a b.example",
    ],
)
def test_malformed_or_wildcard_origins_fail_at_startup(origin: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, cors_allowed_origins=origin)


def test_production_requires_https_origins_but_development_may_use_http() -> None:
    Settings(_env_file=None, env="development", cors_allowed_origins="http://localhost:5173")
    with pytest.raises(ValidationError):
        Settings(_env_file=None, env="production", cors_allowed_origins="http://localhost:5173")


@pytest.mark.parametrize("commit", ["abc", "zzzzzzz", "g" * 40, "abc 1234", "a" * 65])
def test_build_commit_must_be_a_hex_hash(commit: str) -> None:
    with pytest.raises(ValidationError):
        Settings(_env_file=None, build_commit=commit)


def test_build_commit_is_normalised_and_blank_means_unset() -> None:
    assert Settings(_env_file=None, build_commit=" ABCDEF1 ").build_commit == "abcdef1"
    assert Settings(_env_file=None, build_commit="").build_commit is None
