"""Quotes, CoDi payment requests, and confirmed payments."""

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base
from app.models.mixins import TimestampMixin, UUIDMixin
from app.models.types import UTCDateTime, UUIDType


class Quote(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "quotes"
    __table_args__ = (
        CheckConstraint(
            "status IN ('draft', 'sent', 'approved', 'paid')",
            name="status_valid",
        ),
        CheckConstraint("total_amount > 0", name="total_amount_positive"),
        CheckConstraint("deposit_amount > 0", name="deposit_amount_positive"),
        CheckConstraint(
            "deposit_amount <= total_amount", name="deposit_not_over_total"
        ),
        UniqueConstraint("share_token_hash"),
    )

    owner_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    customer_name: Mapped[str] = mapped_column(String(150), nullable=False)
    project_description: Mapped[str] = mapped_column(String(300), nullable=False)
    total_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    deposit_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    status: Mapped[str] = mapped_column(
        String(20), nullable=False, default="draft", index=True
    )
    share_token_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    project_started_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime, nullable=True
    )

    payment_requests: Mapped[list["QuotePaymentRequest"]] = relationship(
        back_populates="quote",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class QuotePaymentRequest(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "quote_payment_requests"
    __table_args__ = (UniqueConstraint("pey_qr_id"),)

    quote_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType, ForeignKey("quotes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    pey_qr_id: Mapped[str] = mapped_column(String(100), nullable=False)
    qr_string: Mapped[str] = mapped_column(Text, nullable=False)
    qr_image_data: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    quote: Mapped[Quote] = relationship(back_populates="payment_requests")
    payments: Mapped[list["QuotePayment"]] = relationship(
        back_populates="payment_request",
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class QuotePayment(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "quote_payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="amount_positive"),
        UniqueConstraint("pey_transaction_id"),
        UniqueConstraint("webhook_id"),
    )

    payment_request_id: Mapped[uuid.UUID] = mapped_column(
        UUIDType,
        ForeignKey("quote_payment_requests.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    pey_transaction_id: Mapped[str] = mapped_column(String(100), nullable=False)
    webhook_id: Mapped[str] = mapped_column(String(200), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    paid_at: Mapped[datetime] = mapped_column(UTCDateTime, nullable=False)

    payment_request: Mapped[QuotePaymentRequest] = relationship(
        back_populates="payments"
    )
