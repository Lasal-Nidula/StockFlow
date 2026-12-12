"""Row-level security context helpers."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession


async def apply_rls_context(
    session: AsyncSession,
    *,
    tenant_id: UUID | None,
    user_id: UUID | None,
) -> None:
    """Apply transaction-local tenant and user settings used by RLS policies."""
    await session.execute(
        text("SELECT set_config('app.tenant_id', :value, true)"),
        {"value": str(tenant_id) if tenant_id else ""},
    )
    await session.execute(
        text("SELECT set_config('app.user_id', :value, true)"),
        {"value": str(user_id) if user_id else ""},
    )
