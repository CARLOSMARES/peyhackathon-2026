"""Repositorio de organizaciones."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Membership, Organization


class OrganizationRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, organization: Organization) -> Organization:
        self.db.add(organization)
        self.db.flush()
        return organization

    def get_by_id(self, organization_id: uuid.UUID) -> Organization | None:
        return self.db.get(Organization, organization_id)

    def get_by_slug(self, slug: str) -> Organization | None:
        return self.db.scalar(
            select(Organization).where(Organization.slug == slug)
        )

    def list_for_user(
        self, user_id: uuid.UUID
    ) -> list[tuple[Organization, str]]:
        rows = self.db.execute(
            select(Organization, Membership.role)
            .join(Membership, Membership.organization_id == Organization.id)
            .where(Membership.user_id == user_id)
            .order_by(Organization.created_at)
        ).all()
        return [(organization, role) for organization, role in rows]
