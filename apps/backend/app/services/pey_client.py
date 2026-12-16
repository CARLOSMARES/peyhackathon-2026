"""Server-side client for the Pey CoDi QR endpoint."""

from dataclasses import dataclass
from decimal import Decimal

import httpx

from app.core.config import get_settings
from app.services.errors import BadGatewayError, ServiceUnavailableError


@dataclass(frozen=True)
class PeyQr:
    id: str
    qr_string: str


def create_codi_qr(amount: Decimal, concept: str, num_ref: str) -> PeyQr:
    settings = get_settings()
    api_key = settings.pey_api_key.get_secret_value()
    if not api_key:
        raise ServiceUnavailableError(
            "Configura PEY_API_KEY en el backend para habilitar cobros CoDi."
        )

    try:
        response = httpx.post(
            f"{settings.pey_api_url.rstrip('/')}/codi/qr",
            headers={
                "Authorization": f"Bearer {api_key}",
                "Accept": "application/json",
                "Content-Type": "application/json",
            },
            json={
                "amount": float(amount),
                "concept": concept[:40],
                "expiration": 3600,
                "numRef": num_ref,
            },
            timeout=15,
        )
    except httpx.TimeoutException as exc:
        raise BadGatewayError(
            "Pey tardó demasiado en crear el código CoDi. Intenta de nuevo."
        ) from exc
    except httpx.RequestError as exc:
        raise BadGatewayError(
            "No fue posible conectar con el servicio de pagos Pey."
        ) from exc

    try:
        payload = response.json()
    except ValueError:
        payload = None

    if response.is_error:
        message = None
        if isinstance(payload, dict):
            error = payload.get("error")
            if isinstance(error, dict) and isinstance(error.get("message"), str):
                message = error["message"]
        detail = (
            f"Pey rechazó la solicitud: {message}"
            if message
            else f"Pey respondió con el estado {response.status_code}."
        )
        raise BadGatewayError(detail)

    if (
        not isinstance(payload, dict)
        or not isinstance(payload.get("id"), str)
        or not isinstance(payload.get("qrString"), str)
    ):
        raise BadGatewayError("Pey devolvió una respuesta de QR incompleta.")
    return PeyQr(id=payload["id"], qr_string=payload["qrString"])
