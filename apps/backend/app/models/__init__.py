"""Paquete de modelos ORM y registro centralizado.

Importar este paquete (``import app.models``) carga la ``Base``, los mixins
comunes y —a medida que se creen— todos los modelos de la aplicación. Por
eso Alembic importa el paquete completo: cualquier modelo nuevo debe
importarse aquí para que autogenerate lo detecte en ``Base.metadata``.

Ejemplo de modelo futuro (sin crear tablas de negocio todavía)::

    from sqlalchemy.orm import Mapped, mapped_column

    from app.models.base import Base
    from app.models.mixins import TimestampMixin, UUIDMixin


    class Example(UUIDMixin, TimestampMixin, Base):
        __tablename__ = "examples"

        name: Mapped[str] = mapped_column(nullable=False, length=150)
"""

from app.models.base import NAMING_CONVENTION, Base
from app.models.membership import Membership, OrganizationRole
from app.models.mixins import SoftDeleteMixin, TimestampMixin, UUIDMixin
from app.models.organization import Organization
from app.models.quote import Quote, QuotePayment, QuotePaymentRequest
from app.models.types import UTCDateTime, UUIDType, utc_now
from app.models.user import User

# Registro centralizado de modelos: importar aquí cada modelo nuevo.

__all__ = [
    "NAMING_CONVENTION",
    "Base",
    "Membership",
    "Organization",
    "OrganizationRole",
    "Quote",
    "QuotePayment",
    "QuotePaymentRequest",
    "SoftDeleteMixin",
    "TimestampMixin",
    "UTCDateTime",
    "UUIDMixin",
    "UUIDType",
    "User",
    "utc_now",
]
