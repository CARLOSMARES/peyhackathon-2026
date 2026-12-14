"""Esquemas Pydantic de organizaciones y membresías."""

import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field, model_validator

from app.models.membership import OrganizationRole
from app.schemas.user import UserPublicOut


class OrganizationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str = Field(min_length=1, max_length=200)
    slug: str | None = Field(
        default=None,
        max_length=120,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    )
    description: str | None = None
    logo_url: str | None = Field(default=None, max_length=2048)


class OrganizationUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = None
    logo_url: str | None = Field(default=None, max_length=2048)


class OrganizationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    slug: str
    description: str | None
    logo_url: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime
    # Rol de quien consulta dentro de la organización (si aplica).
    current_user_role: OrganizationRole | None = None


class MemberAddRequest(BaseModel):
    """Alta de un miembro: identificar al usuario por ID o por email."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    user_id: uuid.UUID | None = None
    email: EmailStr | None = None
    role: OrganizationRole = OrganizationRole.MEMBER

    @model_validator(mode="after")
    def exactly_one_identifier(self) -> "MemberAddRequest":
        if (self.user_id is None) == (self.email is None):
            raise ValueError("Indicá exactamente uno de user_id o email.")
        return self


class MemberRoleUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: OrganizationRole


class MemberOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    user_id: uuid.UUID
    role: OrganizationRole
    joined_at: datetime
    user: UserPublicOut
