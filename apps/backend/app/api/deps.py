"""Dependencias HTTP compartidas.

``get_current_user`` es una **costura provisional** hasta que exista el
módulo de autenticación (login/JWT, fuera de alcance de esta etapa): la
identidad llega por el header ``X-User-ID`` y se valida contra la base.
Reemplazarla por la autenticación real es un único cambio en este módulo;
el resto de la API ya exige membresía verificada sobre esa identidad y
nunca confía en ``user_id``/``organization_id`` enviados por el cliente sin
comprobarlos. No usar este header como mecanismo de seguridad en producción.
"""

import uuid

from fastapi import Depends, Header
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models import User
from app.repositories import UserRepository
from app.services.errors import UnauthorizedError


def get_current_user(
    db: Session = Depends(get_db),
    x_user_id: str | None = Header(default=None, alias="X-User-ID"),
) -> User:
    if not x_user_id:
        raise UnauthorizedError(
            "Falta la identidad del usuario (X-User-ID). "
            "La autenticación se implementará en un issue posterior."
        )
    try:
        user_id = uuid.UUID(x_user_id)
    except ValueError:
        raise UnauthorizedError("Identidad de usuario inválida.") from None

    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Usuario no autenticado.")
    return user
