"""Reglas de negocio de organizaciones y membresías (multi-tenancy).

Ningún recurso de una organización se consulta ni se modifica sin verificar
antes la membresía de quien actúa. Nunca se confía en un ``user_id`` u
``organization_id`` del cliente sin esa comprobación.
"""

import re
import unicodedata
import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import Membership, Organization, OrganizationRole, User
from app.repositories import (
    MembershipRepository,
    OrganizationRepository,
    UserRepository,
)
from app.schemas.organization import (
    MemberAddRequest,
    MemberRoleUpdate,
    OrganizationCreate,
    OrganizationUpdate,
)
from app.services.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
)

_OWNER = OrganizationRole.OWNER.value
_ADMIN = OrganizationRole.ADMIN.value


def slugify(value: str, max_length: int = 100) -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    slug = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    slug = re.sub(r"-{2,}", "-", slug)[:max_length].strip("-")
    return slug or "organization"


def _generate_unique_slug(db: Session, name: str) -> str:
    repository = OrganizationRepository(db)
    base = slugify(name)
    candidate = base
    counter = 2
    while repository.get_by_slug(candidate) is not None:
        suffix = f"-{counter}"
        candidate = f"{base[: 100 - len(suffix)]}{suffix}"
        counter += 1
    return candidate


def _get_organization_or_404(db: Session, organization_id: uuid.UUID) -> Organization:
    organization = OrganizationRepository(db).get_by_id(organization_id)
    if organization is None:
        raise NotFoundError("Organización no encontrada.")
    return organization


def _require_membership(
    db: Session, organization_id: uuid.UUID, user_id: uuid.UUID
) -> Membership:
    membership = MembershipRepository(db).get(organization_id, user_id)
    if membership is None:
        raise ForbiddenError("No perteneces a esta organización.")
    return membership


def _require_role(membership: Membership, allowed: set[str]) -> None:
    if membership.role not in allowed:
        raise ForbiddenError(
            "Tu rol en esta organización no permite realizar esta acción."
        )


def _commit_or_conflict(db: Session, detail: str) -> None:
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(detail) from None


# --- Organizaciones -------------------------------------------------------


def create_organization(
    db: Session, current_user: User, data: OrganizationCreate
) -> Organization:
    repository = OrganizationRepository(db)
    if data.slug:
        slug = data.slug.lower()
        if repository.get_by_slug(slug) is not None:
            raise ConflictError("Ya existe una organización con ese slug.")
    else:
        slug = _generate_unique_slug(db, data.name)

    organization = repository.create(
        Organization(
            name=data.name,
            slug=slug,
            description=data.description,
            logo_url=data.logo_url,
        )
    )
    # El creador recibe automáticamente el rol owner, en la misma transacción.
    MembershipRepository(db).create(
        Membership(
            organization_id=organization.id,
            user_id=current_user.id,
            role=_OWNER,
        )
    )
    _commit_or_conflict(db, "Ya existe una organización con ese slug.")
    db.refresh(organization)
    return organization


def list_user_organizations(
    db: Session, current_user: User
) -> list[tuple[Organization, str]]:
    return OrganizationRepository(db).list_for_user(current_user.id)


def get_organization_for_member(
    db: Session, current_user: User, organization_id: uuid.UUID
) -> tuple[Organization, Membership]:
    organization = _get_organization_or_404(db, organization_id)
    membership = _require_membership(db, organization_id, current_user.id)
    return organization, membership


def update_organization(
    db: Session,
    current_user: User,
    organization_id: uuid.UUID,
    data: OrganizationUpdate,
) -> Organization:
    organization = _get_organization_or_404(db, organization_id)
    membership = _require_membership(db, organization_id, current_user.id)
    _require_role(membership, {_OWNER, _ADMIN})

    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(organization, field, value)
    db.commit()
    db.refresh(organization)
    return organization


# --- Membresías -----------------------------------------------------------


def list_members(
    db: Session, current_user: User, organization_id: uuid.UUID
) -> list[Membership]:
    _get_organization_or_404(db, organization_id)
    _require_membership(db, organization_id, current_user.id)
    return MembershipRepository(db).list_for_organization(organization_id)


def add_member(
    db: Session,
    current_user: User,
    organization_id: uuid.UUID,
    data: MemberAddRequest,
) -> Membership:
    _get_organization_or_404(db, organization_id)
    actor = _require_membership(db, organization_id, current_user.id)
    _require_role(actor, {_OWNER, _ADMIN})
    if data.role.value == _OWNER and actor.role != _OWNER:
        raise ForbiddenError("Solo el propietario puede asignar el rol owner.")

    users = UserRepository(db)
    target: User | None
    if data.user_id is not None:
        target = users.get_by_id(data.user_id)
    else:
        assert data.email is not None  # validado por el esquema
        target = users.get_by_email(data.email)
    if target is None:
        raise NotFoundError("Usuario no encontrado.")

    memberships = MembershipRepository(db)
    if memberships.get(organization_id, target.id) is not None:
        raise ConflictError("El usuario ya pertenece a esta organización.")

    membership = memberships.create(
        Membership(
            organization_id=organization_id,
            user_id=target.id,
            role=data.role.value,
        )
    )
    _commit_or_conflict(db, "El usuario ya pertenece a esta organización.")
    db.refresh(membership)
    # Cargar el usuario para la respuesta antes de cerrar la sesión.
    _ = membership.user
    return membership


def change_member_role(
    db: Session,
    current_user: User,
    organization_id: uuid.UUID,
    target_user_id: uuid.UUID,
    data: MemberRoleUpdate,
) -> Membership:
    _get_organization_or_404(db, organization_id)
    actor = _require_membership(db, organization_id, current_user.id)
    _require_role(actor, {_OWNER, _ADMIN})

    memberships = MembershipRepository(db)
    target = memberships.get(organization_id, target_user_id)
    if target is None:
        raise NotFoundError("Membresía no encontrada.")

    new_role = data.role.value
    involves_owner = target.role == _OWNER or new_role == _OWNER
    if involves_owner and actor.role != _OWNER:
        raise ForbiddenError(
            "Solo el propietario puede modificar roles de propietarios."
        )
    if (
        target.role == _OWNER
        and new_role != _OWNER
        and memberships.count_owners(organization_id) <= 1
    ):
        raise ConflictError(
            "No se puede quitar el rol al último propietario de la organización."
        )

    target.role = new_role
    db.commit()
    db.refresh(target)
    _ = target.user
    return target


def remove_member(
    db: Session,
    current_user: User,
    organization_id: uuid.UUID,
    target_user_id: uuid.UUID,
) -> None:
    _get_organization_or_404(db, organization_id)
    actor = _require_membership(db, organization_id, current_user.id)

    memberships = MembershipRepository(db)
    target = memberships.get(organization_id, target_user_id)
    if target is None:
        raise NotFoundError("Membresía no encontrada.")

    if target.role == _OWNER:
        if actor.role != _OWNER:
            raise ForbiddenError(
                "Solo el propietario puede remover a un propietario."
            )
        if memberships.count_owners(organization_id) <= 1:
            raise ConflictError(
                "No se puede eliminar al último propietario de la organización."
            )
    elif actor.id != target.id:
        _require_role(actor, {_OWNER, _ADMIN})

    memberships.delete(target)
    db.commit()
