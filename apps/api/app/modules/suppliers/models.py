"""SQLAlchemy models for the supplier directory and contacts."""

from __future__ import annotations

from collections.abc import Iterable
from uuid import UUID

from sqlalchemy import (
    Boolean,
    CheckConstraint,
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
from app.modules.suppliers.enums import SupplierStatus


def _in(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Supplier(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Tenant-scoped supplier directory entry."""

    __tablename__ = "supplier"

    code: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str | None] = mapped_column(CITEXT())
    phone: Mapped[str | None] = mapped_column(String(40))
    website: Mapped[str | None] = mapped_column(String(255))
    address_line1: Mapped[str | None] = mapped_column(String(200))
    address_line2: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(120))
    region: Mapped[str | None] = mapped_column(String(120))
    postal_code: Mapped[str | None] = mapped_column(String(32))
    country_code: Mapped[str | None] = mapped_column(String(2))
    payment_terms: Mapped[str | None] = mapped_column(String(120))
    lead_time_days: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=SupplierStatus.ACTIVE.value,
        server_default=text("'active'"),
    )
    notes: Mapped[str | None] = mapped_column(Text())

    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_supplier_tenant_id"),
        UniqueConstraint("tenant_id", "code", name="uq_supplier_tenant_code"),
        CheckConstraint(f"status IN ({_in(SupplierStatus)})", name="status"),
        CheckConstraint("lead_time_days >= 0", name="lead_time_nonnegative"),
        CheckConstraint(
            "country_code IS NULL OR country_code ~ '^[A-Z]{2}$'",
            name="country_code_format",
        ),
        Index("ix_supplier_tenant_status", "tenant_id", "status"),
    )


class SupplierContact(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Contact person associated with a supplier."""

    __tablename__ = "supplier_contact"

    supplier_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    email: Mapped[str | None] = mapped_column(CITEXT())
    phone: Mapped[str | None] = mapped_column(String(40))
    title: Mapped[str | None] = mapped_column(String(120))
    is_primary: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "supplier_id"],
            ["supplier.tenant_id", "supplier.id"],
            name="fk_supplier_contact_tenant_supplier",
            ondelete="CASCADE",
        ),
        Index(
            "uq_supplier_contact_primary",
            "supplier_id",
            unique=True,
            postgresql_where=text("is_primary"),
        ),
        Index("ix_supplier_contact_tenant_supplier", "tenant_id", "supplier_id"),
    )
