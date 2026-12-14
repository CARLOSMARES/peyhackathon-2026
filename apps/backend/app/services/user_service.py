"""Reglas de negocio de usuarios (perfil y registro)."""

import uuid

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models import User
from app.repositories import UserRepository
from app.schemas.user import UserCreate, UserUpdate
from app.services.errors import ConflictError, ForbiddenError, NotFoundError


def create_user(db: Session, data: UserCreate) -> User:
    repository = UserRepository(db)
    email = data.email.strip().lower()
    if repository.get_by_email(email) is not None:
        raise ConflictError("Ya existe una cuenta con este correo electrónico.")

    user = User(
        first_name=data.first_name,
        last_name=data.last_name,
        email=email,
        password_hash=hash_password(data.password),
        phone=data.phone,
        avatar_url=data.avatar_url,
    )
    repository.create(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(
            "Ya existe una cuenta con este correo electrónico."
        ) from None
    db.refresh(user)
    return user


def get_user_or_404(db: Session, user_id: uuid.UUID) -> User:
    user = UserRepository(db).get_by_id(user_id)
    if user is None:
        raise NotFoundError("Usuario no encontrado.")
    return user


def get_visible_user(db: Session, current_user: User, user_id: uuid.UUID) -> User:
    """Perfil visible solo para uno mismo o para quien comparte organización."""
    user = get_user_or_404(db, user_id)
    if user.id == current_user.id:
        return user
    if UserRepository(db).shares_organization(current_user.id, user.id):
        return user
    raise ForbiddenError("No tienes permiso para ver este perfil.")


def update_profile(db: Session, current_user: User, data: UserUpdate) -> User:
    for field, value in data.model_dump(exclude_unset=True).items():
        setattr(current_user, field, value)
    db.commit()
    db.refresh(current_user)
    return current_user
