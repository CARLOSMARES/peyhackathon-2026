"""Repositorio de usuarios: solo consultas/escrituras, sin reglas."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Membership, User


class UserRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, user: User) -> User:
        self.db.add(user)
        self.db.flush()
        return user

    def get_by_id(self, user_id: uuid.UUID) -> User | None:
        return self.db.get(User, user_id)

    def get_by_email(self, email: str) -> User | None:
        return self.db.scalar(
            select(User).where(User.email == email.strip().lower())
        )

    def shares_organization(
        self, user_id: uuid.UUID, other_user_id: uuid.UUID
    ) -> bool:
        mine = select(Membership.organization_id).where(
            Membership.user_id == user_id
        )
        return (
            self.db.scalar(
                select(Membership.id)
                .where(Membership.user_id == other_user_id)
                .where(Membership.organization_id.in_(mine))
                .limit(1)
            )
            is not None
        )
