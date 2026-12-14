"""Repositorio de membresías."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import Membership


class MembershipRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, membership: Membership) -> Membership:
        self.db.add(membership)
        self.db.flush()
        return membership

    def get(
        self, organization_id: uuid.UUID, user_id: uuid.UUID
    ) -> Membership | None:
        return self.db.scalar(
            select(Membership).where(
                Membership.organization_id == organization_id,
                Membership.user_id == user_id,
            )
        )

    def list_for_organization(
        self, organization_id: uuid.UUID
    ) -> list[Membership]:
        return list(
            self.db.scalars(
                select(Membership)
                .where(Membership.organization_id == organization_id)
                .options(selectinload(Membership.user))
                .order_by(Membership.created_at)
            )
        )

    def count_owners(self, organization_id: uuid.UUID) -> int:
        return (
            self.db.scalar(
                select(func.count(Membership.id)).where(
                    Membership.organization_id == organization_id,
                    Membership.role == "owner",
                )
            )
            or 0
        )

    def delete(self, membership: Membership) -> None:
        self.db.delete(membership)
        self.db.flush()
