"""Tenant administration use cases: members, invitations, and business settings."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings
from app.core.exceptions import ConflictError, ForbiddenError, NotFoundError
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.auth.email import build_email_sender, invitation_message
from app.modules.auth.enums import MembershipStatus, Role, TenantStatus
from app.modules.auth.models import Invitation, Membership, Tenant
from app.modules.auth.permissions import require_permission
from app.modules.auth.repositories import (
    AuditRepository,
    InvitationRepository,
    MembershipRepository,
    SessionRepository,
    TenantRepository,
    UserRepository,
)
from app.modules.auth.schemas import (
    AuditEventResponse,
    InvitationResponse,
    MemberResponse,
    PaginatedAuditEvents,
    PaginatedMembers,
    TenantResponse,
)
from app.modules.auth.security import generate_token, hash_token


class TenantService:
    """Tenant-scoped administrative operations, including business management."""

    def __init__(self, session: AsyncSession, settings: Settings) -> None:
        self._session = session
        self._settings = settings
        self._users = UserRepository(session)
        self._tenants = TenantRepository(session)
        self._memberships = MembershipRepository(session)
        self._invitations = InvitationRepository(session)
        self._sessions = SessionRepository(session)
        self._audit_repo = AuditRepository(session)
        self._audit = AuditService()
        self._email = build_email_sender(settings)
        self._rate_limiter = RateLimiter(settings)

    # ── Business Creation ────────────────────────────────────────────────

    async def create_tenant(
        self,
        *,
        name: str,
        business_type: str | None,
        contact_phone: str | None,
        business_address: dict,
        website: str | None,
        ip_address: str | None,
        user_agent: str | None,
    ) -> TenantResponse:
        """Create a new tenant (business) and assign the creator as owner."""

        tenant = Tenant(
            name=name.strip(),
            slug=name.strip().lower().replace(" ", "-")[:80] or "business",
            business_type=business_type,
            contact_phone=contact_phone,
            business_address=business_address if isinstance(business_address, dict) else {},
            website=website,
            status=TenantStatus.ACTIVE.value,
        )
        await self._tenants.add(tenant)

        # Creator becomes owner
        # Note: the caller must have an active session; the membership
        # will be established by the API route after checking the user's
        # identity from the auth context.

        # We attach the creator as owner via the already-resolved auth context.
        # The caller (API route) is responsible for creating the membership.

        await self._audit.record(
            "tenant.created",
            tenant_id=tenant.id,
            actor_user_id=None,  # will be overwritten by caller
            target_type="tenant",
            target_id=tenant.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return TenantResponse.model_validate(tenant)

    # ── Business View ─────────────────────────────────────────────────────

    async def get_tenant(self, tenant_id: UUID) -> TenantResponse:
        """View business details."""
        tenant = await self._tenants.get_by_id(tenant_id)
        if tenant is None:
            raise NotFoundError("Tenant not found.", code="tenant_not_found")
        return TenantResponse.model_validate(tenant)

    async def list_tenants(self, auth: AuthContext, *, offset: int, limit: int) -> PaginatedMembers:
        """List tenants the authenticated user belongs to, with membership info."""
        membership = self._membership(auth)
        require_permission(Role(membership.role), "membership:read")

        rows, total = await self._memberships.list_for_user(auth.user.id)
        return PaginatedMembers(
            items=[
                MemberResponse(
                    membership_id=item.id,
                    user_id=user.id,
                    email=user.email,
                    display_name=user.display_name,
                    role=Role(item.role),
                    status=MembershipStatus(item.status),
                    joined_at=item.joined_at,
                )
                for item, user in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    # ── Employee Management ────────────────────────────────────────────────

    async def list_members(
        self, auth: AuthContext, *, offset: int, limit: int
    ) -> PaginatedMembers:
        """List members of the active tenant."""
        membership = self._membership(auth)
        require_permission(Role(membership.role), "membership:read")

        rows, total = await self._memberships.list_for_tenant(
            membership.tenant_id, offset=offset, limit=limit
        )
        return PaginatedMembers(
            items=[
                MemberResponse(
                    membership_id=item.id,
                    user_id=user.id,
                    email=user.email,
                    display_name=user.display_name,
                    role=Role(item.role),
                    status=MembershipStatus(item.status),
                    joined_at=item.joined_at,
                )
                for item, user in rows
            ],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def invite(
        self,
        auth: AuthContext,
        *,
        email: str,
        role: Role,
        ip_address: str | None,
        user_agent: str | None,
    ) -> InvitationResponse:
        """Invite an employee to the active tenant."""
        membership = self._membership(auth)
        require_permission(Role(membership.role), "membership:invite")

        if auth.user.email_verified_at is None:
            raise ForbiddenError(
                "Verify your email address before inviting members.",
                code="email_unverified",
            )
        if role is Role.OWNER:
            raise ForbiddenError(
                "The owner role cannot be granted through an invitation.",
                code="owner_invite_forbidden",
            )

        normalized = email.lower()
        await self._rate_limiter.check(
            f"invite:tenant:{membership.tenant_id}",
            limit=100,
            window_seconds=60 * 60,
        )

        existing_user = await self._users.get_by_email(normalized)
        if existing_user is not None:
            existing_membership = await self._memberships.get(
                membership.tenant_id, existing_user.id
            )
            if existing_membership is not None:
                raise ConflictError(
                    "That person is already a member of this tenant.",
                    code="already_member",
                )

        if await self._invitations.get_pending(membership.tenant_id, normalized) is not None:
            raise ConflictError(
                "An invitation is already pending for that email.",
                code="invitation_pending",
            )

        raw_token = generate_token()
        invitation = Invitation(
            tenant_id=membership.tenant_id,
            email=normalized,
            role=role.value,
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
                role=role.value,
                token=raw_token,
            )
        )
        await self._audit.record(
            "membership.invited",
            tenant_id=tenant.id,
            actor_user_id=auth.user.id,
            target_type="invitation",
            target_id=invitation.id,
            metadata={"role": role.value},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return InvitationResponse(
            id=invitation.id,
            email=invitation.email,
            role=role,
            expires_at=invitation.expires_at,
        )

    async def update_role(
        self,
        auth: AuthContext,
        *,
        membership_id: UUID,
        role: Role,
        ip_address: str | None,
        user_agent: str | None,
    ) -> MemberResponse:
        """Update a member's role."""
        actor_membership = self._membership(auth)
        actor_role = Role(actor_membership.role)
        require_permission(actor_role, "membership:update_role")

        target = await self._require_tenant_membership(actor_membership.tenant_id, membership_id)
        target_role = Role(target.role)

        if target.user_id == auth.user.id:
            raise ForbiddenError(
                "You cannot change your own role.",
                code="cannot_change_own_role",
            )
        if target_role is Role.OWNER:
            raise ForbiddenError(
                "Transfer ownership instead of changing the owner role.",
                code="owner_role_protected",
            )
        if role is Role.OWNER:
            raise ForbiddenError(
                "Use the ownership transfer endpoint to grant the owner role.",
                code="owner_role_protected",
            )

        target.role = role.value
        user = await self._users.get_by_id(target.user_id)
        if user is None:
            raise NotFoundError("Member not found.", code="member_not_found")

        await self._audit.record(
            "membership.role_changed",
            tenant_id=actor_membership.tenant_id,
            actor_user_id=auth.user.id,
            target_type="membership",
            target_id=target.id,
            metadata={"previous_role": target_role.value, "new_role": role.value},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return MemberResponse(
            membership_id=target.id,
            user_id=user.id,
            email=user.email,
            display_name=user.display_name,
            role=role,
            status=MembershipStatus(target.status),
            joined_at=target.joined_at,
        )

    async def transfer_ownership(
        self,
        auth: AuthContext,
        *,
        membership_id: UUID,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        """Transfer ownership to another member."""
        actor_membership = self._membership(auth)
        actor_role = Role(actor_membership.role)
        require_permission(actor_role, "tenant:transfer_ownership")

        target = await self._require_tenant_membership(actor_membership.tenant_id, membership_id)
        if target.id == actor_membership.id:
            raise ConflictError("You already own this tenant.", code="already_owner")
        if target.status != MembershipStatus.ACTIVE.value:
            raise ConflictError(
                "Ownership can only be transferred to an active member.",
                code="member_inactive",
            )

        previous_owner_id = actor_membership.id
        actor_membership.role = Role.ADMIN.value
        target.role = Role.OWNER.value

        await self._audit.record(
            "membership.ownership_transferred",
            tenant_id=actor_membership.tenant_id,
            actor_user_id=auth.user.id,
            target_type="membership",
            target_id=target.id,
            metadata={"previous_owner_membership_id": str(previous_owner_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def remove_member(
        self,
        auth: AuthContext,
        *,
        membership_id: UUID,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        """Remove a member from the tenant."""
        actor_membership = self._membership(auth)
        require_permission(Role(actor_membership.role), "membership:remove")

        target = await self._require_tenant_membership(actor_membership.tenant_id, membership_id)
        if Role(target.role) is Role.OWNER:
            raise ForbiddenError(
                "The owner must transfer ownership before being removed.",
                code="owner_role_protected",
            )

        tenant_id = target.tenant_id
        removed_user_id = target.user_id
        await self._memberships.delete(target)
        await self._sessions.revoke_for_user_tenant(
            removed_user_id, tenant_id, reason="membership_removed"
        )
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

    # ── Tenant Updates ────────────────────────────────────────────────────

    async def update_tenant(
        self,
        auth: AuthContext,
        *,
        name: str,
        ip_address: str | None,
        user_agent: str | None,
    ) -> TenantResponse:
        """Update business name and settings."""
        membership = self._membership(auth)
        require_permission(Role(membership.role), "tenant:update")

        tenant = await self._tenants.get_by_id(membership.tenant_id)
        if tenant is None:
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

    async def request_deletion(
        self,
        auth: AuthContext,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        """Request tenant deletion (soft delete)."""
        membership = self._membership(auth)
        require_permission(Role(membership.role), "tenant:delete")

        tenant = await self._tenants.get_by_id(membership.tenant_id)
        if tenant is None:
            raise NotFoundError("Tenant not found.", code="tenant_not_found")

        now = datetime.now(UTC)
        tenant.status = TenantStatus.PENDING_DELETION.value
        tenant.deleted_at = now
        await self._sessions.revoke_for_tenant(tenant.id, reason="tenant_deletion")
        await self._audit.record(
            "tenant.deletion_requested",
            tenant_id=tenant.id,
            actor_user_id=auth.user.id,
            target_type="tenant",
            target_id=tenant.id,
            ip_address=ip_address,
            user_agent=user_agent,
        )

    # ── Audit ──────────────────────────────────────────────────────────────

    async def list_audit_events(
        self, auth: AuthContext, *, offset: int, limit: int
    ) -> PaginatedAuditEvents:
        membership = self._membership(auth)
        require_permission(Role(membership.role), "audit:read")

        events, total = await self._audit_repo.list_for_tenant(
            membership.tenant_id, offset=offset, limit=limit
        )
        return PaginatedAuditEvents(
            items=[AuditEventResponse.model_validate(event) for event in events],
            total=total,
            limit=limit,
            offset=offset,
        )

    # ── Helpers ────────────────────────────────────────────────────────────

    def _membership(self, auth: AuthContext) -> Membership:
        if auth.membership is None or auth.tenant is None:
            raise ForbiddenError(
                "Select an active tenant before using this endpoint.",
                code="tenant_required",
            )
        return auth.membership

    async def _require_tenant_membership(self, tenant_id: UUID, membership_id: UUID) -> Membership:
        target = await self._memberships.get_by_id(membership_id)
        if target is None or target.tenant_id != tenant_id:
            raise NotFoundError("Member not found.", code="member_not_found")
        return target