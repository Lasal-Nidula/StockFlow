"""Product management tests for Phase 5."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.main import app

APP_URL = None  # Database tests require URLs
OWNER_URL = None

pytestmark = pytest.mark.skipif(
    not APP_URL or not OWNER_URL,
    reason="Set TEST_DATABASE_URL and TEST_OWNER_DATABASE_URL to run database tests.",
)


def _register(client: TestClient, email: str, tenant_name: str) -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "a-long-test-password",
            "display_name": "Test Owner",
            "tenant_name": tenant_name,
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _csrf(body: dict) -> dict:
    return {"X-CSRF-Token": str(body["csrf_token"])}


def _add_membership(tenant_id: str, user_id: str, role: str, engine) -> None:
    engine.execute(
        text(
            """
            INSERT INTO membership (id, tenant_id, user_id, role, status, joined_at)
            VALUES (:id, :tenant_id, :user_id, :role, 'active', now())
            """
        ),
        {
            "id": "00000000-0000-0000-0000-000000000001",
            "tenant_id": engine,
            "user_id": user_id,
            "role": role,
        },
    )


@pytest.fixture(autouse=True)
def clean_identity_tables() -> Iterator[None]:
    engine = create_async_engine(OWNER_URL, pool_pre_ping=True) if OWNER_URL else None
    if engine:
        with engine.begin() as conn:
            conn.execute(text("""
                TRUNCATE TABLE
                  product_variant,
                  product,
                  category,
                  audit_event,
                  auth_session,
                  account_token,
                  invitation,
                  membership,
                  tenant,
                  app_user,
                  auth_rate_limit
                RESTART IDENTITY CASCADE
            """))
    yield
    if engine:
        with engine.begin() as conn:
            conn.execute(text("""
                TRUNCATE TABLE
                  product_variant,
                  product,
                  category,
                  audit_event,
                  auth_session,
                  account_token,
                  invitation,
                  membership,
                  tenant,
                  app_user,
                  auth_rate_limit
                RESTART IDENTITY CASCADE
            """))
