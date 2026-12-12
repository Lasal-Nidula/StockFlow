"""Authentication dependencies and request-scoped unit of work."""

import secrets
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.core.exceptions import ForbiddenError, UnauthorizedError
from app.db.session import get_db_session
from app.modules.auth.context import AuthContext
from app.modules.auth.enums import MembershipStatus, TenantStatus, UserStatus
from app.modules.auth.repositories import (
    MembershipRepository,
    SessionRepository,
    TenantRepository,
)
from app.modules.auth.rls import apply_rls_context
from app.modules.auth.security import hash_token

CSRF_HEADER = "X-CSRF-Token"


@dataclass(slots=True)
class UnitOfWork:
    """One request-scoped database transaction with resolved identity."""

    session: AsyncSession
    auth: AuthContext | None


async def get_auth_context_optional(
    request: Request,
    session: Annotated[AsyncSession, Depends(get_db_session)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> AuthContext | None:
    """Resolve the session cookie into verified identity and tenant scope."""
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        return None

    sessions = SessionRepository(session)
    row = await sessions.get_by_token_hash(hash_token(token))
    if row is None:
        return None

    auth_session, user = row
    now = datetime.now(UTC)

    if auth_session.revoked_at is not None or auth_session.expires_at <= now:
        return None
    if user.status != UserStatus.ACTIVE.value or user.deleted_at is not None:
        return None

    idle_deadline = auth_session.last_seen_at + timedelta(minutes=settings.session_idle_minutes)
    if idle_deadline <= now:
        await sessions.revoke(auth_session, reason="idle_timeout", now=now)
        await session.commit()
        return None

    await apply_rls_context(session, tenant_id=None, user_id=user.id)

    tenant = None
    membership = None
    if auth_session.active_tenant_id is not None:
        memberships = MembershipRepository(session)
        membership = await memberships.get(auth_session.active_tenant_id, user.id)
        if membership is not None and membership.status == MembershipStatus.ACTIVE.value:
            tenant = await TenantRepository(session).get_by_id(membership.tenant_id)
            if tenant is None or tenant.status != TenantStatus.ACTIVE.value or tenant.deleted_at:
                tenant = None
                membership = None
                await sessions.set_active_tenant(auth_session, None)
        else:
            membership = None
            await sessions.set_active_tenant(auth_session, None)

    if tenant is not None:
        await apply_rls_context(session, tenant_id=tenant.id, user_id=user.id)

    if now - auth_session.last_seen_at >= timedelta(minutes=5):
        await sessions.touch(auth_session, now=now)

    return AuthContext(
        auth_session=auth_session,
        user=user,
        tenant=tenant,
        membership=membership,
        csrf_token=request.cookies.get(settings.csrf_cookie_name) or "",
    )


async def get_unit_of_work(
    session: Annotated[AsyncSession, Depends(get_db_session)],
    auth: Annotated[AuthContext | None, Depends(get_auth_context_optional)],
) -> AsyncIterator[UnitOfWork]:
    """Open the request transaction and commit or roll back exactly once."""
    unit = UnitOfWork(session=session, auth=auth)
    try:
        yield unit
    except Exception:
        await session.rollback()
        raise
    else:
        await session.commit()


UnitOfWorkDep = Annotated[
    UnitOfWork,
    Depends(get_unit_of_work, scope="function"),
]


async def require_auth(unit: UnitOfWorkDep) -> AuthContext:
    """Require a valid session."""
    if unit.auth is None:
        raise UnauthorizedError("Your session is missing or has expired.", code="session_expired")
    return unit.auth


CurrentAuth = Annotated[AuthContext, Depends(require_auth)]


async def require_tenant(auth: CurrentAuth) -> AuthContext:
    """Require an active tenant selected on the session."""
    if auth.tenant is None or auth.membership is None:
        raise ForbiddenError(
            "Select an active tenant before using this endpoint.",
            code="tenant_required",
        )
    return auth


TenantAuth = Annotated[AuthContext, Depends(require_tenant)]


async def require_csrf(
    request: Request,
    auth: CurrentAuth,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Validate the double-submit CSRF token on state-changing requests."""
    header = request.headers.get(CSRF_HEADER, "")
    cookie = request.cookies.get(settings.csrf_cookie_name, "")
    if not header or not cookie or not secrets.compare_digest(header, cookie):
        raise ForbiddenError(
            "The CSRF token is missing or invalid.",
            code="csrf_failed",
        )


async def enforce_origin(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings)],
) -> None:
    """Reject browser requests from origins outside the explicit allowlist."""
    origin = request.headers.get("origin")
    if origin is None:
        return
    allowed = {item.rstrip("/") for item in settings.cors_origins_list}
    allowed.add(settings.app_public_url.rstrip("/"))
    if origin.rstrip("/") not in allowed:
        raise ForbiddenError("Request origin is not allowed.", code="origin_not_allowed")


def ensure_tenant_match(auth: AuthContext, tenant_id: UUID) -> None:
    """Require the path tenant to equal the session's active tenant."""
    if auth.tenant is None or auth.tenant.id != tenant_id:
        raise ForbiddenError(
            "The requested tenant is not your active tenant.",
            code="tenant_mismatch",
        )
