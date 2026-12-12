"""Authenticated request context."""

from dataclasses import dataclass
from uuid import UUID

from app.modules.auth.models import AppUser, AuthSession, Membership, Tenant


@dataclass(frozen=True, slots=True)
class AuthContext:
    """Verified identity, optional tenant scope, and request CSRF token."""

    auth_session: AuthSession
    user: AppUser
    tenant: Tenant | None
    membership: Membership | None
    csrf_token: str

    @property
    def tenant_id(self) -> UUID | None:
        return self.tenant.id if self.tenant is not None else None
