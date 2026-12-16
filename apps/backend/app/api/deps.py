"""HTTP dependencies shared by authenticated endpoints."""

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import get_user_id_from_token
from app.models import User
from app.repositories import UserRepository
from app.services.errors import UnauthorizedError

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    db: Session = Depends(get_db),
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> User:
    if credentials is None:
        raise UnauthorizedError("No autenticado.")
    user_id = get_user_id_from_token(credentials.credentials)
    if user_id is None:
        raise UnauthorizedError("La sesión no es válida o ha expirado.")
    user = UserRepository(db).get_by_id(user_id)
    if user is None or not user.is_active:
        raise UnauthorizedError("Usuario no autenticado.")
    return user
