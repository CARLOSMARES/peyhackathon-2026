import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from sqlalchemy import CheckConstraint, ForeignKey, Integer, String, create_engine, update
from sqlalchemy.dialects import postgresql, sqlite
from sqlalchemy.orm import Mapped, mapped_column, sessionmaker
from sqlalchemy.pool import StaticPool
from sqlalchemy.schema import CreateTable

from app.models import (
    NAMING_CONVENTION,
    Base,
    SoftDeleteMixin,
    TimestampMixin,
    UUIDMixin,
)
from app.models.types import UTCDateTime, UUIDType, utc_now


# Modelos de prueba (no son entidades de negocio): viven solo en este módulo
# de tests y se crean sobre SQLite en memoria. Sirven para verificar los
# mixins y las convenciones igual que un modelo real de Arranca.
class Widget(UUIDMixin, TimestampMixin, SoftDeleteMixin, Base):
    __tablename__ = "test_widgets"
    __table_args__ = (
        CheckConstraint("amount >= 0", name="amount_nonnegative"),
    )

    name: Mapped[str] = mapped_column(String(150), nullable=False, unique=True)
    slug: Mapped[str] = mapped_column(String(80), nullable=False, index=True)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUIDType, ForeignKey("test_widgets.id"), nullable=True
    )
    amount: Mapped[int] = mapped_column(Integer, nullable=False, default=0)


class PlainThing(UUIDMixin, TimestampMixin, Base):
    """Entidad sin SoftDeleteMixin: el borrado lógico es opt-in."""

    __tablename__ = "test_plain_things"

    name: Mapped[str] = mapped_column(String(150), nullable=False)


@pytest.fixture()
def session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(
        engine, tables=[Widget.__table__, PlainThing.__table__]
    )
    factory = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = factory()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


def test_base_is_single_shared_registry() -> None:
    from app.core.database import Base as CoreBase
    from app.models.base import Base as ModelsBase

    assert Base is ModelsBase is CoreBase
    assert Base.metadata.naming_convention == NAMING_CONVENTION


def test_naming_convention_matches_spec() -> None:
    assert NAMING_CONVENTION == {
        "ix": "ix_%(table_name)s_%(column_0_name)s",
        "uq": "uq_%(table_name)s_%(column_0_name)s",
        "ck": "ck_%(table_name)s_%(constraint_name)s",
        "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
        "pk": "pk_%(table_name)s",
    }
    assert Base.metadata.naming_convention == NAMING_CONVENTION


def test_uuid_is_generated_automatically(session) -> None:
    widget = Widget(name="w1", slug="w1")

    session.add(widget)
    session.flush()

    assert isinstance(widget.id, uuid.UUID)
    assert widget.id.version == 4


def test_timestamps_are_created_in_utc(session) -> None:
    widget = Widget(name="w1", slug="w1")
    session.add(widget)
    session.flush()

    assert widget.created_at is not None
    assert widget.updated_at is not None
    assert widget.created_at.tzinfo is not None
    assert widget.updated_at.tzinfo is not None
    assert widget.created_at.utcoffset() == timedelta(0)
    assert widget.updated_at >= widget.created_at


def test_updated_at_changes_on_update_but_created_at_does_not(session) -> None:
    widget = Widget(name="w1", slug="w1")
    session.add(widget)
    session.commit()

    created_at = widget.created_at
    past = datetime(2000, 1, 1, tzinfo=timezone.utc)
    # Retroceder updated_at directamente en la DB saltea el onupdate del ORM.
    session.execute(update(Widget).values(updated_at=past))
    session.commit()
    session.refresh(widget)
    assert widget.updated_at == past

    widget.name = "w2"
    session.flush()

    assert widget.updated_at > past
    assert widget.updated_at.utcoffset() == timedelta(0)
    assert widget.created_at == created_at


def test_mixins_provide_expected_columns() -> None:
    columns = Widget.__table__.columns

    assert {"id", "created_at", "updated_at", "deleted_at"} <= set(columns.keys())
    assert columns["id"].primary_key is True


def test_soft_delete_is_opt_in(session) -> None:
    widget = Widget(name="w1", slug="w1")
    plain = PlainThing(name="p1")
    session.add_all([widget, plain])
    session.flush()

    assert "deleted_at" not in PlainThing.__table__.columns
    assert not hasattr(plain, "deleted_at")

    assert widget.deleted_at is None
    assert widget.is_deleted is False

    widget.soft_delete()
    session.flush()

    assert widget.is_deleted is True
    assert widget.deleted_at is not None
    assert widget.deleted_at.tzinfo is not None


def test_uuid_type_is_native_on_postgresql_and_char_on_sqlite() -> None:
    assert UUIDType.compile(dialect=postgresql.dialect()) == "UUID"
    assert UUIDType.compile(dialect=sqlite.dialect()) == "CHAR(32)"


def test_timestamp_type_renders_timestamptz_on_postgresql() -> None:
    compiled = Widget.__table__.columns["created_at"].type.compile(
        dialect=postgresql.dialect()
    )

    assert compiled == "TIMESTAMP WITH TIME ZONE"


def test_naming_conventions_rendered_in_postgresql_ddl() -> None:
    ddl = str(CreateTable(Widget.__table__).compile(dialect=postgresql.dialect()))

    assert "CONSTRAINT pk_test_widgets PRIMARY KEY (id)" in ddl
    assert "CONSTRAINT uq_test_widgets_name UNIQUE (name)" in ddl
    assert (
        "CONSTRAINT fk_test_widgets_parent_id_test_widgets "
        "FOREIGN KEY(parent_id) REFERENCES test_widgets (id)" in ddl
    )
    assert "CONSTRAINT ck_test_widgets_amount_nonnegative CHECK (amount >= 0)" in ddl
    assert {index.name for index in Widget.__table__.indexes} == {
        "ix_test_widgets_slug"
    }


def test_utc_datetime_normalizes_naive_and_other_timezones() -> None:
    column_type = UTCDateTime()

    naive = datetime(2026, 1, 1, 12, 0, 0)
    bound = column_type.process_bind_param(naive, dialect=None)
    assert bound.tzinfo is not None
    assert bound.utcoffset() == timedelta(0)

    other_tz = datetime(
        2026, 1, 1, 12, 0, 0, tzinfo=timezone(timedelta(hours=-5))
    )
    bound = column_type.process_bind_param(other_tz, dialect=None)
    assert bound.hour == 17
    assert bound.utcoffset() == timedelta(0)

    result = column_type.process_result_value(naive, dialect=None)
    assert result.tzinfo is not None
    assert result.utcoffset() == timedelta(0)


def test_utc_now_returns_aware_utc_datetime() -> None:
    now = utc_now()

    assert now.tzinfo is not None
    assert now.utcoffset() == timedelta(0)


def test_alembic_env_uses_models_base_metadata_and_registry() -> None:
    env_path = Path(__file__).resolve().parents[1] / "migrations" / "env.py"
    env_source = env_path.read_text()

    assert "import app.models" in env_source
    assert "from app.models.base import Base" in env_source
    assert "target_metadata = Base.metadata" in env_source
    # El tipo custom necesita render/import en autogenerate, si no la
    # migración generada falla con NameError al ejecutarse.
    assert "render_item=render_item" in env_source
    assert "from app.models.types import UTCDateTime" in env_source
