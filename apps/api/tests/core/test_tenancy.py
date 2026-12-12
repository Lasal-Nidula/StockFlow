"""Tenant context foundation tests."""

from uuid import uuid4

from app.core.tenancy import (
    TenantContext,
    get_current_tenant,
    reset_current_tenant,
    set_current_tenant,
)


def test_tenant_context_can_be_bound_and_reset() -> None:
    tenant = TenantContext(tenant_id=uuid4(), slug="acme")
    token = set_current_tenant(tenant)

    try:
        assert get_current_tenant() == tenant
    finally:
        reset_current_tenant(token)

    assert get_current_tenant() is None
