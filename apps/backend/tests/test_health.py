import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import app


@pytest.fixture()
def client(sqlite_session_factory):
    """Cliente con ``get_db()`` reemplazada por sesiones SQLite en memoria."""

    def override_get_db():
        db = sqlite_session_factory()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()


def test_health_endpoint_returns_service_status(client) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "message": "Hola, Peyhackathon",
    }


def test_v1_health_reports_connected_database(client) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "database": {"status": "connected"},
    }


def test_v1_health_reports_disconnected_database_without_leaking_secrets(
    client, monkeypatch
) -> None:
    monkeypatch.setattr(
        "app.api.health.check_database_connection", lambda db=None: False
    )

    response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json() == {
        "status": "error",
        "database": {"status": "disconnected"},
    }
    assert "password" not in response.text
    assert "postgresql" not in response.text


def test_ready_endpoint_reports_connected_database(client) -> None:
    response = client.get("/api/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready", "database": "connected"}


def test_ready_endpoint_reports_disconnected_database(client, monkeypatch) -> None:
    monkeypatch.setattr(
        "app.main.check_database_connection", lambda db=None: False
    )

    response = client.get("/api/ready")

    assert response.status_code == 503
    assert response.json() == {"status": "error", "database": "disconnected"}
