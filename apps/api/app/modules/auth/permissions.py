"""Static role-to-permission policy for tenant operations."""

from app.core.exceptions import ForbiddenError
from app.modules.auth.enums import Role

Permission = str

_ALL_PERMISSIONS = frozenset(
    {
        "tenant:read",
        "tenant:update",
        "tenant:delete",
        "tenant:transfer_ownership",
        "membership:read",
        "membership:invite",
        "membership:update_role",
        "membership:remove",
        "audit:read",
        "product:read",
        "product:write",
        "warehouse:read",
        "warehouse:write",
        "supplier:read",
        "supplier:write",
        "inventory:read",
        "inventory:adjust",
        "purchase:read",
        "purchase:write",
        "purchase:approve",
        "purchase:receive",
        "order:read",
        "order:write",
        "order:fulfill",
        "order:cancel",
        "analytics:read",
        "analytics:export",
    }
)

_READ_ONLY = frozenset(
    {
        "tenant:read",
        "product:read",
        "warehouse:read",
        "supplier:read",
        "inventory:read",
        "purchase:read",
        "order:read",
        "analytics:read",
    }
)

PERMISSIONS_BY_ROLE: dict[Role, frozenset[Permission]] = {
    Role.OWNER: _ALL_PERMISSIONS,
    Role.ADMIN: _ALL_PERMISSIONS - {"tenant:delete", "tenant:transfer_ownership"},
    Role.MANAGER: _READ_ONLY
    | {
        "tenant:update",
        "membership:read",
        "product:write",
        "warehouse:write",
        "supplier:write",
        "inventory:adjust",
        "purchase:write",
        "purchase:approve",
        "purchase:receive",
        "order:write",
        "order:fulfill",
        "order:cancel",
        "analytics:export",
    },
    Role.OPERATOR: _READ_ONLY
    | {
        "inventory:adjust",
        "purchase:receive",
        "order:fulfill",
    },
    Role.VIEWER: _READ_ONLY,
}


def has_permission(role: Role, permission: Permission) -> bool:
    """Return whether a role grants a permission."""
    return permission in PERMISSIONS_BY_ROLE.get(role, frozenset())


def require_permission(role: Role, permission: Permission) -> None:
    """Raise a forbidden error when the role lacks a permission."""
    if not has_permission(role, permission):
        raise ForbiddenError(
            "Your role does not allow this action.",
            code="insufficient_role",
            details={"required_permission": permission},
        )
