from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from shared_py import greeting

from app.api.health import router as health_router
from app.core.config import get_settings
from app.core.database import check_database_connection, dispose_engine, get_db

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    dispose_engine()


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    debug=settings.debug,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(health_router)


# Endpoints heredados del monorepo; el frontend consume /api/health y
# /api/v1/health es el health check oficial que verifica PostgreSQL.
@app.get("/api/health")
def health() -> dict[str, str]:
    return {"status": "ok", "message": greeting("Peyhackathon")}


@app.get("/api/ready", response_model=None)
def readiness(db: Session = Depends(get_db)) -> dict[str, str] | JSONResponse:
    if check_database_connection(db):
        return {"status": "ready", "database": "connected"}
    return JSONResponse(
        status_code=503,
        content={"status": "error", "database": "disconnected"},
    )
