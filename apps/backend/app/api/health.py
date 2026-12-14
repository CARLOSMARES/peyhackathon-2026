"""Endpoint de health check: verifica la conexión real con PostgreSQL."""

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import check_database_connection, get_db

router = APIRouter(prefix="/api/v1", tags=["health"])


class DatabaseStatus(BaseModel):
    status: str


class HealthResponse(BaseModel):
    status: str
    database: DatabaseStatus


@router.get("/health", response_model=None)
def health_check(db: Session = Depends(get_db)) -> HealthResponse | JSONResponse:
    """Devuelve el estado de la aplicación y de la base de datos.

    Si PostgreSQL no está disponible responde ``503`` sin exponer
    credenciales, cadenas de conexión ni detalles internos.
    """
    if check_database_connection(db):
        return HealthResponse(
            status="ok",
            database=DatabaseStatus(status="connected"),
        )
    return JSONResponse(
        status_code=503,
        content={"status": "error", "database": {"status": "disconnected"}},
    )
