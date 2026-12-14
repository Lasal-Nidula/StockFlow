"""Authentication, session, and account recovery use cases."""

import re
import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import AppError, ConflictError, ForbiddenError, UnauthorizedError
from app.modules.auth.permissions import require_permission
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.auth.email import (
    ConsoleEmailSender,
    EmailMessage,
    build_email_sender,
    invitation_message,
    build_email_sender,
    password_reset_message,
    verification_message,
)
from app.modules.auth.enums import (
    AccountTokenPurpose,
    MembershipStatus,
    Role,
    TenantStatus,
    UserStatus,
)
from app.modules.auth.models import AccountToken, AppUser, AuthSession, Invitation, Membership, Tenant
from app.modules.auth.rate_limit import RateLimiter
from app.modules.auth.repositories import (
    AccountTokenRepository,
    InvitationRepository,
    MembershipRepository,
    SessionRepository,
    TenantRepository,
    UserRepository,
)
from app.modules.auth.rls import apply_rls_context
from app.modules.auth.schemas import (
    InvitationAcceptRequest,
    LoginRequest,
    MembershipResponse,
    RegisterRequest,
    SessionResponse,
    TenantResponse,
    UserResponse,
)
from app.modules.auth.security import (
    consume_dummy_verification,
    email_bucket,
    generate_token,
    hash_password,
    hash_token,
    password_needs_rehash,
    verify_password,
)


@dataclass(frozen=True, slots=True)
class IssuedSession:
    """A newly created session plus the raw cookie values to deliver."""

    context: AuthContext
    session_token: str
    csrf_token: str


class AuthService:
    """Identity use cases scoped to one request transaction."""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tenants = TenantRepository(session)
        self._memberships = MembershipRepository(session)
        self._sessions = SessionRepository(session)
        self._tokens = AccountTokenRepository(session)
        self._invitations = InvitationRepository(session)
        self._rate_limiter = RateLimiter(settings)
        self._audit = AuditService()
        self._email = build_email_sender(settings)

    async def register(
        self,
        payload: RegisterRequest,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> IssuedSession:
        if self._settings.registration_mode != "self_serve":
            raise ForbiddenError(
                "Self-serve registration is disabled. Ask an administrator for an invitation.",
                code="registration_closed",
            )

        email = payload.email.lower()
        self._validate_password(payload.password)

        await self._rate_limiter.check(
            f"register:ip:{ip_address or 'unknown'}",
            limit=20,
            window_seconds=60 * 60,
        )

        if await self._users.get_by_email(email) is not None:
            raise ConflictError("An account with this email already exists.", code="email_in_use")

        now = datetime.now(UTC)
        user = AppUser(
            email=email,
            display_name=payload.display_name.strip(),
            password_hash=hash_password(payload.password, self._settings),
            status=UserStatus.ACTIVE.value,
        )
        try:
            await self._users.add(user)
        except IntegrityError as exc:
            await self._session.rollback()
            raise ConflictError(
                "An account with this email already exists.",
                code="email_in_use",
            ) from exc

        slug = await self._unique_slug(payload.tenant_name)
        tenant = Tenant(
            name=payload.tenant_name.strip(),
            slug=slug,
            status=TenantStatus.ACTIVE.value,
        )
        await self._tenants.add(tenant)

        await apply_rls_context(self._session, tenant_id=tenant.id, user_id=user.id)
        membership = Membership(
            tenant_id=tenant.id,
            user_id=user.id,
            role=Role.OWNER.value,
            status=MembershipStatus.ACTIVE.value,
            joined_at=now,
        )
        await self._memberships.add(membership)

        verification_token = await self._issue_account_token(
            user,
            AccountTokenPurpose.EMAIL_VERIFY,
            lifetime=timedelta(hours=24),
        )
        await self._email.send(
            verification_message(
                self._settings,
                recipient=user.email,
                token=verification_token,
            )
        )

        auth_session, raw_token, csrf_token = await self._create_session(
            user,
            tenant_id=tenant.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self._audit.record(
            "auth.register",
            tenant_id=tenant.id,
            actor_user_id=user.id,
            target_type="tenant",
            target_id=tenant.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return IssuedSession(
            context=self._build_context(auth_session, user, tenant, membership, csrf_token),
            session_token=raw_token,
            csrf_token=csrf_token,
        )

    async def login(
        self,
        payload: LoginRequest,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> IssuedSession:
        email = payload.email.lower()
        client_ip = ip_address or "unknown"

        await self._rate_limiter.check(
            f"login:ip:{client_ip}",
            limit=50,
            window_seconds=15 * 60,
        )
        await self._rate_limiter.check(
            f"login:email:{email_bucket(email)}",
            limit=10,
            window_seconds=15 * 60,
        )

        user = await self._users.get_by_email(email)
        if user is None or user.status != UserStatus.ACTIVE.value or user.deleted_at is not None:
            consume_dummy_verification(self._settings)
            await self._audit.record(
                "auth.login.failed",
                actor_user_id=None,
                metadata={"reason": "unknown_or_inactive"},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise UnauthorizedError(
                "Invalid email or password.",
                code="invalid_credentials",
            )

        if user.password_hash is None or not verify_password(
            payload.password, user.password_hash, self._settings
        ):
            await self._audit.record(
                "auth.login.failed",
                actor_user_id=user.id,
                metadata={"reason": "credential_mismatch"},
                ip_address=ip_address,
                user_agent=user_agent,
            )
            raise UnauthorizedError(
                "Invalid email or password.",
                code="invalid_credentials",
            )

        if password_needs_rehash(user.password_hash, self._settings):
            user.password_hash = hash_password(payload.password, self._settings)

        await apply_rls_context(self._session, tenant_id=None, user_id=user.id)
        memberships = await self._memberships.list_for_user(user.id)
        active = [
            (membership, tenant)
            for membership, tenant in memberships
            if membership.status == MembershipStatus.ACTIVE.value
            and tenant.status == TenantStatus.ACTIVE.value
            and tenant.deleted_at is None
        ]
        active_tenant = active[0] if active else None

        auth_session, raw_token, csrf_token = await self._create_session(
            user,
            tenant_id=active_tenant[1].id if active_tenant else None,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self._audit.record(
            "auth.login.succeeded",
            tenant_id=active_tenant[1].id if active_tenant else None,
            actor_user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return IssuedSession(
            context=self._build_context(
                auth_session,
                user,
                active_tenant[1] if active_tenant else None,
                active_tenant[0] if active_tenant else None,
                csrf_token,
            ),
            session_token=raw_token,
            csrf_token=csrf_token,
        )

    async def logout(
        self,
        auth: AuthContext,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        await self._sessions.revoke(auth.auth_session, reason="logout")
        await self._audit.record(
            "auth.logout",
            tenant_id=auth.tenant_id,
            actor_user_id=auth.user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def session_view(self, auth: AuthContext) -> SessionResponse:
        memberships = await self._memberships.list_for_user(auth.user.id)
        return SessionResponse(
            user=UserResponse.model_validate(auth.user),
            active_tenant=(
                TenantResponse.model_validate(auth.tenant) if auth.tenant is not None else None
            ),
            memberships=[
                MembershipResponse(
                    tenant=TenantResponse.model_validate(tenant),
                    role=Role(membership.role),
                    status=MembershipStatus(membership.status),
                )
                for membership, tenant in memberships
            ],
            csrf_token=auth.csrf_token or None,
        )

    async def switch_tenant(
        self,
        auth: AuthContext,
        tenant_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> SessionResponse:
        membership = await self._memberships.get(tenant_id, auth.user.id)
        if membership is None or membership.status != MembershipStatus.ACTIVE.value:
            raise ForbiddenError(
                "You are not a member of that tenant.",
                code="tenant_access_revoked",
            )

        tenant = await self._tenants.get_by_id(membership.tenant_id)
        if tenant is None or tenant.status != TenantStatus.ACTIVE.value or tenant.deleted_at:
            raise ForbiddenError("That tenant is not available.", code="tenant_access_revoked")

        await self._sessions.set_active_tenant(auth.auth_session, tenant.id)
        await self._audit.record(
            "session.tenant_switched",
            tenant_id=tenant.id,
            actor_user_id=auth.user.id,
            target_type="tenant",
            target_id=tenant.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        updated = AuthContext(
            auth_session=auth.auth_session,
            user=auth.user,
            tenant=tenant,
            membership=membership,
            csrf_token=auth.csrf_token,
        )
        return await self.session_view(updated)

    async def change_password(
        self,
        auth: AuthContext,
        *,
        current_password: str,
        new_password: str,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        if auth.user.password_hash is None or not verify_password(
            current_password, auth.user.password_hash, self._settings
        ):
            raise UnauthorizedError(
                "The current password is incorrect.",
                code="invalid_credentials",
            )

        self._validate_password(new_password)
        auth.user.password_hash = hash_password(new_password, self._settings)
        await self._sessions.revoke_all_for_user(
            auth.user.id,
            reason="password_changed",
            except_session_id=auth.auth_session.id,
        )
        await self._audit.record(
            "auth.password.changed",
            tenant_id=auth.tenant_id,
            actor_user_id=auth.user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def forgot_password(
        self,
        email: str,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        normalized = email.lower()
        await self._rate_limiter.check(
            f"reset:ip:{ip_address or 'unknown'}",
            limit=20,
            window_seconds=60 * 60,
        )
        await self._rate_limiter.check(
            f"reset:email:{email_bucket(normalized)}",
            limit=5,
            window_seconds=60 * 60,
        )

        user = await self._users.get_by_email(normalized)
        if user is None or user.status != UserStatus.ACTIVE.value or user.deleted_at is not None:
            return

        token = await self._issue_account_token(
            user,
            AccountTokenPurpose.PASSWORD_RESET,
            lifetime=timedelta(minutes=30),
        )
        await self._email.send(
            password_reset_message(self._settings, recipient=user.email, token=token)
        )
        await self._audit.record(
            "auth.password.reset_requested",
            actor_user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def reset_password(
        self,
        token: str,
        new_password: str,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        await self._rate_limiter.check(
            f"reset:complete:ip:{ip_address or 'unknown'}",
            limit=20,
            window_seconds=60 * 60,
        )
        self._validate_password(new_password)

        record, user = await self._consume_token(token, AccountTokenPurpose.PASSWORD_RESET)
        user.password_hash = hash_password(new_password, self._settings)
        await self._sessions.revoke_all_for_user(user.id, reason="password_reset")
        await self._audit.record(
            "auth.password.reset_completed",
            actor_user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"token_id": str(record.id)},
        )

    async def verify_email(
        self,
        token: str,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        record, user = await self._consume_token(token, AccountTokenPurpose.EMAIL_VERIFY)
        user.email_verified_at = datetime.now(UTC)
        await self._audit.record(
            "auth.email.verified",
            actor_user_id=user.id,
            ip_address=ip_address,
            user_agent=user_agent,
            metadata={"token_id": str(record.id)},
        )

    async def accept_invitation(
        self,
        payload: InvitationAcceptRequest,
        *,
        current: AuthContext | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> IssuedSession:
        token_hash = hash_token(payload.token)
        invitation = await self._invitations.get_by_token_hash(token_hash)
        if invitation is None:
            raise AppError(
                "This invitation is invalid or has expired.",
                code="invitation_invalid",
                status_code=400,
            )

        now = datetime.now(UTC)
        if (
            invitation.accepted_at is not None
            or invitation.revoked_at is not None
            or invitation.expires_at <= now
        ):
            raise AppError(
                "This invitation is invalid or has expired.",
                code="invitation_invalid",
                status_code=400,
            )

        tenant = await self._tenants.get_by_id(invitation.tenant_id)
        if tenant is None or tenant.status != TenantStatus.ACTIVE.value or tenant.deleted_at:
            raise AppError(
                "This invitation is no longer available.",
                code="invitation_invalid",
                status_code=400,
            )

        email = invitation.email.lower()
        if current is not None:
            if current.user.email.lower() != email:
                raise ForbiddenError(
                    "This invitation was sent to a different email address.",
                    code="invitation_email_mismatch",
                )
            user = current.user
        else:
            existing = await self._users.get_by_email(email)
            if existing is not None:
                raise ConflictError(
                    "An account already exists for this email. Sign in to accept the invitation.",
                    code="account_exists",
                )
            if payload.password is None or payload.display_name is None:
                raise AppError(
                    "Choose a password and display name to create your account.",
                    code="invitation_profile_required",
                    status_code=422,
                )
            self._validate_password(payload.password)
            user = AppUser(
                email=email,
                display_name=payload.display_name.strip(),
                password_hash=hash_password(payload.password, self._settings),
                status=UserStatus.ACTIVE.value,
                email_verified_at=now,
            )
            await self._users.add(user)

        await apply_rls_context(self._session, tenant_id=tenant.id, user_id=user.id)
        membership = await self._memberships.get(tenant.id, user.id)
        if membership is None:
            membership = Membership(
                tenant_id=tenant.id,
                user_id=user.id,
                role=invitation.role,
                status=MembershipStatus.ACTIVE.value,
                invited_by=invitation.invited_by,
                joined_at=now,
            )
            await self._memberships.add(membership)
        elif membership.status == MembershipStatus.ACTIVE.value:
            raise ConflictError("You are already a member of this tenant.", code="already_member")
        else:
            membership.role = invitation.role
            membership.status = MembershipStatus.ACTIVE.value
            membership.joined_at = now

        invitation.accepted_at = now

        auth_session, raw_token, csrf_token = await self._create_session(
            user,
            tenant_id=tenant.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self._audit.record(
            "membership.invitation_accepted",
            tenant_id=tenant.id,
            actor_user_id=user.id,
            target_type="membership",
            target_id=membership.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return IssuedSession(
            context=self._build_context(auth_session, user, tenant, membership, csrf_token),
            session_token=raw_token,
            csrf_token=csrf_token,
        )

    async def _create_session(
        self,
        user: AppUser,
        *,
        tenant_id: UUID | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> tuple[AuthSession, str, str]:
        now = datetime.now(UTC)
        raw_token = generate_token()
        csrf_token = generate_token()
        auth_session = AuthSession(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            active_tenant_id=tenant_id,
            ip_address=ip_address,
            user_agent=(user_agent or "")[:512] or None,
            last_seen_at=now,
            expires_at=now + timedelta(days=self._settings.session_absolute_days),
        )
        await self._sessions.add(auth_session)
        return auth_session, raw_token, csrf_token

    def _build_context(
        self,
        auth_session: AuthSession,
        user: AppUser,
        tenant: Tenant | None,
        membership: Membership | None,
        csrf_token: str,
    ) -> AuthContext:
        return AuthContext(
            auth_session=auth_session,
            user=user,
            tenant=tenant,
            membership=membership,
            csrf_token=csrf_token,
        )

    async def _issue_account_token(
        self,
        user: AppUser,
        purpose: AccountTokenPurpose,
        *,
        lifetime: timedelta,
    ) -> str:
        await self._tokens.invalidate_pending(user.id, purpose)
        raw_token = generate_token()
        now = datetime.now(UTC)
        await self._tokens.add(
            AccountToken(
                user_id=user.id,
                purpose=purpose.value,
                token_hash=hash_token(raw_token),
                expires_at=now + lifetime,
            )
        )
        return raw_token

    async def _consume_token(
        self,
        token: str,
        purpose: AccountTokenPurpose,
    ) -> tuple[AccountToken, AppUser]:
        record = await self._tokens.get_by_token_hash(hash_token(token))
        now = datetime.now(UTC)
        if (
            record is None
            or record.purpose != purpose.value
            or record.used_at is not None
            or record.expires_at <= now
        ):
            raise AppError(
                "This link is invalid or has expired.",
                code="token_invalid",
                status_code=400,
            )

        user = await self._users.get_by_id(record.user_id)
        if user is None or user.status != UserStatus.ACTIVE.value or user.deleted_at is not None:
            raise AppError(
                "This link is invalid or has expired.",
                code="token_invalid",
                status_code=400,
            )

        record.used_at = now
        return record, user

    def _validate_password(self, password: str) -> None:
        if len(password) < self._settings.password_min_length:
            raise AppError(
                f"Password must be at least {self._settings.password_min_length} characters.",
                code="weak_password",
                status_code=422,
            )

    async def _unique_slug(self, name: str) -> str:
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:80] or "tenant"
        candidate = base
        for _ in range(10):
            if not await self._tenants.slug_exists(candidate):
                return candidate
            candidate = f"{base}-{secrets.token_hex(3)}"
        raise ConflictError("Could not allocate a tenant slug. Try another name.")

    # ── Tenant management delegating to repositories ─────────────────────

    async def list_members(self, auth: AuthContext, *, offset: int, limit: int) -> dict:
        """List members of the active tenant."""
        membership = await self._memberships.get(tenant_id=auth.tenant.id, user_id=auth.user.id)  # type: ignore[attr-defined]
        require_permission(Role(membership.role), "membership:read")

        rows = await self._session.execute(
            select(Membership, AppUser)
            .join(AppUser, Membership.user_id == AppUser.id)
            .where(Membership.tenant_id == membership.tenant_id)
            .offset(offset)
            .limit(limit)
        )
        items = []
        for mem, user in rows.all():
            items.append(
                {
                    "membership_id": str(mem.id),
                    "user_id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                    "role": mem.role,
                    "status": mem.status,
                    "joined_at": mem.joined_at,
                }
            )
        return {"items": items, "total": len(items), "limit": limit, "offset": offset}

    async def invite(self, auth: AuthContext, *, email: str, role: str, ip_address: str | None, user_agent: str | None) -> dict:
        """Invite an employee to the active tenant."""
        membership = await self._memberships.get(tenant_id=auth.tenant.id, user_id=auth.user.id)  # type: ignore[attr-defined]
        from app.core.exceptions import ForbiddenError, ConflictError
        from app.modules.auth.enums import Role as RoleEnum

        if role is RoleEnum.OWNER:
            raise ForbiddenError("The owner role cannot be granted through an invitation.", code="owner_invite_forbidden")

        normalized = email.lower()
        await self._rate_limiter.check(
            f"invite:tenant:{membership.tenant_id}",
            limit=100,
            window_seconds=60 * 60,
        )

        existing_user = await self._users.get_by_email(normalized)
        if existing_user is not None:
            existing_membership = await self._memberships.get(membership.tenant_id, existing_user.id)
            if existing_membership is not None:
                raise ConflictError("That person is already a member of this tenant.", code="already_member")

        if await self._invitations.get_pending(membership.tenant_id, normalized) is not None:
            raise ConflictError("An invitation is already pending for that email.", code="invitation_pending")

        from app.modules.auth.security import generate_token, hash_token
        raw_token = generate_token()
        invitation = Invitation(
            tenant_id=membership.tenant_id,
            email=normalized,
            role=role,
            token_hash=hash_token(raw_token),
            invited_by=auth.user.id,
            expires_at=datetime.now(UTC) + timedelta(days=7),
        )
        await self._invitations.add(invitation)

        tenant = await self._tenants.get_by_id(membership.tenant_id)
        if tenant is None:
            from app.core.exceptions import NotFoundError
            raise NotFoundError("Tenant not found.", code="tenant_not_found")

        await self._email.send(
            invitation_message(
                self._settings,
                recipient=normalized,
                tenant_name=tenant.name,
                role=role,
                token=raw_token,
            )
        )
        await self._audit.record(
            "membership.invited",
            tenant_id=tenant.id,
            actor_user_id=auth.user.id,
            target_type="invitation",
            target_id=invitation.id,
            metadata={"role": role},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return {"id": str(invitation.id), "email": invitation.email, "role": role, "expires_at": invitation.expires_at}

    async def list_tenants(self, auth: AuthContext, *, offset: int, limit: int) -> dict:
        """List all tenants the authenticated user belongs to, with membership info."""
        rows = await self._session.execute(
            select(Membership, AppUser)
            .join(AppUser, Membership.user_id == AppUser.id)
            .where(Membership.user_id == auth.user.id)
            .offset(offset)
            .limit(limit)
        )
        items = []
        for membership_row, user_row in rows.all():
            items.append(
                {
                    "membership_id": str(membership_row.id),
                    "user_id": str(user_row.id),
                    "email": user_row.email,
                    "display_name": user_row.display_name,
                    "role": membership_row.role,
                    "status": membership_row.status,
                    "joined_at": membership_row.joined_at,
                }
            )
        return {"items": items, "total": len(items), "limit": limit, "offset": offset}

    async def get_tenant(self, tenant_id: UUID) -> TenantResponse:
        """View business details."""
        tenant = await self._tenants.get_by_id(tenant_id)
        if tenant is None:
            from app.core.exceptions import NotFoundError
            raise NotFoundError("Tenant not found.", code="tenant_not_found")
        return TenantResponse.model_validate(tenant)

    async def update_tenant(self, auth: AuthContext, *, name: str, ip_address: str | None, user_agent: str | None) -> TenantResponse:
        """Update business name and settings."""
        membership = await self._memberships.get(tenant_id=auth.tenant.id, user_id=auth.user.id)  # type: ignore[attr-defined]
        require_permission(Role(membership.role), "tenant:update")

        tenant = await self._tenants.get_by_id(membership.tenant_id)
        if tenant is None:
            from app.core.exceptions import NotFoundError
            raise NotFoundError("Tenant not found.", code="tenant_not_found")

        tenant.name = name.strip()
        await self._audit.record(
            "tenant.updated",
            tenant_id=tenant.id,
            actor_user_id=auth.user.id,
            target_type="tenant",
            target_id=tenant.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return TenantResponse.model_validate(tenant)

    async def list_tenant_members(self, auth: AuthContext, *, offset: int, limit: int) -> dict:
        """List members of the active tenant."""
        membership = await self._memberships.get(tenant_id=auth.tenant.id, user_id=auth.user.id)  # type: ignore[attr-defined]
        require_permission(Role(membership.role), "membership:read")

        rows = await self._session.execute(
            select(Membership, AppUser)
            .join(AppUser, Membership.user_id == AppUser.id)
            .where(Membership.tenant_id == membership.tenant_id)
            .offset(offset)
            .limit(limit)
        )
        items = []
        for mem, user in rows.all():
            items.append(
                {
                    "membership_id": str(mem.id),
                    "user_id": str(user.id),
                    "email": user.email,
                    "display_name": user.display_name,
                    "role": mem.role,
                    "status": mem.status,
                    "joined_at": mem.joined_at,
                }
            )
        count = await self._memberships.count_for_tenant(membership.tenant_id)
        return {"items": items, "total": count, "limit": limit, "offset": offset}

    async def invite_member(self, auth: AuthContext, *, email: str, role: str, ip_address: str | None, user_agent: str | None) -> dict:
        """Invite an employee to the active tenant."""
        membership = await self._memberships.get(tenant_id=auth.tenant.id, user_id=auth.user.id)  # type: ignore[attr-defined]
        from app.core.exceptions import ForbiddenError, ConflictError
        from app.modules.auth.enums import Role as RoleEnum

        if role is RoleEnum.OWNER:
            raise ForbiddenError("The owner role cannot be granted through an invitation.", code="owner_invite_forbidden")

        normalized = email.lower()
        await self._rate_limiter.check(
            f"invite:tenant:{membership.tenant_id}",
            limit=100,
            window_seconds=60 * 60,
        )

        existing_user = await self._users.get_by_email(normalized)
        if existing_user is not None:
            existing_membership = await self._memberships.get(membership.tenant_id, existing_user.id)
            if existing_membership is not None:
                raise ConflictError("That person is already a member of this tenant.", code="already_member")

        if await self._invitations.get_pending(membership.tenant_id, normalized) is not None:
            raise ConflictError("An invitation is already pending for that email.", code="invitation_pending")

        from app.modules.auth.security import generate_token, hash_token
        raw_token = generate_token()
        invitation = Invitation(
            tenant_id=membership.tenant_id,
            email=normalized,
            role=role,
            token_hash=hash_token(raw_token),
            invited_by=auth.user.id,
            expires_at=datetime.now(UTC) + timedelta(days=7),
        )
        await self._invitations.add(invitation)

        tenant = await self._tenants.get_by_id(membership.tenant_id)
        if tenant is None:
            raise NotFoundError("Tenant not found.", code="tenant_not_found")

        await self._email.send(
            invitation_message(
                self._settings,
                recipient=normalized,
                tenant_name=tenant.name,
                role=role,
                token=raw_token,
            )
        )
        await self._audit.record(
            "membership.invited",
            tenant_id=tenant.id,
            actor_user_id=auth.user.id,
            target_type="invitation",
            target_id=invitation.id,
            metadata={"role": role},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return {"id": str(invitation.id), "email": invitation.email, "role": role, "expires_at": invitation.expires_at}

    async def accept_invitation(self, payload: ..., current: AuthContext, *, ip_address: str | None, user_agent: str | None) -> ...:
        # This already exists - skip, it's at line 455
        pass

    async def reject_invitation(self, payload: InvitationAcceptRequest, current: AuthContext | None, *, ip_address: str | None, user_agent: str | None) -> dict:
        """Reject a tenant invitation (revoke it without accepting)."""
        token_hash = hash_token(payload.token)
        invitation = await self._invitations.get_by_token_hash(token_hash)
        if invitation is None:
            raise AppError(
                "This invitation is invalid or has expired.",
                code="invitation_invalid",
                status_code=400,
            )

        now = datetime.now(UTC)
        if invitation.accepted_at is not None or invitation.revoked_at is not None or invitation.expires_at <= now:
            raise AppError(
                "This invitation is invalid or has expired.",
                code="invitation_invalid",
                status_code=400,
            )

        invitation.revoked_at = now

        await self._audit.record(
            "membership.invitation_rejected",
            tenant_id=invitation.tenant_id,
            actor_user_id=current.user.id if current else None,
            target_type="membership",
            target_id=invitation.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return {"detail": "Invitation rejected"}

    async def remove_member(self, auth: AuthContext, *, membership_id: UUID, ip_address: str | None, user_agent: str | None) -> None:
        """Remove a member from the tenant."""
        actor_membership = await self._memberships.get(tenant_id=auth.tenant.id, user_id=auth.user.id)  # type: ignore[attr-defined]
        from app.core.exceptions import ForbiddenError

        target = await self._memberships.get(tenant_id=actor_membership.tenant_id, user_id=membership_id)  # type: ignore[attr-defined]
        if target is None:
            from app.core.exceptions import NotFoundError
            raise NotFoundError("Member not found.", code="member_not_found")

        if Role(target.role) is Role.OWNER:
            raise ForbiddenError("The owner must transfer ownership before being removed.", code="owner_role_protected")

        tenant_id = target.tenant_id
        removed_user_id = target.user_id
        await self._memberships.delete(target)
        await self._sessions.revoke_for_user_tenant(removed_user_id, tenant_id, reason="membership_removed")
        await self._audit.record(
            "membership.removed",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="membership",
            target_id=membership_id,
            metadata={"removed_user_id": str(removed_user_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
