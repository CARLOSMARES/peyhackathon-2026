import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool


@pytest.fixture()
def sqlite_session_factory():
    """Factoría de sesiones SQLite en memoria.

    Permite probar ``get_db()`` y el health check sin un PostgreSQL real
    (en CI no hay servicio de base de datos).
    """
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    yield factory
    engine.dispose()
