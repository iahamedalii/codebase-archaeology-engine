"""Settings added in Phase 3 (ADR-0013)."""

import pytest
from pydantic import ValidationError

from app.config import Settings

REMOTE = "postgresql://cae_app.ref:s3cretpw@aws-0-region.pooler.supabase.com:5432/postgres"
PRODUCTION = {"env": "production", "supabase_url": "https://ref.supabase.co"}


def _settings(**values: object) -> Settings:
    return Settings(_env_file=None, **values)  # type: ignore[arg-type]


def test_identity_and_database_are_optional_outside_production() -> None:
    settings = _settings()
    assert settings.supabase_url is None
    assert settings.runtime_database_url is None
    assert settings.schema_database_url is None


@pytest.mark.parametrize("missing", ["supabase_url", "database_url"])
def test_production_refuses_to_start_without_them(missing: str) -> None:
    values: dict[str, object] = {**PRODUCTION, "database_url": REMOTE}
    del values[missing]
    with pytest.raises(ValidationError, match=f"CAE_{missing.upper()}"):
        _settings(**values)


def test_a_dashboard_connection_string_gets_the_driver_and_tls() -> None:
    url = _settings(database_url=REMOTE).runtime_database_url
    assert url is not None
    assert url.startswith("postgresql+psycopg://")
    assert url.endswith("sslmode=require")


def test_a_local_database_is_not_forced_to_use_tls() -> None:
    url = _settings(database_url="postgresql://cae:pw@127.0.0.1:5432/cae").runtime_database_url
    assert url is not None
    assert "sslmode" not in url


def test_a_stronger_tls_mode_is_kept() -> None:
    url = _settings(database_url=f"{REMOTE}?sslmode=verify-full").runtime_database_url
    assert url is not None
    assert url.count("sslmode") == 1


@pytest.mark.parametrize("mode", ["disable", "allow", "prefer"])
def test_production_refuses_clear_text_database_modes(mode: str) -> None:
    with pytest.raises(ValidationError):
        _settings(**PRODUCTION, database_url=f"{REMOTE}?sslmode={mode}")


def test_migrations_use_their_own_connection_when_given() -> None:
    settings = _settings(
        database_url=REMOTE,
        migration_database_url="postgresql://postgres.ref:other@db.example.test:5432/postgres",
    )
    assert settings.schema_database_url is not None
    assert "postgres.ref" in settings.schema_database_url


@pytest.mark.parametrize(
    "values",
    [
        {"database_url": "mysql://user:s3cretpw@host/db"},
        {"database_url": "postgresql://user:s3cretpw@host"},
        {**PRODUCTION, "database_url": f"{REMOTE}?sslmode=disable"},
        {"env": "production", "database_url": REMOTE},
    ],
)
def test_configuration_errors_never_print_the_password(values: dict[str, object]) -> None:
    with pytest.raises(ValidationError) as caught:
        _settings(**values)
    assert "s3cretpw" not in str(caught.value)


def test_the_password_is_not_in_the_settings_representation() -> None:
    assert "s3cretpw" not in repr(_settings(database_url=REMOTE))


@pytest.mark.parametrize(
    "url", ["https://ref.supabase.co/auth/v1", "ref.supabase.co", "ftp://ref.supabase.co"]
)
def test_the_project_url_must_be_an_origin(url: str) -> None:
    with pytest.raises(ValidationError):
        _settings(supabase_url=url)


def test_production_identity_must_use_https() -> None:
    with pytest.raises(ValidationError):
        _settings(env="production", supabase_url="http://ref.supabase.co", database_url=REMOTE)
