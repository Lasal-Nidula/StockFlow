"""PostgreSQL row-level security integration tests.

These tests need a migrated database and a non-owner runtime role. They are
skipped unless both URLs are provided:

    TEST_DATABASE_URL         application role (RLS enforced)
    TEST_OWNER_DATABASE_URL   migration owner (RLS bypassed, used for cleanup)
"""

import os
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.core.config import get_settings
from app.db.session import AsyncSessionFactory
from app.modules.auth.auth_services import AuthService, IssuedSession
from app.modules.auth.models import Membership
from app.modules.auth.rls import apply_rls_context
from app.modules.auth.schemas import RegisterRequest

APP_URL = os.getenv("TEST_DATABASE_URL")
OWNER_URL = os.getenv("TEST_OWNER_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not APP_URL or not OWNER_URL,
    reason="Set TEST_DATABASE_URL and TEST_OWNER_DATABASE_URL to run database tests.",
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


@pytest.fixture
async def clean_identity_tables() -> AsyncIterator[None]:
    """Reset identity data through the owner connection."""
    assert OWNER_URL is not None
    engine = create_async_engine(OWNER_URL, pool_pre_ping=True)
    async with engine.begin() as connection:
        await connection.execute(_TRUNCATE)

    yield

    async with engine.begin() as connection:
        await connection.execute(_TRUNCATE)
    await engine.dispose()


async def _register(
    session: AsyncSession,
    email: str,
    tenant_name: str,
) -> IssuedSession:
    settings = get_settings()
    service = AuthService(session, settings)
    issued = await service.register(
        RegisterRequest(
            email=email,
            password="a-long-test-password",
            display_name="Test Owner",
            tenant_name=tenant_name,
        ),
        ip_address="127.0.0.1",
        user_agent="pytest",
    )
    await session.commit()
    return issued


async def test_runtime_role_does_not_bypass_rls(clean_identity_tables: None) -> None:
    async with AsyncSessionFactory() as session:
        result = await session.execute(
            text("SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname = current_user")
        )
        is_superuser, bypasses_rls = result.one()

    assert is_superuser is False
    assert bypasses_rls is False


async def test_membership_rows_are_hidden_from_other_tenants(
    clean_identity_tables: None,
) -> None:
    async with AsyncSessionFactory() as session:
        first = await _register(session, "first@example.com", "First Tenant")
        second = await _register(session, "second@example.com", "Second Tenant")

    async with AsyncSessionFactory() as session:
        await apply_rls_context(
            session,
            tenant_id=first.context.tenant_id,
            user_id=first.context.user.id,
        )
        visible = (await session.execute(select(Membership))).scalars().all()

    assert {row.tenant_id for row in visible} == {first.context.tenant_id}

    async with AsyncSessionFactory() as session:
        await apply_rls_context(
            session,
            tenant_id=second.context.tenant_id,
            user_id=second.context.user.id,
        )
        visible = (await session.execute(select(Membership))).scalars().all()

    assert {row.tenant_id for row in visible} == {second.context.tenant_id}


async def test_user_can_discover_own_memberships_without_tenant_context(
    clean_identity_tables: None,
) -> None:
    async with AsyncSessionFactory() as session:
        first = await _register(session, "first@example.com", "First Tenant")
        await _register(session, "second@example.com", "Second Tenant")

    async with AsyncSessionFactory() as session:
        await apply_rls_context(
            session,
            tenant_id=None,
            user_id=first.context.user.id,
        )
        visible = (await session.execute(select(Membership))).scalars().all()

    assert {row.tenant_id for row in visible} == {first.context.tenant_id}
    assert {row.user_id for row in visible} == {first.context.user.id}


async def test_cross_tenant_membership_insert_is_rejected(
    clean_identity_tables: None,
) -> None:
    async with AsyncSessionFactory() as session:
        first = await _register(session, "first@example.com", "First Tenant")
        second = await _register(session, "second@example.com", "Second Tenant")

    async with AsyncSessionFactory() as session:
        await apply_rls_context(
            session,
            tenant_id=first.context.tenant_id,
            user_id=first.context.user.id,
        )
        session.add(
            Membership(
                tenant_id=second.context.tenant_id,
                user_id=first.context.user.id,
                role="viewer",
                status="active",
            )
        )

        with pytest.raises(DBAPIError):
            await session.flush()

        await session.rollback()
