"""Quote and CoDi payment response schemas."""

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

QuoteStatus = Literal["draft", "sent", "approved", "paid"]


class QuoteCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    customer_name: str = Field(min_length=1, max_length=150)
    project_description: str = Field(min_length=1, max_length=300)
    total_amount: Decimal = Field(gt=0, le=1_000_000, max_digits=12, decimal_places=2)
    deposit_amount: Decimal = Field(gt=0, le=1_000_000, max_digits=12, decimal_places=2)


class QuoteUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    customer_name: str | None = Field(default=None, min_length=1, max_length=150)
    project_description: str | None = Field(
        default=None, min_length=1, max_length=300
    )
    total_amount: Decimal | None = Field(
        default=None, gt=0, le=1_000_000, max_digits=12, decimal_places=2
    )
    deposit_amount: Decimal | None = Field(
        default=None, gt=0, le=1_000_000, max_digits=12, decimal_places=2
    )


class QuoteOut(BaseModel):
    id: uuid.UUID
    customer_name: str
    project_description: str
    total_amount: Decimal
    deposit_amount: Decimal
    status: QuoteStatus
    amount_paid: Decimal
    created_at: datetime
    updated_at: datetime
    approved_at: datetime | None
    project_started_at: datetime | None


class ShareTokenOut(BaseModel):
    share_token: str


class PaymentQrOut(BaseModel):
    image_data: str
    amount: Decimal
    expires_at: datetime


class PublicQuoteOut(BaseModel):
    customer_name: str
    project_description: str
    total_amount: Decimal
    deposit_amount: Decimal
    status: QuoteStatus
    amount_paid: Decimal
    project_started_at: datetime | None
    payment_qr: PaymentQrOut | None


class PeyQrWebhook(BaseModel):
    model_config = ConfigDict(extra="ignore", populate_by_name=True)

    event_type: Literal["codi.qr.payment_received"] = Field(alias="type")
    amount: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    codi_qr_id: str = Field(alias="codiQrId", min_length=1, max_length=100)
    transaction_id: str = Field(
        alias="transactionId", min_length=1, max_length=100
    )
    date_paid: int = Field(alias="datePaid", gt=0)
