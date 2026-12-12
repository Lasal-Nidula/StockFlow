"""Tenant context foundation for future multi-tenant request handling.

This module intentionally does not resolve or authorize tenants. A trusted
authentication layer must populate the context in a later phase; request
headers must never be treated as proof of tenant membership.
"""

from contextvars import ContextVar, Token
from dataclasses import dataclass
from uuid import UUID


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Resolved tenant information for the current request."""

    tenant_id: UUID
    slug: str | None = None


tenant_context: ContextVar[TenantContext | None] = ContextVar("tenant", default=None)


def get_current_tenant() -> TenantContext | None:
    """Return the tenant context for the current execution context, if any."""
    return tenant_context.get()


def set_current_tenant(context: TenantContext) -> Token[TenantContext | None]:
    """Bind a tenant context and return a token for later reset."""
    return tenant_context.set(context)


def reset_current_tenant(token: Token[TenantContext | None]) -> None:
    """Restore the previous tenant context."""
    tenant_context.reset(token)
