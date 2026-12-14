"""SQLAlchemy models for customers."""

from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.customers.enums import CustomerStatus

def _in(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Customer(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Tenant-scoped customer directory entry."""

    __tablename__ = "customer"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(CITEXT(), nullable=False, unique=True)
    phone: Mapped[str | None] = mapped_column(String(40))
    company_name: Mapped[str | None] = mapped_column(String(200))
    address_line1: Mapped[str | None] = mapped_column(String(200))
    address_line2: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(120))
    region: Mapped[str | None] = mapped_column(String(120))
    postal_code: Mapped[str | None] = mapped_column(String(32))
    country_code: Mapped[str | None] = mapped_column(String(2))
    notes: Mapped[str | None] = mapped_column(Text())
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=CustomerStatus.ACTIVE.value,
        server_default=text("'active'"),
    )

    __table_args__ = (
        CheckConstraint(f"status IN ({_in(CustomerStatus)})", name="status"),
        Index("ix_customer_tenant_status", "tenant_id", "status"),
        Index("ix_customer_tenant_email", "tenant_id", "email"),
    )

    @property
    def is_active(self) -> bool:
        """Check if customer is active (not archived)."""
        return self.status == CustomerStatus.ACTIVE.value
