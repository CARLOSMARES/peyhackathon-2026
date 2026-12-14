import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

import app.core.database as database
from app.core.database import check_database_connection, get_db


class SpySession(Session):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.close_calls = 0
        self.rollback_calls = 0

    def close(self) -> None:
        self.close_calls += 1
        super().close()

    def rollback(self) -> None:
        self.rollback_calls += 1
        super().rollback()


@pytest.fixture()
def spied_session_factory(monkeypatch):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from sqlalchemy.pool import StaticPool

    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    factory = sessionmaker(
        bind=engine,
        class_=SpySession,
        autocommit=False,
        autoflush=False,
    )
    monkeypatch.setattr(database, "SessionLocal", factory)
    yield factory
    engine.dispose()


def test_get_db_yields_working_session_and_closes_it(spied_session_factory) -> None:
    generator = get_db()
    db = next(generator)

    assert isinstance(db, Session)
    assert db.execute(text("SELECT 1")).scalar_one() == 1

    with pytest.raises(StopIteration):
        next(generator)

    assert db.close_calls == 1


def test_get_db_rolls_back_and_raises_on_error(spied_session_factory) -> None:
    generator = get_db()
    db = next(generator)
    db.execute(text("SELECT 1"))

    with pytest.raises(RuntimeError, match="boom"):
        generator.throw(RuntimeError("boom"))

    assert db.rollback_calls == 1
    assert db.close_calls == 1


def test_check_database_connection_true_when_select_1_works(sqlite_session_factory) -> None:
    db = sqlite_session_factory()
    try:
        assert check_database_connection(db) is True
    finally:
        db.close()


class FailingSession:
    """Sesión falsa que simula una base de datos no disponible."""

    def execute(self, statement):  # noqa: ANN001, ANN202
        raise RuntimeError("connection refused (password=secret)")

    def rollback(self) -> None:
        pass

    def close(self) -> None:
        pass


def test_check_database_connection_false_when_database_unavailable() -> None:
    assert check_database_connection(FailingSession()) is False  # type: ignore[arg-type]
