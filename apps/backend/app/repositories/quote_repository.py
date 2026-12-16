"""Persistence queries for quotes and CoDi payment records."""

import uuid
from decimal import Decimal

from sqlalchemy import Numeric, func, select
from sqlalchemy.orm import Session, joinedload

from app.models import Quote, QuotePayment, QuotePaymentRequest


class QuoteRepository:
    def __init__(self, db: Session) -> None:
        self.db = db

    @staticmethod
    def _paid_amount():
        return (
            select(func.coalesce(func.sum(QuotePayment.amount), 0))
            .join(
                QuotePaymentRequest,
                QuotePaymentRequest.id == QuotePayment.payment_request_id,
            )
            .where(QuotePaymentRequest.quote_id == Quote.id)
            .scalar_subquery()
            .cast(Numeric(12, 2))
        )

    def create(self, quote: Quote) -> Quote:
        self.db.add(quote)
        self.db.flush()
        return quote

    def list_for_owner(
        self, owner_id: uuid.UUID
    ) -> list[tuple[Quote, Decimal]]:
        return list(
            self.db.execute(
                select(Quote, self._paid_amount())
                .where(Quote.owner_id == owner_id)
                .order_by(Quote.created_at.desc())
            ).all()
        )

    def get_for_owner(
        self, owner_id: uuid.UUID, quote_id: uuid.UUID, *, lock: bool = False
    ) -> tuple[Quote, Decimal] | None:
        statement = (
            select(Quote, self._paid_amount())
            .where(Quote.owner_id == owner_id, Quote.id == quote_id)
        )
        if lock:
            statement = statement.with_for_update()
        return self.db.execute(statement).one_or_none()

    def get_for_share_token(
        self, token_hash: str, *, lock: bool = False
    ) -> tuple[Quote, Decimal] | None:
        statement = select(Quote, self._paid_amount()).where(
            Quote.share_token_hash == token_hash
        )
        if lock:
            statement = statement.with_for_update()
        return self.db.execute(statement).one_or_none()

    def latest_payment_request(
        self, quote_id: uuid.UUID
    ) -> QuotePaymentRequest | None:
        return self.db.scalar(
            select(QuotePaymentRequest)
            .where(QuotePaymentRequest.quote_id == quote_id)
            .order_by(QuotePaymentRequest.created_at.desc())
            .limit(1)
        )

    def get_payment_request_by_qr_id(
        self, qr_id: str
    ) -> QuotePaymentRequest | None:
        return self.db.scalar(
            select(QuotePaymentRequest)
            .options(joinedload(QuotePaymentRequest.quote))
            .where(QuotePaymentRequest.pey_qr_id == qr_id)
        )

    def payment_exists(self, transaction_id: str, webhook_id: str) -> bool:
        return self.db.scalar(
            select(QuotePayment.id).where(
                (QuotePayment.pey_transaction_id == transaction_id)
                | (QuotePayment.webhook_id == webhook_id)
            )
        ) is not None
