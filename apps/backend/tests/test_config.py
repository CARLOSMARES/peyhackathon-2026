import pytest
from pydantic import ValidationError

from app.core.config import Settings, get_settings

ENV_VARS = [
    "APP_NAME",
    "APP_ENV",
    "DEBUG",
    "DATABASE_URL",
    "DB_POOL_SIZE",
    "DB_MAX_OVERFLOW",
    "CORS_ORIGINS",
    "FRONTEND_URL",
    "JWT_SECRET",
    "ACCESS_TOKEN_EXPIRE_MINUTES",
    "PEY_API_URL",
    "PEY_API_KEY",
    "PEY_WEBHOOK_SECRET",
]


@pytest.fixture(autouse=True)
def clean_env(monkeypatch):
    for var in ENV_VARS:
        monkeypatch.delenv(var, raising=False)
    get_settings.cache_clear()
    yield
    get_settings.cache_clear()


def test_defaults_match_documented_local_configuration() -> None:
    settings = Settings(_env_file=None)

    assert settings.app_name == "Arranca API"
    assert settings.app_env == "development"
    assert settings.debug is True
    assert settings.db_pool_size == 5
    assert settings.db_max_overflow == 10
    assert settings.sqlalchemy_url.startswith("postgresql+psycopg://")


def test_reads_values_from_environment(monkeypatch) -> None:
    monkeypatch.setenv("APP_NAME", "Arranca API")
    monkeypatch.setenv("APP_ENV", "testing")
    monkeypatch.setenv("DB_POOL_SIZE", "7")

    settings = Settings(_env_file=None)

    assert settings.app_env == "testing"
    assert settings.db_pool_size == 7


def test_frontend_url_is_allowed_even_when_cors_origins_is_overridden() -> None:
    settings = Settings(
        _env_file=None,
        cors_origins="https://admin.example",
        frontend_url="https://peyhackathon-2026.vercel.app/",
    )

    assert settings.cors_origin_list == [
        "https://admin.example",
        "https://peyhackathon-2026.vercel.app",
    ]


def test_sqlalchemy_url_normalizes_legacy_postgresql_scheme(monkeypatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql://postgres:secret@localhost:5432/arranca_db",
    )

    settings = Settings(_env_file=None)

    assert settings.sqlalchemy_url == (
        "postgresql+psycopg://postgres:secret@localhost:5432/arranca_db"
    )


def test_masked_database_url_hides_password(monkeypatch) -> None:
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://postgres:secret@localhost:5432/arranca_db",
    )

    settings = Settings(_env_file=None)

    assert "secret" not in settings.masked_database_url


def test_production_requires_a_configured_jwt_secret() -> None:
    with pytest.raises(ValidationError, match="JWT_SECRET"):
        Settings(_env_file=None, app_env="production")

    settings = Settings(
        _env_file=None,
        app_env="production",
        jwt_secret="a-production-secret-that-is-not-the-example",
    )
    assert settings.jwt_secret != "local-development-secret-change-before-deploy"
