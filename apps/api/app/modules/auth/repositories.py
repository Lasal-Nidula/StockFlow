"""Persistence access for identity and tenancy aggregates.

Repositories never commit; the unit of work owns transaction boundaries.
"""

from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import delete, func, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.enums import AccountTokenPurpose, MembershipStatus
from app.modules.auth.models import (
    AccountToken,
    AppUser,
    AuditEvent,
    AuthRateLimit,
    AuthSession,
    Invitation,
    Membership,
    Tenant,
)


class UserRepository:
    """Global user identity access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, user_id: UUID) -> AppUser | None:
        return await self._session.get(AppUser, user_id)

    async def get_by_email(self, email: str) -> AppUser | None:
        result = await self._session.execute(select(AppUser).where(AppUser.email == email))
        return result.scalar_one_or_none()

    async def add(self, user: AppUser) -> AppUser:
        self._session.add(user)
        await self._session.flush()
        return user


class TenantRepository:
    """Tenant organization access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get_by_id(self, tenant_id: UUID) -> Tenant | None:
        return await self._session.get(Tenant, tenant_id)

    async def slug_exists(self, slug: str) -> bool:
        result = await self._session.execute(
            select(func.count()).select_from(Tenant).where(Tenant.slug == slug)
        )
        return bool(result.scalar_one())

    async def add(self, tenant: Tenant) -> Tenant:
        self._session.add(tenant)
        await self._session.flush()
        return tenant


class MembershipRepository:
    """Tenant membership queries and mutations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID, user_id: UUID) -> Membership | None:
        result = await self._session.execute(
            select(Membership).where(
                Membership.tenant_id == tenant_id,
                Membership.user_id == user_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_by_id(self, membership_id: UUID) -> Membership | None:
        return await self._session.get(Membership, membership_id)

    async def list_for_user(self, user_id: UUID) -> list[tuple[Membership, Tenant]]:
        rows = await self._session.execute(
            select(Membership, Tenant)
            .join(Tenant, Tenant.id == Membership.tenant_id)
            .where(Membership.user_id == user_id)
            .order_by(Tenant.name)
        )
        return [(membership, tenant) for membership, tenant in rows.all()]

    async def list_for_tenant(
        self, tenant_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[tuple[Membership, AppUser]], int]:
        rows = await self._session.execute(
            select(Membership, AppUser)
            .join(AppUser, AppUser.id == Membership.user_id)
            .where(Membership.tenant_id == tenant_id)
            .order_by(AppUser.display_name)
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(Membership).where(Membership.tenant_id == tenant_id)
        )
        return [(membership, user) for membership, user in rows.all()], int(total.scalar_one())

    async def count_active_owners(self, tenant_id: UUID, *, exclude: UUID | None = None) -> int:
        statement = (
            select(func.count())
            .select_from(Membership)
            .where(
                Membership.tenant_id == tenant_id,
                Membership.role == "owner",
                Membership.status == MembershipStatus.ACTIVE.value,
            )
        )
        if exclude is not None:
            statement = statement.where(Membership.id != exclude)
        result = await self._session.execute(statement)
        return int(result.scalar_one())

    async def add(self, membership: Membership) -> Membership:
        self._session.add(membership)
        await self._session.flush()
        return membership

    async def delete(self, membership: Membership) -> None:
        await self._session.delete(membership)
        await self._session.flush()


class InvitationRepository:
    """Pending and accepted tenant invitations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, invitation: Invitation) -> Invitation:
        self._session.add(invitation)
        await self._session.flush()
        return invitation

    async def get_by_token_hash(self, token_hash: str) -> Invitation | None:
        result = await self._session.execute(
            select(Invitation).where(Invitation.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def get_pending(self, tenant_id: UUID, email: str) -> Invitation | None:
        result = await self._session.execute(
            select(Invitation).where(
                Invitation.tenant_id == tenant_id,
                Invitation.email == email,
                Invitation.accepted_at.is_(None),
                Invitation.revoked_at.is_(None),
            )
        )
        return result.scalar_one_or_none()


class SessionRepository:
    """Server-side session persistence."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, auth_session: AuthSession) -> AuthSession:
        self._session.add(auth_session)
        await self._session.flush()
        return auth_session

    async def get_by_token_hash(self, token_hash: str) -> tuple[AuthSession, AppUser] | None:
        result = await self._session.execute(
            select(AuthSession, AppUser)
            .join(AppUser, AppUser.id == AuthSession.user_id)
            .where(AuthSession.token_hash == token_hash)
        )
        row = result.one_or_none()
        return (row[0], row[1]) if row is not None else None

    async def touch(self, auth_session: AuthSession, *, now: datetime) -> None:
        auth_session.last_seen_at = now
        await self._session.flush()

    async def set_active_tenant(self, auth_session: AuthSession, tenant_id: UUID | None) -> None:
        auth_session.active_tenant_id = tenant_id
        await self._session.flush()

    async def revoke(
        self,
        auth_session: AuthSession,
        *,
        reason: str,
        now: datetime | None = None,
    ) -> None:
        auth_session.revoked_at = now or datetime.now(UTC)
        auth_session.revoke_reason = reason
        await self._session.flush()

    async def revoke_all_for_user(
        self,
        user_id: UUID,
        *,
        reason: str,
        except_session_id: UUID | None = None,
    ) -> None:
        statement = (
            update(AuthSession)
            .where(
                AuthSession.user_id == user_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC), revoke_reason=reason)
        )
        if except_session_id is not None:
            statement = statement.where(AuthSession.id != except_session_id)
        await self._session.execute(statement)

    async def revoke_for_user_tenant(self, user_id: UUID, tenant_id: UUID, *, reason: str) -> None:
        await self._session.execute(
            update(AuthSession)
            .where(
                AuthSession.user_id == user_id,
                AuthSession.active_tenant_id == tenant_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC), revoke_reason=reason)
        )

    async def revoke_for_tenant(self, tenant_id: UUID, *, reason: str) -> None:
        await self._session.execute(
            update(AuthSession)
            .where(
                AuthSession.active_tenant_id == tenant_id,
                AuthSession.revoked_at.is_(None),
            )
            .values(revoked_at=datetime.now(UTC), revoke_reason=reason)
        )


class AccountTokenRepository:
    """Hashed single-use verification and reset tokens."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, token: AccountToken) -> AccountToken:
        self._session.add(token)
        await self._session.flush()
        return token

    async def get_by_token_hash(self, token_hash: str) -> AccountToken | None:
        result = await self._session.execute(
            select(AccountToken).where(AccountToken.token_hash == token_hash)
        )
        return result.scalar_one_or_none()

    async def invalidate_pending(self, user_id: UUID, purpose: AccountTokenPurpose) -> None:
        await self._session.execute(
            update(AccountToken)
            .where(
                AccountToken.user_id == user_id,
                AccountToken.purpose == purpose.value,
                AccountToken.used_at.is_(None),
            )
            .values(used_at=datetime.now(UTC))
        )


class AuditRepository:
    """Append-only audit event reads and writes."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def add(self, event: AuditEvent) -> AuditEvent:
        self._session.add(event)
        await self._session.flush()
        return event

    async def list_for_tenant(
        self, tenant_id: UUID, *, offset: int, limit: int
    ) -> tuple[list[AuditEvent], int]:
        rows = await self._session.execute(
            select(AuditEvent)
            .where(AuditEvent.tenant_id == tenant_id)
            .order_by(AuditEvent.created_at.desc())
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(AuditEvent).where(AuditEvent.tenant_id == tenant_id)
        )
        return list(rows.scalars().all()), int(total.scalar_one())


class RateLimitRepository:
    """Atomic fixed-window counters safe across API instances."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def increment(self, bucket: str, window_start: datetime) -> int:
        statement = (
            pg_insert(AuthRateLimit)
            .values(bucket=bucket, window_start=window_start, count=1)
            .on_conflict_do_update(
                index_elements=[AuthRateLimit.bucket, AuthRateLimit.window_start],
                set_={"count": AuthRateLimit.count + 1},
            )
            .returning(AuthRateLimit.count)
        )
        result = await self._session.execute(statement)
        return int(result.scalar_one())

    async def clear_expired(self, cutoff: datetime) -> None:
        await self._session.execute(
            delete(AuthRateLimit).where(AuthRateLimit.window_start < cutoff)
        )
