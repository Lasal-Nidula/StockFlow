"""Inventory management module for StockFlow."""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import (
    Boolean,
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
from sqlalchemy.dialects.postgresql import CITEXT, ENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin
from app.modules.warehouses.enums import WarehouseStatus
from app.modules.products.enums import ProductStatus, VariantStatus


def _in(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class Inventory(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Tenant-specific inventory balance for a product in a warehouse."""

    __tablename__ = "inventory"

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("product.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouse.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    available_quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    reserved_quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    reorder_level: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    track_serial_numbers: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "product_id", "warehouse_id", name="uq_inventory_tenant_product_warehouse"),
        CheckConstraint("available_quantity >= 0", name="available_nonnegative"),
        CheckConstraint("reserved_quantity >= 0", name="reserved_nonnegative"),
        CheckConstraint("reorder_level >= 0", name="reorder_nonnegative"),
        Index("ix_inventory_tenant_product", "tenant_id", "product_id"),
        Index("ix_inventory_tenant_warehouse", "tenant_id", "warehouse_id"),
        Index("ix_inventory_warehouse_available", "warehouse_id", "available_quantity"),
        Index("ix_inventory_warehouse_reorder", "warehouse_id", "reorder_level"),
    )


class InventoryMovement(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Immutable ledger record of all inventory movements.

    Every stock change creates exactly one row here. Records are never overwritten
    or deleted. The balance is derived by summing movements per (tenant, product, warehouse).
    """

    __tablename__ = "inventory_movement"

    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("product.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouse.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    movement_type: Mapped[str] = mapped_column(
        ENUM(
            "RECEIPT",
            "ISSUE",
            "ADJUSTMENT_IN",
            "ADJUSTMENT_OUT",
            "TRANSFER_IN",
            "TRANSFER_OUT",
            "RESERVATION",
            "RESERVATION_RELEASE",
            name="movement_type_enum",
        ),
        nullable=False,
    )
    quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
    )
    previous_balance: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    new_balance: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    reference_number: Mapped[str | None] = mapped_column(
        String(128),
        nullable=True,
    )
    reason: Mapped[str | None] = mapped_column(
        Text(),
        nullable=True,
    )
    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )

    __table_args__ = (
        CheckConstraint("quantity != 0", name="movement_nonzero"),
        Index("ix_inventory_movement_tenant_product_warehouse", "tenant_id", "product_id", "warehouse_id"),
        Index("ix_inventory_movement_type", "movement_type"),
        Index("ix_inventory_movement_timestamp", "created_at"),
    )