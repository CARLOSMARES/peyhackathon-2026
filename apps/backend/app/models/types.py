"""Tipos de columna personalizados y reutilizables para los modelos ORM.

Centraliza los tipos que deben comportarse igual en PostgreSQL (base de
producción) y en SQLite (base de testing en memoria), sin que cada modelo
defina su propio tipo de UUID o de fecha.
"""

from datetime import datetime, timezone

from sqlalchemy import DateTime, Uuid
from sqlalchemy.types import TypeDecorator


def utc_now() -> datetime:
    """Devuelve el instante actual en UTC, con zona horaria."""
    return datetime.now(timezone.utc)


# UUID nativo en PostgreSQL (`UUID`) y CHAR(32) en SQLite, siempre
# expuesto en Python como ``uuid.UUID``. Reutilizable también para claves
# foráneas que referencian identificadores UUID de otras entidades.
UUIDType = Uuid(native_uuid=True)


class UTCDateTime(TypeDecorator[datetime]):
    """Fecha/hora con zona horaria, normalizada siempre a UTC.

    Renderiza `TIMESTAMP WITH TIME ZONE` en PostgreSQL. Al leer/escribir
    convierte cualquier valor a UTC `aware`: los valores naive se
    interpretan como UTC. Así, el código de aplicación siempre trabaja con
    datetimes conscientes de zona horaria, incluso sobre SQLite.
    """

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect) -> datetime | None:  # noqa: ANN001
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)

    def process_result_value(self, value: datetime | None, dialect) -> datetime | None:  # noqa: ANN001
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.astimezone(timezone.utc)


__all__ = ["UTCDateTime", "UUIDType", "utc_now"]
