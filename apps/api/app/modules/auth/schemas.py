"""Request and response contracts for identity and tenant endpoints."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.auth.enums import (
    AuditActorType,
    MembershipStatus,
    Role,
    TenantStatus,
    UserStatus,
)


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    display_name: str = Field(min_length=1, max_length=120)
    tenant_name: str = Field(min_length=1, max_length=200)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class SwitchTenantRequest(BaseModel):
    tenant_id: UUID


class PasswordChangeRequest(BaseModel):
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=8, max_length=128)


class PasswordForgotRequest(BaseModel):
    email: EmailStr


class PasswordResetRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    new_password: str = Field(min_length=8, max_length=128)


class EmailVerifyRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)


class InvitationAcceptRequest(BaseModel):
    token: str = Field(min_length=16, max_length=256)
    password: str | None = Field(default=None, min_length=8, max_length=128)
    display_name: str | None = Field(default=None, min_length=1, max_length=120)


class InvitationCreateRequest(BaseModel):
    email: EmailStr
    role: Role


class MemberRoleUpdateRequest(BaseModel):
    role: Role


class TenantUpdateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=200)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    email: str
    display_name: str
    status: UserStatus
    email_verified_at: datetime | None


class TenantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    slug: str
    status: TenantStatus


class TenantResponseFull(TenantResponse):
    """Tenant response including business fields."""

    business_type: str | None = None
    contact_phone: str | None = None
    business_address: dict | None = None
    website: str | None = None


class MembershipResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    tenant: TenantResponse
    role: Role
    status: MembershipStatus


class SessionResponse(BaseModel):
    user: UserResponse
    active_tenant: TenantResponse | None
    memberships: list[MembershipResponse]
    csrf_token: str | None = None


class MemberResponse(BaseModel):
    membership_id: UUID
    user_id: UUID
    email: str
    display_name: str
    role: Role
    status: MembershipStatus
    joined_at: datetime | None


class InvitationResponse(BaseModel):
    id: UUID
    email: str
    role: Role
    expires_at: datetime


class AuditEventResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    tenant_id: UUID | None
    actor_type: AuditActorType
    actor_user_id: UUID | None
    action: str
    target_type: str | None
    target_id: UUID | None
    request_id: str | None
    metadata: dict[str, Any] = Field(validation_alias="event_metadata")
    created_at: datetime


class PaginatedMembers(BaseModel):
    items: list[MemberResponse]
    total: int
    limit: int
    offset: int


class PaginatedAuditEvents(BaseModel):
    items: list[AuditEventResponse]
    total: int
    limit: int
    offset: int


class MessageResponse(BaseModel):
    message: str
