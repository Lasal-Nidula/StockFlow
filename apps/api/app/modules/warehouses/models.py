"""SQLAlchemy models for warehouses and storage locations."""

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
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import CITEXT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.warehouses.enums import StorageLocationStatus, WarehouseStatus


def _in(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Warehouse(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Physical warehouse belonging to a tenant."""

    __tablename__ = "warehouse"

    code: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    address_line1: Mapped[str | None] = mapped_column(String(200))
    address_line2: Mapped[str | None] = mapped_column(String(200))
    city: Mapped[str | None] = mapped_column(String(120))
    region: Mapped[str | None] = mapped_column(String(120))
    postal_code: Mapped[str | None] = mapped_column(String(32))
    country_code: Mapped[str | None] = mapped_column(String(2))
    timezone: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        default="UTC",
        server_default=text("'UTC'"),
    )
    capacity: Mapped[int | None] = mapped_column(
        Integer(),
        nullable=True,
        default=None,
        server_default=text("NULL"),
    )  # Maximum storage capacity in square feet
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=WarehouseStatus.ACTIVE.value,
        server_default=text("'active'"),
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "id", name="uq_warehouse_tenant_id"),
        UniqueConstraint("tenant_id", "code", name="uq_warehouse_tenant_code"),
        CheckConstraint(f"status IN ({_in(WarehouseStatus)})", name="status"),
        CheckConstraint(
            "country_code IS NULL OR country_code ~ '^[A-Z]{2}$'",
            name="country_code_format",
        ),
        Index(
            "uq_warehouse_default",
            "tenant_id",
            unique=True,
            postgresql_where=text("is_default"),
        ),
        Index("ix_warehouse_tenant_status", "tenant_id", "status"),
        Index("ix_warehouse_tenant_capacity", "tenant_id", "capacity"),
    )


class StorageLocation(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Physical storage location within a warehouse."""

    __tablename__ = "storage_location"

    warehouse_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    code: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    zone: Mapped[str | None] = mapped_column(String(64))
    aisle: Mapped[str | None] = mapped_column(String(64))
    rack: Mapped[str | None] = mapped_column(String(64))
    bin: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=StorageLocationStatus.ACTIVE.value,
        server_default=text("'active'"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "warehouse_id"],
            ["warehouse.tenant_id", "warehouse.id"],
            name="fk_storage_location_tenant_warehouse",
            ondelete="CASCADE",
        ),
        UniqueConstraint(
            "tenant_id",
            "warehouse_id",
            "code",
            name="uq_storage_location_tenant_warehouse_code",
        ),
        CheckConstraint(f"status IN ({_in(StorageLocationStatus)})", name="status"),
        Index("ix_storage_location_tenant_warehouse", "tenant_id", "warehouse_id"),
    )
