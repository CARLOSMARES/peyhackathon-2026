"""Registration and login endpoints."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token, verify_password
from app.models.types import utc_now
from app.repositories import UserRepository
from app.schemas.auth import AccessTokenOut, LoginRequest
from app.services.errors import UnauthorizedError

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])


@router.post("/login", response_model=AccessTokenOut, summary="Iniciar sesión")
def login(data: LoginRequest, db: Session = Depends(get_db)) -> AccessTokenOut:
    user = UserRepository(db).get_by_email(data.email)
    if (
        user is None
        or not user.is_active
        or not verify_password(data.password, user.password_hash)
    ):
        raise UnauthorizedError("Correo electrónico o contraseña incorrectos.")

    user.last_login_at = utc_now()
    db.commit()
    db.refresh(user)
    token, expires_in = create_access_token(user.id)
    return AccessTokenOut(
        access_token=token,
        expires_in=expires_in,
        user=user,
    )
