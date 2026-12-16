"""Authenticated quote management and public customer approval."""

import json
import uuid

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import User
from app.schemas.quote import (
    PeyQrWebhook,
    PublicQuoteOut,
    QuoteCreate,
    QuoteOut,
    QuoteUpdate,
    ShareTokenOut,
)
from app.services.quote_service import (
    approve_public_quote,
    create_public_payment_qr,
    create_quote,
    create_share_link,
    get_public_quote,
    get_quote,
    list_quotes,
    process_payment_webhook,
    update_quote,
    verify_webhook_signature,
)

router = APIRouter(prefix="/api/v1", tags=["quotes"])


@router.post("/quotes", response_model=QuoteOut, status_code=201)
def post_quote(
    data: QuoteCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuoteOut:
    return create_quote(db, current_user, data)


@router.get("/quotes", response_model=list[QuoteOut])
def get_quotes(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[QuoteOut]:
    return list_quotes(db, current_user)


@router.get("/quotes/{quote_id}", response_model=QuoteOut)
def get_quote_by_id(
    quote_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuoteOut:
    return get_quote(db, current_user, quote_id)


@router.patch("/quotes/{quote_id}", response_model=QuoteOut)
def patch_quote(
    quote_id: uuid.UUID,
    data: QuoteUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> QuoteOut:
    return update_quote(db, current_user, quote_id, data)


@router.post("/quotes/{quote_id}/share", response_model=ShareTokenOut)
def share_quote(
    quote_id: uuid.UUID,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ShareTokenOut:
    return create_share_link(db, current_user, quote_id)


@router.get("/public/quotes/{token}", response_model=PublicQuoteOut)
def get_shared_quote(
    token: str,
    db: Session = Depends(get_db),
) -> PublicQuoteOut:
    return get_public_quote(db, token)


@router.post("/public/quotes/{token}/accept", response_model=PublicQuoteOut)
def accept_shared_quote(
    token: str,
    db: Session = Depends(get_db),
) -> PublicQuoteOut:
    return approve_public_quote(db, token)


@router.post(
    "/public/quotes/{token}/payment-qr", response_model=PublicQuoteOut
)
def request_quote_payment_qr(
    token: str,
    db: Session = Depends(get_db),
) -> PublicQuoteOut:
    return create_public_payment_qr(db, token)


@router.post("/webhooks/pey", summary="Recibir confirmaciones de pago Pey")
async def pey_webhook(
    request: Request,
    db: Session = Depends(get_db),
) -> dict[str, bool]:
    webhook_id = request.headers.get("webhook-id")
    timestamp = request.headers.get("webhook-timestamp")
    signature = request.headers.get("webhook-signature")
    raw_body = await request.body()
    verify_webhook_signature(raw_body, webhook_id, timestamp, signature)

    try:
        event = json.loads(raw_body)
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise HTTPException(
            status_code=400, detail="El cuerpo del webhook no contiene JSON válido."
        ) from None
    if not isinstance(event, dict):
        raise HTTPException(
            status_code=400, detail="El cuerpo del webhook debe ser un objeto JSON."
        )
    if event.get("type") != "codi.qr.payment_received":
        return {"received": True, "processed": False}
    try:
        payload = PeyQrWebhook.model_validate(event)
    except ValidationError as exc:
        raise HTTPException(
            status_code=422,
            detail="El webhook de pago no contiene los campos requeridos.",
        ) from exc

    if not webhook_id or len(webhook_id) > 200:
        raise HTTPException(
            status_code=400, detail="El identificador del webhook no es válido."
        )
    processed = process_payment_webhook(db, webhook_id, payload)
    return {"received": True, "processed": processed}
