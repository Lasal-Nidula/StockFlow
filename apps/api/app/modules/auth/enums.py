"""Identity and tenancy enums shared by models, schemas, and services."""

from enum import StrEnum


class UserStatus(StrEnum):
    """Lifecycle state of a global user identity."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    DELETED = "deleted"


class TenantStatus(StrEnum):
    """Lifecycle state of a tenant organization."""

    ACTIVE = "active"
    SUSPENDED = "suspended"
    PENDING_DELETION = "pending_deletion"


class MembershipStatus(StrEnum):
    """Membership state for a user inside a tenant."""

    INVITED = "invited"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class Role(StrEnum):
    """Fixed tenant roles, ordered from most to least privileged."""

    OWNER = "owner"
    ADMIN = "admin"
    MANAGER = "manager"
    OPERATOR = "operator"
    VIEWER = "viewer"


class AccountTokenPurpose(StrEnum):
    """Purpose of a single-use account token."""

    EMAIL_VERIFY = "email_verify"
    PASSWORD_RESET = "password_reset"


class AuditActorType(StrEnum):
    """Origin of an audit event."""

    USER = "user"
    SYSTEM = "system"
