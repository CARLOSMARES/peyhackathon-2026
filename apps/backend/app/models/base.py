"""Clase declarativa base y convenciones de nombres de la persistencia.

Todos los modelos ORM de Arranca heredan de :class:`Base`. El ``MetaData``
compartido define la convención de nombres de restricciones e índices, para
que Alembic genere siempre los mismos nombres sin que cada modelo tenga que
declararlos a mano.
"""

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Convenciones de nombres (ver documentación técnica en el README):
# pk_<table>, fk_<table>_<column>_<referred_table>, ix_<table>_<column>,
# uq_<table>_<column>, ck_<table>_<name>.
NAMING_CONVENTION: dict[str, str] = {
    "ix": "ix_%(table_name)s_%(column_0_name)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}

metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Base(DeclarativeBase):
    """Base declarativa única para todos los modelos ORM del backend."""

    metadata = metadata


__all__ = ["NAMING_CONVENTION", "Base", "metadata"]
