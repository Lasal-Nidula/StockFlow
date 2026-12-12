"""Shared authorization helpers for tenant-scoped services."""

from uuid import UUID

from app.core.exceptions import ForbiddenError
from app.modules.auth.context import AuthContext
from app.modules.auth.enums import Role
from app.modules.auth.permissions import Permission, require_permission


def require_tenant_permission(auth: AuthContext, permission: Permission) -> UUID:
    """Return the active tenant after checking a tenant permission."""
    if auth.membership is None or auth.tenant_id is None:
        raise ForbiddenError(
            "Select an active tenant before using this endpoint.",
            code="tenant_required",
        )
    require_permission(Role(auth.membership.role), permission)
    return auth.tenant_id
