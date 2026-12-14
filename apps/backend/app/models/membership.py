"""Modelo ORM de membresía usuario–organización, con rol por organización."""

import uuid
from enum import StrEnum

from sqlalchemy import CheckConstraint, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDMixin
from app.models.types import UUIDType


class OrganizationRole(StrEnum):
    OWNER = "owner"
    ADMIN = "admin"
    MEMBER = "member"
    VIEWER = "viewer"


ROLE_VALUES = tuple(role.value for role in OrganizationRole)


class Membership(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "organization_memberships"
    __table_args__ = (
        # Un usuario no puede pertenecer dos veces a la misma organización.
        UniqueConstraint("user_id", "organization_id"),
        CheckConstraint(
            "role IN ('owner', 'admin', 'member', 'viewer')",
            name="role_valid",
        ),
    )

    organization_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("organizations.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(
        String(20), nullable=False, default=OrganizationRole.MEMBER.value
    )

    organization: Mapped["Organization"] = relationship(
        back_populates="memberships"
    )
    user: Mapped["User"] = relationship(back_populates="memberships")
