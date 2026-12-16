import pytest
from fastapi.testclient import TestClient

from app.core.database import get_db
from app.main import api, app


@pytest.fixture()
def client(sqlite_session_factory):
    """Cliente con ``get_db()`` reemplazada por sesiones SQLite en memoria."""

    def override_get_db():
        db = sqlite_session_factory()
        try:
            yield db
        finally:
            db.close()

    api.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        api.dependency_overrides.clear()


def test_root_redirects_to_frontend(client) -> None:
    response = client.get("/", follow_redirects=False)

    assert response.status_code == 307
    assert response.headers["location"] == "https://peyhackathon-2026.vercel.app"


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


def test_cors_headers_are_included_on_unhandled_errors() -> None:
    def failing_get_db():
        if False:
            yield
        raise RuntimeError("database unavailable")

    api.dependency_overrides[get_db] = failing_get_db
    try:
        with TestClient(app, raise_server_exceptions=False) as failing_client:
            response = failing_client.get(
                "/api/v1/health",
                headers={"Origin": "https://peyhackathon-2026.vercel.app"},
            )
    finally:
        api.dependency_overrides.clear()

    assert response.status_code == 500
    assert response.headers["access-control-allow-origin"] == (
        "https://peyhackathon-2026.vercel.app"
    )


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
