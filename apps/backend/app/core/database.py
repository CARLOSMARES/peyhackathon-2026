"""Conexión centralizada a PostgreSQL con SQLAlchemy 2.0.

Este módulo es la única puerta de acceso a la base de datos para todo el
backend: expone el ``Engine``, la factoría de sesiones ``SessionLocal``, la
dependencia reutilizable ``get_db()`` y la comprobación de conexión usada
por el health check. La ``Base`` declarativa canónica vive en
``app.models.base``; aquí se re-exporta por compatibilidad.
"""

import logging
from collections.abc import Generator

from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.core.config import get_settings
from app.models.base import Base  # noqa: F401  (re-exportado)

logger = logging.getLogger(__name__)

settings = get_settings()


def _create_engine() -> Engine:
    url = settings.sqlalchemy_url
    if url.startswith("sqlite"):
        # Los parámetros de pool de PostgreSQL no aplican a SQLite
        # (útil para tests que apuntan DATABASE_URL a una base en memoria).
        return create_engine(url)
    return create_engine(
        url,
        pool_size=settings.db_pool_size,
        max_overflow=settings.db_max_overflow,
        pool_pre_ping=True,
        pool_recycle=3600,
        connect_args={"connect_timeout": 5, "prepare_threshold": None},
    )


engine = _create_engine()

SessionLocal = sessionmaker(
    bind=engine,
    class_=Session,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)


def get_db() -> Generator[Session, None, None]:
    """Dependencia de FastAPI que provee una sesión por solicitud.

    Garantiza el cierre de la sesión (y la reversión de la transacción si
    ocurrió un error) al terminar cada solicitud. Los endpoints nunca deben
    crear sesiones ni conexiones por su cuenta.
    """
    db = SessionLocal()
    try:
        yield db
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def check_database_connection(db: Session | None = None) -> bool:
    """Comprueba que la base de datos responde ejecutando ``SELECT 1``.

    Si se pasa una sesión existente (p. ej. la inyectada con ``Depends``)
    se reutiliza; si no, se abre y cierra una sesión propia. Devuelve
    ``False`` ante cualquier fallo y nunca expone credenciales ni la cadena
    de conexión: solo registra el tipo de error.
    """
    owns_session = db is None
    session = db if db is not None else SessionLocal()
    try:
        session.execute(text("SELECT 1"))
        return True
    except Exception as exc:  # noqa: BLE001 - el health check no debe explotar
        logger.warning("Database connection check failed (%s)", type(exc).__name__)
        try:
            session.rollback()
        except Exception:  # noqa: BLE001
            pass
        return False
    finally:
        if owns_session:
            session.close()


def dispose_engine() -> None:
    """Cierra el pool de conexiones (al apagar la aplicación)."""
    engine.dispose()
