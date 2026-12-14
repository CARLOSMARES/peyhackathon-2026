"""Mixins reutilizables para los modelos ORM.

Cada entidad compone solo los mixins que necesita, p. ej.::

    class Example(UUIDMixin, TimestampMixin, Base):
        __tablename__ = "examples"
        ...

El orden importa: los mixins van antes que ``Base`` en la herencia.
"""

import uuid
from datetime import datetime

from sqlalchemy.orm import Mapped, mapped_column

from app.models.types import UTCDateTime, UUIDType, utc_now


class UUIDMixin:
    """Identificador principal UUID con generación automática."""

    id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        primary_key=True,
        default=uuid.uuid4,
        nullable=False,
    )


class TimestampMixin:
    """Campos de auditoría temporal en UTC con zona horaria."""

    created_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        default=utc_now,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        UTCDateTime,
        default=utc_now,
        onupdate=utc_now,
        nullable=False,
    )


class SoftDeleteMixin:
    """Borrado lógico opt-in mediante ``deleted_at``.

    No se aplica a todas las entidades: solo hereda este mixin quien lo
    necesite. Filtrar los registros activos (``deleted_at IS NULL``) es
    responsabilidad de cada consulta/repositorio; el mixin solo provee el
    campo y el helper :meth:`soft_delete`.
    """

    deleted_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime,
        default=None,
        nullable=True,
    )

    @property
    def is_deleted(self) -> bool:
        return self.deleted_at is not None

    def soft_delete(self) -> None:
        """Marca el registro como eliminado (sin borrar la fila)."""
        self.deleted_at = utc_now()


__all__ = ["SoftDeleteMixin", "TimestampMixin", "UUIDMixin"]
