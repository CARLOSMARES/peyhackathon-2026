"""Endpoints REST de usuarios."""

import uuid

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.user import UserCreate, UserOut, UserUpdate
from app.services import user_service

router = APIRouter(prefix="/api/v1/users", tags=["users"])


@router.post("", response_model=UserOut, status_code=201, summary="Crear usuario")
def create_user(data: UserCreate, db: Session = Depends(get_db)) -> UserOut:
    user = user_service.create_user(db, data)
    return UserOut.model_validate(user)


@router.get("/me", response_model=UserOut, summary="Consultar mi perfil")
def get_my_profile(
    current_user: User = Depends(get_current_user),
) -> UserOut:
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut, summary="Actualizar mi perfil")
def update_my_profile(
    data: UserUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserOut:
    user = user_service.update_profile(db, current_user, data)
    return UserOut.model_validate(user)


@router.get(
    "/{user_id}",
    response_model=UserOut,
    summary="Consultar un usuario visible para mí",
)
def get_user(
    user_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> UserOut:
    user = user_service.get_visible_user(db, current_user, user_id)
    return UserOut.model_validate(user)
