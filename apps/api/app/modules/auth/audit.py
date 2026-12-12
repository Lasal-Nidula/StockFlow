"""Audit event recording.

Audit writes use an independent session so security events survive a rolled-back
business transaction and are visible even when the request returns an error.
"""

import logging
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import text

from app.core.context import get_request_id
from app.db.session import AsyncSessionFactory
from app.modules.auth.enums import AuditActorType
from app.modules.auth.models import AuditEvent

logger = logging.getLogger(__name__)


class AuditService:
    """Append-only audit writer."""

    async def record(
        self,
        action: str,
        *,
        tenant_id: UUID | None = None,
        actor_user_id: UUID | None = None,
        actor_type: AuditActorType = AuditActorType.USER,
        target_type: str | None = None,
        target_id: UUID | None = None,
        metadata: dict[str, Any] | None = None,
        ip_address: str | None = None,
        user_agent: str | None = None,
    ) -> None:
        event = AuditEvent(
            action=action,
            tenant_id=tenant_id,
            actor_user_id=actor_user_id,
            actor_type=actor_type.value,
            target_type=target_type,
            target_id=target_id,
            request_id=get_request_id(),
            ip_address=ip_address,
            user_agent=(user_agent or "")[:512] or None,
            event_metadata=metadata or {},
            created_at=datetime.now(UTC),
        )

        try:
            async with AsyncSessionFactory() as session:
                tenant_setting = str(tenant_id) if tenant_id else ""
                user_setting = str(actor_user_id) if actor_user_id else ""
                await session.execute(
                    text("SELECT set_config('app.tenant_id', :value, true)"),
                    {"value": tenant_setting},
                )
                await session.execute(
                    text("SELECT set_config('app.user_id', :value, true)"),
                    {"value": user_setting},
                )
                session.add(event)
                await session.commit()
        except Exception:
            logger.exception("audit_write_failed", extra={"action": action})
