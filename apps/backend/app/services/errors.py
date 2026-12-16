"""Errores de dominio de la capa de servicios.

Los routers no conocen estos tipos: ``app.main`` registra un handler que los
traduce a la respuesta HTTP estándar ``{"detail": ...}``.
"""


class ServiceError(Exception):
    status_code = 500
    default_detail = "Error interno del servidor."

    def __init__(self, detail: str | None = None) -> None:
        self.detail = detail or self.default_detail
        super().__init__(self.detail)


class NotFoundError(ServiceError):
    status_code = 404
    default_detail = "Recurso no encontrado."


class UnauthorizedError(ServiceError):
    status_code = 401
    default_detail = "No autenticado."


class ForbiddenError(ServiceError):
    status_code = 403
    default_detail = "No tienes permiso para realizar esta acción."


class ConflictError(ServiceError):
    status_code = 409
    default_detail = "Conflicto con el estado actual del recurso."


class BadGatewayError(ServiceError):
    status_code = 502
    default_detail = "El proveedor de pagos no pudo completar la solicitud."


class ServiceUnavailableError(ServiceError):
    status_code = 503
    default_detail = "El servicio de pagos no está configurado."
