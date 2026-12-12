"""Authentication guard tests that do not require a database."""

import uuid

from fastapi.testclient import TestClient


def test_session_endpoint_requires_authentication(client: TestClient) -> None:
    response = client.get("/api/v1/auth/session")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "session_expired"
    assert response.headers["Cache-Control"] == "no-store"


def test_logout_requires_authentication(client: TestClient) -> None:
    response = client.post("/api/v1/auth/logout")

    assert response.status_code == 401


def test_tenant_endpoint_requires_authentication(client: TestClient) -> None:
    response = client.get(f"/api/v1/tenants/{uuid.uuid4()}/members")

    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"


def test_catalog_endpoint_requires_authentication(client: TestClient) -> None:
    response = client.get(f"/api/v1/tenants/{uuid.uuid4()}/products")

    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "no-store"


def test_login_rejects_untrusted_origin(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "user@example.com", "password": "a-password"},
        headers={"Origin": "https://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "origin_not_allowed"


def test_registration_validates_password_length(client: TestClient) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "user@example.com",
            "password": "short",
            "display_name": "User",
            "tenant_name": "Acme",
        },
    )

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
