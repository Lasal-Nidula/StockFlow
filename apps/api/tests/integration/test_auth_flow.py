"""Database-backed browser session flow tests.

Skipped unless a migrated database and owner connection are available. The flow
exercises cookie issuance, the function-scoped unit of work commit, CSRF
validation, and session revocation through the public API.
"""

import asyncio
import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.main import app

OWNER_URL = os.getenv("TEST_OWNER_DATABASE_URL")
APP_URL = os.getenv("TEST_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not OWNER_URL or not APP_URL,
    reason="Set TEST_DATABASE_URL and TEST_OWNER_DATABASE_URL to run database-backed flow tests.",
)

_TRUNCATE = text(
    """
    TRUNCATE TABLE
      audit_event,
      auth_session,
      account_token,
      invitation,
      membership,
      tenant,
      app_user,
      auth_rate_limit
    RESTART IDENTITY CASCADE
    """
)


async def _truncate() -> None:
    assert OWNER_URL is not None
    engine = create_async_engine(OWNER_URL, pool_pre_ping=True)
    async with engine.begin() as connection:
        await connection.execute(_TRUNCATE)
    await engine.dispose()


@pytest.fixture
def clean_identity_tables() -> Iterator[None]:
    asyncio.run(_truncate())
    yield
    asyncio.run(_truncate())


def test_register_session_and_logout_flow(clean_identity_tables: None) -> None:
    with TestClient(app) as client:
        register = client.post(
            "/api/v1/auth/register",
            json={
                "email": "owner@example.com",
                "password": "a-long-test-password",
                "display_name": "Test Owner",
                "tenant_name": "First Tenant",
            },
        )

        assert register.status_code == 201
        body = register.json()
        assert body["user"]["email"] == "owner@example.com"
        assert body["active_tenant"]["name"] == "First Tenant"
        assert body["memberships"][0]["role"] == "owner"

        session_cookie = client.cookies.get("stockflow_session")
        csrf_cookie = client.cookies.get("stockflow_csrf")
        assert session_cookie
        assert csrf_cookie
        assert body["csrf_token"] == csrf_cookie

        session = client.get("/api/v1/auth/session")
        assert session.status_code == 200
        assert session.json()["user"]["email"] == "owner@example.com"

        logout = client.post(
            "/api/v1/auth/logout",
            headers={"X-CSRF-Token": csrf_cookie},
        )
        assert logout.status_code == 204

        after_logout = client.get("/api/v1/auth/session")
        assert after_logout.status_code == 401
        assert after_logout.json()["error"]["code"] == "session_expired"
