"""create quotes and codi payment records

Revision ID: b184d3a9c702
Revises: a002634ef591
Create Date: 2026-12-15 23:30:00
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

from app.models.types import UTCDateTime

revision: str = "b184d3a9c702"
down_revision: Union[str, Sequence[str], None] = "a002634ef591"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "quotes",
        sa.Column("owner_id", sa.Uuid(), nullable=False),
        sa.Column("customer_name", sa.String(length=150), nullable=False),
        sa.Column("project_description", sa.String(length=300), nullable=False),
        sa.Column("total_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("deposit_amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("share_token_hash", sa.String(length=64), nullable=True),
        sa.Column("approved_at", UTCDateTime(timezone=True), nullable=True),
        sa.Column("project_started_at", UTCDateTime(timezone=True), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", UTCDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", UTCDateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "status IN ('draft', 'sent', 'approved', 'paid')",
            name=op.f("ck_quotes_status_valid"),
        ),
        sa.CheckConstraint(
            "total_amount > 0", name=op.f("ck_quotes_total_amount_positive")
        ),
        sa.CheckConstraint(
            "deposit_amount > 0", name=op.f("ck_quotes_deposit_amount_positive")
        ),
        sa.CheckConstraint(
            "deposit_amount <= total_amount",
            name=op.f("ck_quotes_deposit_not_over_total"),
        ),
        sa.ForeignKeyConstraint(
            ["owner_id"],
            ["users.id"],
            name=op.f("fk_quotes_owner_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quotes")),
        sa.UniqueConstraint(
            "share_token_hash", name=op.f("uq_quotes_share_token_hash")
        ),
    )
    op.create_index(op.f("ix_quotes_owner_id"), "quotes", ["owner_id"])
    op.create_index(op.f("ix_quotes_status"), "quotes", ["status"])

    op.create_table(
        "quote_payment_requests",
        sa.Column("quote_id", sa.Uuid(), nullable=False),
        sa.Column("pey_qr_id", sa.String(length=100), nullable=False),
        sa.Column("qr_string", sa.Text(), nullable=False),
        sa.Column("qr_image_data", sa.Text(), nullable=False),
        sa.Column("expires_at", UTCDateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", UTCDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", UTCDateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["quote_id"],
            ["quotes.id"],
            name=op.f("fk_quote_payment_requests_quote_id_quotes"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quote_payment_requests")),
        sa.UniqueConstraint("pey_qr_id", name=op.f("uq_quote_payment_requests_pey_qr_id")),
    )
    op.create_index(
        op.f("ix_quote_payment_requests_quote_id"),
        "quote_payment_requests",
        ["quote_id"],
    )

    op.create_table(
        "quote_payments",
        sa.Column("payment_request_id", sa.Uuid(), nullable=False),
        sa.Column("pey_transaction_id", sa.String(length=100), nullable=False),
        sa.Column("webhook_id", sa.String(length=200), nullable=False),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("paid_at", UTCDateTime(timezone=True), nullable=False),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", UTCDateTime(timezone=True), nullable=False),
        sa.Column("updated_at", UTCDateTime(timezone=True), nullable=False),
        sa.CheckConstraint("amount > 0", name=op.f("ck_quote_payments_amount_positive")),
        sa.ForeignKeyConstraint(
            ["payment_request_id"],
            ["quote_payment_requests.id"],
            name=op.f("fk_quote_payments_payment_request_id_quote_payment_requests"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_quote_payments")),
        sa.UniqueConstraint(
            "pey_transaction_id", name=op.f("uq_quote_payments_pey_transaction_id")
        ),
        sa.UniqueConstraint("webhook_id", name=op.f("uq_quote_payments_webhook_id")),
    )
    op.create_index(
        op.f("ix_quote_payments_payment_request_id"),
        "quote_payments",
        ["payment_request_id"],
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_quote_payments_payment_request_id"), table_name="quote_payments"
    )
    op.drop_table("quote_payments")
    op.drop_index(
        op.f("ix_quote_payment_requests_quote_id"),
        table_name="quote_payment_requests",
    )
    op.drop_table("quote_payment_requests")
    op.drop_index(op.f("ix_quotes_status"), table_name="quotes")
    op.drop_index(op.f("ix_quotes_owner_id"), table_name="quotes")
    op.drop_table("quotes")
