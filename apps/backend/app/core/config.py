"""Configuración centralizada del backend.

Los valores se leen desde variables de entorno (o desde un archivo ``.env``,
nunca versionado). En el monorepo se acepta tanto ``<raíz del repo>/.env``
—el canónico para Docker Compose— como ``apps/backend/.env`` para ejecuciones
directas desde el directorio del backend.
"""

from functools import lru_cache
from pathlib import Path
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL, make_url

BACKEND_DIR = Path(__file__).resolve().parents[2]
# En Docker el backend vive en /app (no hay repo padre); parent.parent
# degrada a "/" en ese caso, donde simplemente no hay un .env que leer.
REPO_ROOT = BACKEND_DIR.parent.parent


class Settings(BaseSettings):
    """Parámetros de la aplicación y de la conexión a PostgreSQL."""

    model_config = SettingsConfigDict(
        env_file=(BACKEND_DIR / ".env", REPO_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "Arranca API"
    app_env: str = "development"
    debug: bool = True

    # Valor de ejemplo para desarrollo local; en cualquier entorno real la
    # credencial debe venir de una variable de entorno fuera del repositorio.
    database_url: str = Field(
        default="postgresql+psycopg://postgres:password@localhost:5432/arranca_db"
    )
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=10, ge=0)

    cors_origins: str = "http://localhost:5173,http://localhost:4173"
    frontend_url: str = "https://peyhackathon-2026.vercel.app"
    jwt_secret: str = Field(
        default="local-development-secret-change-before-deploy",
        min_length=32,
    )
    access_token_expire_minutes: int = Field(default=60, gt=0)
    pey_api_url: str = "https://api.pey.mx"
    pey_api_key: SecretStr = SecretStr("")
    pey_webhook_secret: SecretStr | None = None

    @model_validator(mode="after")
    def require_production_jwt_secret(self) -> "Settings":
        if (
            self.app_env.lower() in {"production", "prod"}
            and self.jwt_secret == "local-development-secret-change-before-deploy"
        ):
            raise ValueError("JWT_SECRET must be configured in production.")
        return self

    @property
    def sqlalchemy_url(self) -> str:
        """URL lista para SQLAlchemy.

        Normaliza esquemas heredados de otros proveedores
        (``postgresql://`` / ``postgres://``) al driver ``psycopg``.
        """
        url = self.database_url.strip()
        for prefix in ("postgresql://", "postgres://"):
            if url.startswith(prefix):
                return f"postgresql+psycopg://{url[len(prefix):]}"
        return url

    @property
    def masked_database_url(self) -> str:
        """URL de conexión con la contraseña oculta, segura para logs."""
        try:
            masked: URL = make_url(self.sqlalchemy_url)
            return masked.render_as_string(hide_password=True)
        except Exception:  # noqa: BLE001 - nunca exponer la URL original
            return "<hidden>"

    @property
    def cors_origin_list(self) -> list[str]:
        origins = [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]
        frontend = urlsplit(self.frontend_url)
        frontend_origin = (
            f"{frontend.scheme}://{frontend.netloc}"
            if frontend.scheme and frontend.netloc
            else ""
        )
        if frontend_origin and frontend_origin not in origins:
            origins.append(frontend_origin)
        return origins


@lru_cache
def get_settings() -> Settings:
    """Devuelve la configuración de la aplicación (cacheada por proceso)."""
    return Settings()
