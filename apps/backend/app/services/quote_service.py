"""Quote lifecycle, public approval, and verified CoDi payment handling."""

import base64
import binascii
import hashlib
import hmac
import io
import re
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import qrcode
from qrcode.constants import ERROR_CORRECT_M
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.models import Quote, QuotePayment, QuotePaymentRequest, User
from app.models.types import utc_now
from app.repositories import QuoteRepository
from app.schemas.quote import (
    PaymentQrOut,
    PublicQuoteOut,
    QuoteCreate,
    QuoteOut,
    QuoteUpdate,
    ShareTokenOut,
)
from app.schemas.quote import PeyQrWebhook
from app.services import ConflictError, NotFoundError, ServiceUnavailableError
from app.services import pey_client
from app.services.errors import UnauthorizedError

_QR_EXPIRATION_SECONDS = 3600
_WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS = 300


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _money(value: Decimal | int | float) -> Decimal:
    return Decimal(str(value)).quantize(Decimal("0.01"))


def _quote_out(quote: Quote, amount_paid: Decimal | int | float) -> QuoteOut:
    return QuoteOut(
        id=quote.id,
        customer_name=quote.customer_name,
        project_description=quote.project_description,
        total_amount=quote.total_amount,
        deposit_amount=quote.deposit_amount,
        status=quote.status,  # type: ignore[arg-type]
        amount_paid=_money(amount_paid),
        created_at=quote.created_at,
        updated_at=quote.updated_at,
        approved_at=quote.approved_at,
        project_started_at=quote.project_started_at,
    )


def create_quote(db: Session, owner: User, data: QuoteCreate) -> QuoteOut:
    if data.deposit_amount > data.total_amount:
        raise ConflictError("El anticipo no puede ser mayor que el total.")
    quote = Quote(
        owner_id=owner.id,
        customer_name=data.customer_name,
        project_description=data.project_description,
        total_amount=data.total_amount,
        deposit_amount=data.deposit_amount,
        status="draft",
    )
    repository = QuoteRepository(db)
    repository.create(quote)
    db.commit()
    db.refresh(quote)
    return _quote_out(quote, Decimal("0"))


def list_quotes(db: Session, owner: User) -> list[QuoteOut]:
    return [
        _quote_out(quote, amount_paid)
        for quote, amount_paid in QuoteRepository(db).list_for_owner(owner.id)
    ]


def get_quote(
    db: Session, owner: User, quote_id: uuid.UUID
) -> QuoteOut:
    row = QuoteRepository(db).get_for_owner(owner.id, quote_id)
    if row is None:
        raise NotFoundError("Cotización no encontrada.")
    return _quote_out(*row)


def update_quote(
    db: Session, owner: User, quote_id: uuid.UUID, data: QuoteUpdate
) -> QuoteOut:
    repository = QuoteRepository(db)
    row = repository.get_for_owner(owner.id, quote_id, lock=True)
    if row is None:
        raise NotFoundError("Cotización no encontrada.")
    quote, amount_paid = row
    if quote.status != "draft":
        raise ConflictError("Solo puedes editar una cotización en borrador.")

    changes = data.model_dump(exclude_unset=True)
    total = changes.get("total_amount", quote.total_amount)
    deposit = changes.get("deposit_amount", quote.deposit_amount)
    if deposit > total:
        raise ConflictError("El anticipo no puede ser mayor que el total.")
    for field, value in changes.items():
        setattr(quote, field, value)
    db.commit()
    db.refresh(quote)
    return _quote_out(quote, amount_paid)


def create_share_link(
    db: Session, owner: User, quote_id: uuid.UUID
) -> ShareTokenOut:
    repository = QuoteRepository(db)
    row = repository.get_for_owner(owner.id, quote_id, lock=True)
    if row is None:
        raise NotFoundError("Cotización no encontrada.")
    quote, _ = row
    if quote.status not in {"draft", "sent"}:
        raise ConflictError(
            "No se puede compartir de nuevo una cotización ya aceptada."
        )

    token = secrets.token_urlsafe(32)
    quote.share_token_hash = _token_hash(token)
    quote.status = "sent"
    db.commit()
    return ShareTokenOut(share_token=token)


def _public_quote_out(
    db: Session, quote: Quote, amount_paid: Decimal | int | float
) -> PublicQuoteOut:
    payment_qr = None
    if quote.status == "approved":
        request = QuoteRepository(db).latest_payment_request(quote.id)
        if request is not None and request.expires_at > utc_now():
            payment_qr = PaymentQrOut(
                image_data=request.qr_image_data,
                amount=quote.deposit_amount,
                expires_at=request.expires_at,
            )
    return PublicQuoteOut(
        customer_name=quote.customer_name,
        project_description=quote.project_description,
        total_amount=quote.total_amount,
        deposit_amount=quote.deposit_amount,
        status=quote.status,  # type: ignore[arg-type]
        amount_paid=_money(amount_paid),
        project_started_at=quote.project_started_at,
        payment_qr=payment_qr,
    )


def get_public_quote(db: Session, token: str) -> PublicQuoteOut:
    row = QuoteRepository(db).get_for_share_token(_token_hash(token))
    if row is None:
        raise NotFoundError("El enlace de esta cotización no existe o venció.")
    return _public_quote_out(db, *row)


def approve_public_quote(db: Session, token: str) -> PublicQuoteOut:
    repository = QuoteRepository(db)
    row = repository.get_for_share_token(_token_hash(token), lock=True)
    if row is None:
        raise NotFoundError("El enlace de esta cotización no existe o venció.")
    quote, amount_paid = row
    if quote.status == "sent":
        quote.status = "approved"
        quote.approved_at = utc_now()
        db.commit()
        db.refresh(quote)
    elif quote.status not in {"approved", "paid"}:
        raise ConflictError("Esta cotización todavía no está disponible.")
    return _public_quote_out(db, quote, amount_paid)


def _qr_image_data(qr_string: str) -> str:
    qr = qrcode.QRCode(
        version=None,
        error_correction=ERROR_CORRECT_M,
        box_size=8,
        border=4,
    )
    qr.add_data(qr_string)
    qr.make(fit=True)
    image = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    return f"data:image/png;base64,{base64.b64encode(buffer.getvalue()).decode('ascii')}"


def create_public_payment_qr(db: Session, token: str) -> PublicQuoteOut:
    repository = QuoteRepository(db)
    row = repository.get_for_share_token(_token_hash(token))
    if row is None:
        raise NotFoundError("El enlace de esta cotización no existe o venció.")
    quote, amount_paid = row
    if quote.status == "paid":
        return _public_quote_out(db, quote, amount_paid)
    if quote.status != "approved":
        raise ConflictError("Primero debes aceptar la cotización.")

    now = utc_now()
    existing = repository.latest_payment_request(quote.id)
    if existing is not None and existing.expires_at > now:
        return _public_quote_out(db, quote, amount_paid)

    pey_qr = pey_client.create_codi_qr(
        amount=quote.deposit_amount,
        concept=f"Anticipo {quote.customer_name}"[:40],
        num_ref=str((quote.id.int % 9_999_999) + 1),
    )
    expires_at = now + timedelta(seconds=_QR_EXPIRATION_SECONDS)
    payment_request = QuotePaymentRequest(
        quote_id=quote.id,
        pey_qr_id=pey_qr.id,
        qr_string=pey_qr.qr_string,
        qr_image_data=_qr_image_data(pey_qr.qr_string),
        expires_at=expires_at,
    )
    db.add(payment_request)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise ConflictError(
            "No se pudo guardar el código de pago. Actualiza la página e intenta de nuevo."
        ) from None
    return _public_quote_out(db, quote, amount_paid)


def verify_webhook_signature(
    raw_body: bytes,
    webhook_id: str | None,
    timestamp: str | None,
    signature_header: str | None,
) -> None:
    secret_value = get_settings().pey_webhook_secret
    if secret_value is None or not secret_value.get_secret_value():
        raise ServiceUnavailableError(
            "Configura PEY_WEBHOOK_SECRET en el backend para recibir pagos."
        )
    if not webhook_id or not timestamp or not signature_header:
        raise UnauthorizedError("Faltan encabezados de firma del webhook.")
    if len(webhook_id) > 200 or not re.fullmatch(r"[0-9]+", timestamp):
        raise UnauthorizedError("Los encabezados de firma del webhook no son válidos.")

    try:
        timestamp_seconds = int(timestamp)
        encoded_secret = secret_value.get_secret_value()
        if not encoded_secret.startswith("whsec_"):
            raise ValueError("Unexpected webhook secret format")
        key = base64.b64decode(encoded_secret[6:], validate=True)
        if not key:
            raise ValueError("Empty webhook signing key")
    except (ValueError, TypeError):
        raise ServiceUnavailableError(
            "PEY_WEBHOOK_SECRET no tiene un formato Standard Webhooks válido."
        ) from None
    if abs(int(datetime.now(timezone.utc).timestamp()) - timestamp_seconds) > (
        _WEBHOOK_TIMESTAMP_TOLERANCE_SECONDS
    ):
        raise UnauthorizedError("La firma del webhook ya no es válida.")

    signed_content = b".".join(
        (webhook_id.encode("utf-8"), timestamp.encode("ascii"), raw_body)
    )
    expected = hmac.new(key, signed_content, hashlib.sha256).digest()
    valid_signature = False
    for item in signature_header.split():
        version, separator, encoded_signature = item.partition(",")
        if version != "v1" or not separator:
            continue
        try:
            candidate = base64.b64decode(encoded_signature, validate=True)
        except (ValueError, binascii.Error):
            continue
        if hmac.compare_digest(candidate, expected):
            valid_signature = True
            break
    if not valid_signature:
        raise UnauthorizedError("La firma del webhook de Pey no es válida.")


def process_payment_webhook(
    db: Session,
    webhook_id: str,
    payload: PeyQrWebhook,
) -> bool:
    repository = QuoteRepository(db)
    if repository.payment_exists(payload.transaction_id, webhook_id):
        return False
    payment_request = repository.get_payment_request_by_qr_id(payload.codi_qr_id)
    if payment_request is None:
        raise NotFoundError("No se encontró el QR asociado a este pago.")

    quote = db.scalar(
        select(Quote)
        .where(Quote.id == payment_request.quote_id)
        .with_for_update()
    )
    if quote is None:
        raise NotFoundError("La cotización del pago ya no existe.")
    try:
        paid_at = datetime.fromtimestamp(payload.date_paid, tz=timezone.utc)
    except (OverflowError, OSError, ValueError):
        raise ConflictError("La fecha de pago enviada por Pey no es válida.") from None

    db.add(
        QuotePayment(
            payment_request_id=payment_request.id,
            pey_transaction_id=payload.transaction_id,
            webhook_id=webhook_id,
            amount=payload.amount,
            paid_at=paid_at,
        )
    )
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        if repository.payment_exists(payload.transaction_id, webhook_id):
            return False
        raise ConflictError("No se pudo registrar el pago recibido.") from None

    total_paid = repository.get_for_owner(quote.owner_id, quote.id)
    if total_paid is None:
        raise NotFoundError("La cotización del pago ya no existe.")
    if total_paid[1] >= quote.deposit_amount and quote.status != "paid":
        quote.status = "paid"
        quote.project_started_at = utc_now()
    db.commit()
    return True
