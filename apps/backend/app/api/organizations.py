"""Endpoints REST de organizaciones y membresías (multi-tenant)."""

import uuid

from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import Membership, Organization, OrganizationRole, User
from app.schemas.organization import (
    MemberAddRequest,
    MemberOut,
    MemberRoleUpdate,
    OrganizationCreate,
    OrganizationOut,
    OrganizationUpdate,
)
from app.schemas.user import UserPublicOut
from app.services import organization_service

router = APIRouter(prefix="/api/v1/organizations", tags=["organizations"])


def _organization_out(
    organization: Organization, role: str | OrganizationRole | None = None
) -> OrganizationOut:
    out = OrganizationOut.model_validate(organization)
    out.current_user_role = OrganizationRole(role) if role is not None else None
    return out


def _member_out(membership: Membership) -> MemberOut:
    return MemberOut(
        user_id=membership.user_id,
        role=OrganizationRole(membership.role),
        joined_at=membership.created_at,
        user=UserPublicOut.model_validate(membership.user),
    )


@router.post(
    "", response_model=OrganizationOut, status_code=201, summary="Crear organización"
)
def create_organization(
    data: OrganizationCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrganizationOut:
    organization = organization_service.create_organization(db, current_user, data)
    return _organization_out(organization, role=OrganizationRole.OWNER)


@router.get(
    "",
    response_model=list[OrganizationOut],
    summary="Listar mis organizaciones",
)
def list_organizations(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[OrganizationOut]:
    return [
        _organization_out(organization, role=role)
        for organization, role in organization_service.list_user_organizations(
            db, current_user
        )
    ]


@router.get(
    "/{organization_id}",
    response_model=OrganizationOut,
    summary="Consultar una organización de la que soy miembro",
)
def get_organization(
    organization_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrganizationOut:
    organization, membership = organization_service.get_organization_for_member(
        db, current_user, organization_id
    )
    return _organization_out(organization, role=membership.role)


@router.patch(
    "/{organization_id}",
    response_model=OrganizationOut,
    summary="Actualizar organización (owner/admin)",
)
def update_organization(
    organization_id: uuid.UUID,
    data: OrganizationUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> OrganizationOut:
    organization = organization_service.update_organization(
        db, current_user, organization_id, data
    )
    _, membership = organization_service.get_organization_for_member(
        db, current_user, organization_id
    )
    return _organization_out(organization, role=membership.role)


@router.get(
    "/{organization_id}/members",
    response_model=list[MemberOut],
    summary="Listar miembros (requiere membresía)",
)
def list_members(
    organization_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[MemberOut]:
    members = organization_service.list_members(db, current_user, organization_id)
    return [_member_out(membership) for membership in members]


@router.post(
    "/{organization_id}/members",
    response_model=MemberOut,
    status_code=201,
    summary="Agregar miembro (owner/admin)",
)
def add_member(
    organization_id: uuid.UUID,
    data: MemberAddRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MemberOut:
    membership = organization_service.add_member(
        db, current_user, organization_id, data
    )
    return _member_out(membership)


@router.patch(
    "/{organization_id}/members/{user_id}",
    response_model=MemberOut,
    summary="Modificar el rol de un miembro (owner/admin)",
)
def change_member_role(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    data: MemberRoleUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> MemberOut:
    membership = organization_service.change_member_role(
        db, current_user, organization_id, user_id, data
    )
    return _member_out(membership)


@router.delete(
    "/{organization_id}/members/{user_id}",
    status_code=204,
    summary="Remover un miembro (o salir de la organización)",
)
def remove_member(
    organization_id: uuid.UUID,
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Response:
    organization_service.remove_member(
        db, current_user, organization_id, user_id
    )
    return Response(status_code=204)
