"""SQLAlchemy models for the Phase 1 identity and tenancy foundation."""

from datetime import datetime
from typing import Any
from uuid import UUID

from sqlalchemy import UUID as SqlUUID
from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    UniqueConstraint,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT, INET, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.auth.enums import (
    AccountTokenPurpose,
    AuditActorType,
    MembershipStatus,
    Role,
    TenantStatus,
    UserStatus,
)


def _in(values: Any) -> str:
    return ", ".join(f"'{value}'" for value in values)


class AppUser(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Global user identity, independent of any tenant."""

    __tablename__ = "app_user"

    email: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    email_verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    password_hash: Mapped[str | None] = mapped_column(String(255))
    display_name: Mapped[str] = mapped_column(String(120), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=UserStatus.ACTIVE.value,
        server_default=text("'active'"),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(
            f"status IN ({_in(UserStatus)})",
            name="status",
        ),
        Index(
            "uq_app_user_email_active",
            "email",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )


class Tenant(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Tenant organization. Only the identity module accesses this table."""

    __tablename__ = "tenant"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    slug: Mapped[str] = mapped_column(String(100), nullable=False)
    status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default=TenantStatus.ACTIVE.value,
        server_default=text("'active'"),
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        CheckConstraint(f"status IN ({_in(TenantStatus)})", name="status"),
        Index(
            "uq_tenant_slug_active",
            "slug",
            unique=True,
            postgresql_where=text("deleted_at IS NULL"),
        ),
    )


class Membership(UUIDPrimaryKeyMixin, Base):
    """Tenant-scoped membership connecting a user to a tenant and role."""

    __tablename__ = "membership"

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenant.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=MembershipStatus.ACTIVE.value,
        server_default=text("'active'"),
    )
    invited_by: Mapped[UUID | None] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    joined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    __table_args__ = (
        UniqueConstraint("tenant_id", "user_id", name="uq_membership_tenant_user"),
        CheckConstraint(f"role IN ({_in(Role)})", name="role"),
        CheckConstraint(f"status IN ({_in(MembershipStatus)})", name="status"),
        Index("ix_membership_tenant_role", "tenant_id", "role"),
    )


class Invitation(UUIDPrimaryKeyMixin, Base):
    """Single-use invitation to join a tenant with a pre-assigned role."""

    __tablename__ = "invitation"

    tenant_id: Mapped[UUID] = mapped_column(
        ForeignKey("tenant.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    email: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    role: Mapped[str] = mapped_column(String(16), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    invited_by: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"),
        nullable=False,
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (
        CheckConstraint(f"role IN ({_in(Role)})", name="role"),
        Index(
            "uq_invitation_pending",
            "tenant_id",
            "email",
            unique=True,
            postgresql_where=text("accepted_at IS NULL AND revoked_at IS NULL"),
        ),
    )


class AuthSession(UUIDPrimaryKeyMixin, Base):
    """Server-side browser session. Only token hashes are stored."""

    __tablename__ = "auth_session"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    active_tenant_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("tenant.id", ondelete="SET NULL"),
        nullable=True,
    )
    ip_address: Mapped[str | None] = mapped_column(INET(), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoke_reason: Mapped[str | None] = mapped_column(String(64))

    __table_args__ = (Index("ix_auth_session_user_active", "user_id", "revoked_at", "expires_at"),)


class AccountToken(UUIDPrimaryKeyMixin, Base):
    """Hashed, single-use token for email verification or password reset."""

    __tablename__ = "account_token"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    purpose: Mapped[str] = mapped_column(String(32), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )

    __table_args__ = (CheckConstraint(f"purpose IN ({_in(AccountTokenPurpose)})", name="purpose"),)


class AuditEvent(UUIDPrimaryKeyMixin, Base):
    """Append-only security and tenant audit record."""

    __tablename__ = "audit_event"

    # No foreign keys: audit records must survive identity deletion and must be
    # writable before the referenced rows are committed.
    tenant_id: Mapped[UUID | None] = mapped_column(
        SqlUUID(as_uuid=True),
        nullable=True,
        index=True,
    )
    actor_type: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=AuditActorType.USER.value,
    )
    actor_user_id: Mapped[UUID | None] = mapped_column(
        SqlUUID(as_uuid=True),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    target_type: Mapped[str | None] = mapped_column(String(64))
    target_id: Mapped[UUID | None] = mapped_column(
        SqlUUID(as_uuid=True),
        nullable=True,
    )
    request_id: Mapped[str | None] = mapped_column(String(128))
    ip_address: Mapped[str | None] = mapped_column(INET(), nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(512))
    event_metadata: Mapped[dict[str, Any]] = mapped_column(
        "metadata",
        JSONB(),
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        index=True,
    )

    __table_args__ = (
        CheckConstraint(f"actor_type IN ({_in(AuditActorType)})", name="actor_type"),
        Index("ix_audit_event_tenant_created", "tenant_id", "created_at"),
        Index("ix_audit_event_action_created", "action", "created_at"),
    )


class AuthRateLimit(Base):
    """Fixed-window counter for credential endpoint rate limiting."""

    __tablename__ = "auth_rate_limit"

    bucket: Mapped[str] = mapped_column(String(255), primary_key=True)
    window_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
