import base64
import hashlib
import hmac
import json
import time
import uuid
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.core.database import get_db
from app.core.config import get_settings
from app.core.security import create_access_token, verify_password
from app.main import api, app
from app.models import Base, Membership, Organization, User
from app.models import Quote, QuotePayment
from app.services.pey_client import PeyQr
from app.services.organization_service import slugify


@pytest.fixture()
def env():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(
        bind=engine, autocommit=False, autoflush=False, expire_on_commit=False
    )

    def override_get_db():
        db = factory()
        try:
            yield db
        finally:
            db.close()

    api.dependency_overrides[get_db] = override_get_db
    try:
        yield SimpleNamespace(client=TestClient(app), factory=factory)
    finally:
        api.dependency_overrides.clear()
        engine.dispose()


def insert_user(factory, email: str, first_name: str = "Ana") -> User:
    db = factory()
    try:
        user = User(
            first_name=first_name,
            last_name="Test",
            email=email,
            password_hash="direct-hash",
        )
        db.add(user)
        db.commit()
        return user
    finally:
        db.close()


def headers(user) -> dict[str, str]:
    user_id = user["id"] if isinstance(user, dict) else user.id
    token, _ = create_access_token(uuid.UUID(str(user_id)))
    return {"Authorization": f"Bearer {token}"}


def api_create_user(client, email: str, **overrides) -> dict:
    payload = {
        "first_name": "Ana",
        "last_name": "Paz",
        "email": email,
        "password": "secreto123",
    }
    payload.update(overrides)
    response = client.post("/api/v1/users", json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def api_create_org(client, owner, name: str = "Acme", **overrides) -> dict:
    payload = {"name": name}
    payload.update(overrides)
    response = client.post(
        "/api/v1/organizations", headers=headers(owner), json=payload
    )
    assert response.status_code == 201, response.text
    return response.json()


def add_member(client, owner, org_id: str, **payload) -> dict:
    response = client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=headers(owner),
        json=payload,
    )
    assert response.status_code == 201, response.text
    return response.json()


def api_create_quote(client, owner, **overrides) -> dict:
    payload = {
        "customer_name": "Clínica Sol",
        "project_description": "Sitio web",
        "total_amount": "15000.00",
        "deposit_amount": "4500.00",
    }
    payload.update(overrides)
    response = client.post("/api/v1/quotes", headers=headers(owner), json=payload)
    assert response.status_code == 201, response.text
    return response.json()


def signed_webhook_headers(secret: bytes, webhook_id: str, body: bytes) -> dict[str, str]:
    timestamp = str(int(time.time()))
    signed_content = b".".join(
        (webhook_id.encode("utf-8"), timestamp.encode("ascii"), body)
    )
    signature = base64.b64encode(
        hmac.new(secret, signed_content, hashlib.sha256).digest()
    ).decode("ascii")
    return {
        "webhook-id": webhook_id,
        "webhook-timestamp": timestamp,
        "webhook-signature": f"v1,{signature}",
    }


# --- Usuarios --------------------------------------------------------------


def test_create_user_normalizes_email_and_hides_password(env) -> None:
    user = api_create_user(env.client, "  ANA@Test.COM ")

    assert user["email"] == "ana@test.com"
    assert user["is_active"] is True
    assert user["created_at"] and user["updated_at"]
    assert "password" not in user
    assert "password_hash" not in user


def test_created_user_password_is_hashed_and_verifiable(env) -> None:
    api_create_user(env.client, "hash@test.com", password="secreto123")

    db = env.factory()
    try:
        stored = db.query(User).one()
        assert stored.password_hash != "secreto123"
        assert verify_password("secreto123", stored.password_hash) is True
        assert verify_password("otra-clave", stored.password_hash) is False
    finally:
        db.close()


def test_create_user_duplicate_email_case_insensitive_conflict(env) -> None:
    api_create_user(env.client, "dup@test.com")

    response = env.client.post(
        "/api/v1/users",
        json={
            "first_name": "Otra",
            "last_name": "Persona",
            "email": "DUP@test.com",
            "password": "secreto123",
        },
    )

    assert response.status_code == 409


def test_create_user_validation_errors(env) -> None:
    bad_email = env.client.post(
        "/api/v1/users",
        json={
            "first_name": "Ana",
            "last_name": "Paz",
            "email": "no-es-email",
            "password": "secreto123",
        },
    )
    short_password = env.client.post(
        "/api/v1/users",
        json={
            "first_name": "Ana",
            "last_name": "Paz",
            "email": "ok@test.com",
            "password": "123",
        },
    )

    assert bad_email.status_code == 422
    assert short_password.status_code == 422


def test_my_profile_requires_valid_identity(env) -> None:
    user = insert_user(env.factory, "me@test.com")

    assert env.client.get("/api/v1/users/me").status_code == 401
    assert (
        env.client.get(
            "/api/v1/users/me", headers={"Authorization": "Bearer no-uuid"}
        ).status_code
        == 401
    )
    assert (
        env.client.get(
            "/api/v1/users/me", headers={"Authorization": "Bearer " + create_access_token(uuid.uuid4())[0]}
        ).status_code
        == 401
    )
    assert (
        env.client.get(
            "/api/v1/users/me", headers={"X-User-ID": str(user.id)}
        ).status_code
        == 401
    )

    response = env.client.get("/api/v1/users/me", headers=headers(user))
    assert response.status_code == 200
    assert response.json()["id"] == str(user.id)


def test_update_my_profile(env) -> None:
    user = insert_user(env.factory, "patch@test.com")

    response = env.client.patch(
        "/api/v1/users/me",
        headers=headers(user),
        json={"first_name": "María", "phone": "+54911000000"},
    )

    assert response.status_code == 200
    assert response.json()["first_name"] == "María"
    assert response.json()["phone"] == "+54911000000"

    # El email no se cambia desde el perfil.
    forbidden = env.client.patch(
        "/api/v1/users/me",
        headers=headers(user),
        json={"email": "nuevo@test.com"},
    )
    assert forbidden.status_code == 422


def test_other_user_visible_only_with_shared_organization(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")
    member = insert_user(env.factory, "member@test.com", first_name="Beto")
    outsider = insert_user(env.factory, "outsider@test.com", first_name="Ceci")

    organization = api_create_org(env.client, owner)
    add_member(
        env.client,
        owner,
        organization["id"],
        user_id=str(member.id),
        role="member",
    )

    visible = env.client.get(
        f"/api/v1/users/{member.id}", headers=headers(owner)
    )
    assert visible.status_code == 200

    hidden = env.client.get(
        f"/api/v1/users/{outsider.id}", headers=headers(owner)
    )
    assert hidden.status_code == 403

    missing = env.client.get(
        f"/api/v1/users/{uuid.uuid4()}", headers=headers(owner)
    )
    assert missing.status_code == 404


# --- Organizaciones --------------------------------------------------------


def test_create_organization_assigns_owner_and_generates_slug(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")

    organization = api_create_org(env.client, owner, name="Mi Empresa!")

    assert organization["slug"] == "mi-empresa"
    assert organization["current_user_role"] == "owner"

    members = env.client.get(
        f"/api/v1/organizations/{organization['id']}/members",
        headers=headers(owner),
    )
    assert members.status_code == 200
    assert members.json()[0]["user_id"] == str(owner.id)
    assert members.json()[0]["role"] == "owner"


def test_organization_slug_is_unique(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")

    first = api_create_org(env.client, owner, name="Acme")
    second = api_create_org(env.client, owner, name="Acme")
    custom = api_create_org(env.client, owner, name="Otra", slug="acme-sa")

    assert first["slug"] == "acme"
    assert second["slug"] == "acme-2"
    assert custom["slug"] == "acme-sa"

    conflict = env.client.post(
        "/api/v1/organizations",
        headers=headers(owner),
        json={"name": "Tercera", "slug": "acme"},
    )
    assert conflict.status_code == 409


def test_slugify_handles_accents_and_symbols() -> None:
    assert slugify("¡Hola Mundo! Ñandú") == "hola-mundo-nandu"
    assert slugify("!!!") == "organization"
    assert slugify("  Espacios   múltiples  ") == "espacios-multiples"


def test_list_organizations_only_mine_and_non_member_forbidden(env) -> None:
    ana = insert_user(env.factory, "ana@test.com")
    beto = insert_user(env.factory, "beto@test.com", first_name="Beto")
    org_ana = api_create_org(env.client, ana, name="De Ana")
    org_beto = api_create_org(env.client, beto, name="De Beto")

    mine = env.client.get("/api/v1/organizations", headers=headers(ana))
    assert [org["id"] for org in mine.json()] == [org_ana["id"]]

    forbidden = env.client.get(
        f"/api/v1/organizations/{org_beto['id']}", headers=headers(ana)
    )
    assert forbidden.status_code == 403

    missing = env.client.get(
        f"/api/v1/organizations/{uuid.uuid4()}", headers=headers(ana)
    )
    assert missing.status_code == 404


def test_update_organization_requires_admin_or_owner(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")
    member = insert_user(env.factory, "member@test.com", first_name="Mia")
    viewer = insert_user(env.factory, "viewer@test.com", first_name="Vic")
    admin = insert_user(env.factory, "admin@test.com", first_name="Ada")
    organization = api_create_org(env.client, owner)
    org_id = organization["id"]
    add_member(env.client, owner, org_id, email="member@test.com", role="member")
    add_member(env.client, owner, org_id, email="viewer@test.com", role="viewer")
    add_member(env.client, owner, org_id, email="admin@test.com", role="admin")

    for actor in (member, viewer):
        response = env.client.patch(
            f"/api/v1/organizations/{org_id}",
            headers=headers(actor),
            json={"name": "Sin permiso"},
        )
        assert response.status_code == 403

    by_admin = env.client.patch(
        f"/api/v1/organizations/{org_id}",
        headers=headers(admin),
        json={"name": "Renombrada por admin"},
    )
    assert by_admin.status_code == 200
    assert by_admin.json()["name"] == "Renombrada por admin"
    assert by_admin.json()["current_user_role"] == "admin"


# --- Membresías ------------------------------------------------------------


def test_add_member_by_email_and_duplicate_conflict(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")
    member = insert_user(env.factory, "member@test.com", first_name="Mia")
    organization = api_create_org(env.client, owner)
    org_id = organization["id"]

    created = add_member(
        env.client, owner, org_id, email="MEMBER@test.com", role="member"
    )
    assert created["user_id"] == str(member.id)
    assert created["user"]["first_name"] == "Mia"
    assert "email" not in created["user"]
    assert "password_hash" not in created["user"]

    duplicate = env.client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=headers(owner),
        json={"user_id": str(member.id), "role": "admin"},
    )
    assert duplicate.status_code == 409

    missing_user = env.client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=headers(owner),
        json={"email": "nadie@test.com", "role": "member"},
    )
    assert missing_user.status_code == 404

    by_member = env.client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=headers(member),
        json={"email": "owner@test.com", "role": "viewer"},
    )
    assert by_member.status_code == 403


def test_admin_cannot_grant_owner_role(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")
    admin = insert_user(env.factory, "admin@test.com", first_name="Ada")
    target = insert_user(env.factory, "target@test.com", first_name="Teo")
    organization = api_create_org(env.client, owner)
    org_id = organization["id"]
    add_member(env.client, owner, org_id, email="admin@test.com", role="admin")

    by_admin = env.client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=headers(admin),
        json={"user_id": str(target.id), "role": "owner"},
    )
    assert by_admin.status_code == 403

    by_owner = env.client.post(
        f"/api/v1/organizations/{org_id}/members",
        headers=headers(owner),
        json={"user_id": str(target.id), "role": "owner"},
    )
    assert by_owner.status_code == 201
    assert by_owner.json()["role"] == "owner"


def test_change_member_role_and_last_owner_protection(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")
    member = insert_user(env.factory, "member@test.com", first_name="Mia")
    admin = insert_user(env.factory, "admin@test.com", first_name="Ada")
    organization = api_create_org(env.client, owner)
    org_id = organization["id"]
    add_member(env.client, owner, org_id, email="member@test.com", role="member")
    add_member(env.client, owner, org_id, email="admin@test.com", role="admin")

    # El único owner no puede degradarse a sí mismo.
    demote_owner = env.client.patch(
        f"/api/v1/organizations/{org_id}/members/{owner.id}",
        headers=headers(owner),
        json={"role": "member"},
    )
    assert demote_owner.status_code == 409

    # Un admin no puede tocar el rol de un owner.
    by_admin = env.client.patch(
        f"/api/v1/organizations/{org_id}/members/{owner.id}",
        headers=headers(admin),
        json={"role": "member"},
    )
    assert by_admin.status_code == 403

    # El owner sí promueve a un member a admin.
    promote = env.client.patch(
        f"/api/v1/organizations/{org_id}/members/{member.id}",
        headers=headers(owner),
        json={"role": "admin"},
    )
    assert promote.status_code == 200
    assert promote.json()["role"] == "admin"

    # Al existir un segundo owner (promovido ahora), el primero ya puede degradarse.
    second_owner = env.client.patch(
        f"/api/v1/organizations/{org_id}/members/{member.id}",
        headers=headers(owner),
        json={"role": "owner"},
    )
    assert second_owner.status_code == 200

    demote_first = env.client.patch(
        f"/api/v1/organizations/{org_id}/members/{owner.id}",
        headers=headers(owner),
        json={"role": "member"},
    )
    assert demote_first.status_code == 200
    assert demote_first.json()["role"] == "member"


def test_remove_member_and_last_owner_protection(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")
    member = insert_user(env.factory, "member@test.com", first_name="Mia")
    admin = insert_user(env.factory, "admin@test.com", first_name="Ada")
    organization = api_create_org(env.client, owner)
    org_id = organization["id"]
    add_member(env.client, owner, org_id, email="member@test.com", role="member")
    add_member(env.client, owner, org_id, email="admin@test.com", role="admin")

    # El último propietario no puede ser eliminado (ni por sí mismo).
    remove_owner = env.client.delete(
        f"/api/v1/organizations/{org_id}/members/{owner.id}",
        headers=headers(owner),
    )
    assert remove_owner.status_code == 409

    # Un admin sí puede remover a un member.
    by_admin = env.client.delete(
        f"/api/v1/organizations/{org_id}/members/{member.id}",
        headers=headers(admin),
    )
    assert by_admin.status_code == 204

    # El removido ya no accede a la organización.
    after = env.client.get(
        f"/api/v1/organizations/{org_id}", headers=headers(member)
    )
    assert after.status_code == 403


def test_list_members_requires_membership(env) -> None:
    owner = insert_user(env.factory, "owner@test.com")
    outsider = insert_user(env.factory, "outsider@test.com", first_name="Otto")
    organization = api_create_org(env.client, owner)

    response = env.client.get(
        f"/api/v1/organizations/{organization['id']}/members",
        headers=headers(outsider),
    )

    assert response.status_code == 403


def test_membership_integrity_constraints(env) -> None:
    user = insert_user(env.factory, "db@test.com")
    db = env.factory()
    try:
        organization = Organization(name="DB Org", slug="db-org")
        db.add(organization)
        db.flush()

        db.add(
            Membership(
                organization_id=organization.id,
                user_id=user.id,
                role="superuser",
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()

        db.add(
            Membership(
                organization_id=organization.id, user_id=user.id, role="member"
            )
        )
        db.flush()
        db.add(
            Membership(
                organization_id=organization.id, user_id=user.id, role="admin"
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
        db.rollback()
    finally:
        db.close()


def test_user_email_lowercase_check_constraint(env) -> None:
    db = env.factory()
    try:
        db.add(
            User(
                first_name="Upper",
                last_name="Case",
                email="UPPER@test.com",
                password_hash="x",
            )
        )
        with pytest.raises(IntegrityError):
            db.flush()
    finally:
        db.rollback()
        db.close()


def test_openapi_documents_users_and_organizations(env) -> None:
    response = env.client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    for path in (
        "/api/v1/auth/login",
        "/api/v1/quotes",
        "/api/v1/public/quotes/{token}",
        "/api/v1/webhooks/pey",
        "/api/v1/users",
        "/api/v1/users/me",
        "/api/v1/users/{user_id}",
        "/api/v1/organizations",
        "/api/v1/organizations/{organization_id}",
        "/api/v1/organizations/{organization_id}/members",
        "/api/v1/organizations/{organization_id}/members/{user_id}",
    ):
        assert path in paths, path


def test_quote_is_private_until_shared_and_customer_can_approve(env) -> None:
    owner = insert_user(env.factory, "quote-owner@test.com")
    outsider = insert_user(env.factory, "quote-outsider@test.com")
    quote = api_create_quote(env.client, owner)

    assert quote["status"] == "draft"
    assert quote["amount_paid"] == "0.00"
    assert env.client.get(
        f"/api/v1/quotes/{quote['id']}", headers=headers(outsider)
    ).status_code == 404
    assert env.client.get(
        f"/api/v1/quotes/{quote['id']}"
    ).status_code == 401

    shared = env.client.post(
        f"/api/v1/quotes/{quote['id']}/share", headers=headers(owner)
    )
    assert shared.status_code == 200
    share_token = shared.json()["share_token"]
    public_url = f"/api/v1/public/quotes/{share_token}"
    public_quote = env.client.get(public_url)
    assert public_quote.status_code == 200
    assert public_quote.json()["status"] == "sent"
    assert "owner_id" not in public_quote.json()
    assert env.client.patch(
        f"/api/v1/quotes/{quote['id']}",
        headers=headers(owner),
        json={"customer_name": "Otro cliente"},
    ).status_code == 409

    accepted = env.client.post(f"{public_url}/accept")
    assert accepted.status_code == 200
    assert accepted.json()["status"] == "approved"
    assert accepted.json()["payment_qr"] is None

    db = env.factory()
    try:
        stored = db.get(Quote, uuid.UUID(quote["id"]))
        assert stored is not None
        assert stored.share_token_hash != share_token
        assert stored.share_token_hash is not None
    finally:
        db.close()


def test_public_quote_qr_uses_pey_and_reuses_active_request(env, monkeypatch) -> None:
    owner = insert_user(env.factory, "qr-owner@test.com")
    quote = api_create_quote(env.client, owner)
    token = env.client.post(
        f"/api/v1/quotes/{quote['id']}/share", headers=headers(owner)
    ).json()["share_token"]
    public_url = f"/api/v1/public/quotes/{token}"
    env.client.post(f"{public_url}/accept")
    calls = []

    def create_qr(*, amount, concept, num_ref):
        calls.append((amount, concept, num_ref))
        return PeyQr(id="pey-qr-123", qr_string='{"IDC":"pey-qr-123"}')

    monkeypatch.setattr("app.services.quote_service.pey_client.create_codi_qr", create_qr)

    first = env.client.post(f"{public_url}/payment-qr")
    second = env.client.post(f"{public_url}/payment-qr")

    assert first.status_code == 200, first.text
    assert first.json()["payment_qr"]["amount"] == "4500.00"
    assert first.json()["payment_qr"]["image_data"].startswith("data:image/png;base64,")
    assert second.json()["payment_qr"] == first.json()["payment_qr"]
    assert len(calls) == 1
    assert calls[0][1] == "Anticipo Clínica Sol"
    assert calls[0][2].isdigit() and len(calls[0][2]) <= 7


def test_signed_payment_webhook_is_idempotent_and_starts_project(env, monkeypatch) -> None:
    owner = insert_user(env.factory, "payment-owner@test.com")
    quote = api_create_quote(env.client, owner)
    token = env.client.post(
        f"/api/v1/quotes/{quote['id']}/share", headers=headers(owner)
    ).json()["share_token"]
    public_url = f"/api/v1/public/quotes/{token}"
    env.client.post(f"{public_url}/accept")
    monkeypatch.setattr(
        "app.services.quote_service.pey_client.create_codi_qr",
        lambda **_: PeyQr(id="pey-qr-paid", qr_string="QR payload"),
    )
    assert env.client.post(f"{public_url}/payment-qr").status_code == 200

    secret = b"private-test-webhook-secret"
    monkeypatch.setenv(
        "PEY_WEBHOOK_SECRET",
        "whsec_" + base64.b64encode(secret).decode("ascii"),
    )
    get_settings.cache_clear()
    event = {
        "type": "codi.qr.payment_received",
        "amount": 3000,
        "codiQrId": "pey-qr-paid",
        "transactionId": "pey-transaction-partial",
        "datePaid": int(time.time()),
        "apiKeyId": "pey-api-key",
        "concept": "Anticipo Clínica Sol",
    }
    body = json.dumps(event, separators=(",", ":")).encode("utf-8")
    headers_signed = signed_webhook_headers(secret, "webhook-event-001", body)

    bad_signature = env.client.post(
        "/api/v1/webhooks/pey",
        content=body,
        headers={**headers_signed, "webhook-signature": "v1,invalid"},
    )
    assert bad_signature.status_code == 401

    partial_payment = env.client.post(
        "/api/v1/webhooks/pey",
        content=body,
        headers=headers_signed,
    )
    still_waiting = env.client.get("/api/v1/quotes", headers=headers(owner)).json()[0]
    assert partial_payment.status_code == 200
    assert still_waiting["status"] == "approved"
    assert still_waiting["amount_paid"] == "3000.00"

    completed_event = {**event, "amount": 1500, "transactionId": "pey-transaction-001"}
    completed_body = json.dumps(completed_event, separators=(",", ":")).encode("utf-8")
    completed_headers = signed_webhook_headers(secret, "webhook-event-002", completed_body)
    delivered = env.client.post(
        "/api/v1/webhooks/pey", content=completed_body, headers=completed_headers
    )
    duplicate_delivery = env.client.post(
        "/api/v1/webhooks/pey", content=completed_body, headers=completed_headers
    )
    new_delivery_same_payment = env.client.post(
        "/api/v1/webhooks/pey",
        content=completed_body,
        headers=signed_webhook_headers(secret, "webhook-event-003", completed_body),
    )
    assert delivered.status_code == 200
    assert delivered.json()["processed"] is True
    assert duplicate_delivery.json()["processed"] is False
    assert new_delivery_same_payment.json()["processed"] is False

    db = env.factory()
    try:
        stored = db.get(Quote, uuid.UUID(quote["id"]))
        assert stored is not None
        project_started_at = stored.project_started_at
    finally:
        db.close()

    overpayment_event = {
        **completed_event,
        "amount": 4500,
        "transactionId": "pey-transaction-extra",
    }
    overpayment_body = json.dumps(overpayment_event, separators=(",", ":")).encode("utf-8")
    overpayment = env.client.post(
        "/api/v1/webhooks/pey",
        content=overpayment_body,
        headers=signed_webhook_headers(secret, "webhook-event-004", overpayment_body),
    )
    assert overpayment.status_code == 200

    db = env.factory()
    try:
        stored = db.get(Quote, uuid.UUID(quote["id"]))
        assert stored is not None
        assert stored.status == "paid"
        assert stored.project_started_at == project_started_at
        assert db.query(QuotePayment).count() == 3
    finally:
        db.close()

    get_settings.cache_clear()


def test_unconfigured_payment_gateway_does_not_fake_a_qr(env) -> None:
    owner = insert_user(env.factory, "unconfigured-owner@test.com")
    quote = api_create_quote(env.client, owner)
    token = env.client.post(
        f"/api/v1/quotes/{quote['id']}/share", headers=headers(owner)
    ).json()["share_token"]
    public_url = f"/api/v1/public/quotes/{token}"
    env.client.post(f"{public_url}/accept")

    response = env.client.post(f"{public_url}/payment-qr")

    assert response.status_code == 503
    assert "PEY_API_KEY" in response.json()["detail"]


def test_login_returns_bearer_token_and_updates_last_login(env) -> None:
    api_create_user(env.client, "login@test.com")

    failed = env.client.post(
        "/api/v1/auth/login",
        json={"email": "login@test.com", "password": "incorrecta"},
    )
    assert failed.status_code == 401
    assert failed.json()["detail"] == "Correo electrónico o contraseña incorrectos."

    response = env.client.post(
        "/api/v1/auth/login",
        json={"email": " LOGIN@Test.com ", "password": "secreto123"},
    )

    assert response.status_code == 200
    session = response.json()
    assert session["token_type"] == "bearer"
    assert session["expires_in"] > 0
    assert session["user"]["email"] == "login@test.com"
    assert session["user"]["last_login_at"] is not None
    assert "password_hash" not in session["user"]

    profile = env.client.get(
        "/api/v1/users/me",
        headers={"Authorization": f"Bearer {session['access_token']}"},
    )
    assert profile.status_code == 200
    assert profile.json()["id"] == session["user"]["id"]


def test_inactive_user_cannot_log_in(env) -> None:
    created = api_create_user(env.client, "inactive@test.com")
    db = env.factory()
    try:
        user = db.get(User, uuid.UUID(created["id"]))
        assert user is not None
        user.is_active = False
        db.commit()
    finally:
        db.close()

    response = env.client.post(
        "/api/v1/auth/login",
        json={"email": "inactive@test.com", "password": "secreto123"},
    )

    assert response.status_code == 401
    assert response.json()["detail"] == "Correo electrónico o contraseña incorrectos."
    db = env.factory()
    try:
        user = db.get(User, uuid.UUID(created["id"]))
        assert user is not None
        assert user.last_login_at is None
    finally:
        db.close()
