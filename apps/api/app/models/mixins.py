"""Reusable SQLAlchemy model mixins.

Business models are intentionally deferred to a later development phase.
"""

from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import UUID as SqlUUID
from sqlalchemy import DateTime, func
from sqlalchemy.orm import Mapped, mapped_column


class UUIDPrimaryKeyMixin:
    """Add a UUID primary key generated in the application layer."""

    id: Mapped[UUID] = mapped_column(
        SqlUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )


class TimestampMixin:
    """Track record creation and modification timestamps in UTC."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )


class TenantScopedMixin:
    """Add the tenant discriminator used by the shared-schema strategy.

    Row-level security policies and the foreign key to the future tenants
    table will be introduced together with the tenant model.
    """

    tenant_id: Mapped[UUID] = mapped_column(
        SqlUUID(as_uuid=True),
        nullable=False,
        index=True,
    )
