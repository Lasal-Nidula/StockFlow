"""Static permission matrix tests."""

import pytest

from app.core.exceptions import ForbiddenError
from app.modules.auth.enums import Role
from app.modules.auth.permissions import (
    PERMISSIONS_BY_ROLE,
    has_permission,
    require_permission,
)


def test_owner_has_every_permission() -> None:
    assert has_permission(Role.OWNER, "tenant:delete")
    assert has_permission(Role.OWNER, "tenant:transfer_ownership")
    assert has_permission(Role.OWNER, "analytics:export")


@pytest.mark.parametrize(
    ("role", "permission"),
    [
        (Role.ADMIN, "tenant:delete"),
        (Role.ADMIN, "tenant:transfer_ownership"),
        (Role.MANAGER, "membership:invite"),
        (Role.OPERATOR, "order:cancel"),
        (Role.VIEWER, "inventory:adjust"),
        (Role.VIEWER, "product:write"),
    ],
)
def test_roles_are_denied_privileged_actions(role: Role, permission: str) -> None:
    assert not has_permission(role, permission)


@pytest.mark.parametrize("role", list(Role))
def test_every_role_can_read_tenant(role: Role) -> None:
    assert has_permission(role, "tenant:read")


def test_operator_can_receive_and_fulfill() -> None:
    assert has_permission(Role.OPERATOR, "purchase:receive")
    assert has_permission(Role.OPERATOR, "order:fulfill")
    assert has_permission(Role.OPERATOR, "inventory:adjust")


def test_permission_matrix_covers_all_roles() -> None:
    assert set(PERMISSIONS_BY_ROLE) == set(Role)


def test_require_permission_raises_for_forbidden_action() -> None:
    with pytest.raises(ForbiddenError) as excinfo:
        require_permission(Role.VIEWER, "product:write")

    assert excinfo.value.code == "insufficient_role"
