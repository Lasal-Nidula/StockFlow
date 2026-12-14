"""SQLAlchemy models for purchase orders and items."""

from __future__ import annotations
from datetime import datetime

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
from sqlalchemy.dialects.postgresql import ENUM as PGENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.purchases.enums import PurchaseOrderStatus
from app.modules.suppliers.models import Supplier
from app.modules.products.models import Product
from app.modules.warehouses.models import Warehouse


def _in(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class PurchaseOrder(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Purchase order from a supplier."""

    __tablename__ = "purchase_order"

    supplier_id: Mapped[UUID] = mapped_column(
        ForeignKey("supplier.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouse.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    purchase_order_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        unique=True,
    )
    status: Mapped[str] = mapped_column(
        PGENUM(PurchaseOrderStatus, native_enum=False),
        nullable=False,
        default=PurchaseOrderStatus.DRAFT.value,
        server_default=text("'draft'"),
    )
    purchase_date: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )
    notes: Mapped[str | None] = mapped_column(Text())
    include_taxes: Mapped[bool] = mapped_column(
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    include_discounts: Mapped[bool] = mapped_column(
        nullable=False,
        default=False,
        server_default=text("false"),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "purchase_order_number", name="uq_po_tenant_number"),
        CheckConstraint(f"status IN ({_in(PurchaseOrderStatus)})", name="status"),
        Index("ix_po_tenant_status", "tenant_id", "status"),
        Index("ix_po_tenant_supplier", "tenant_id", "supplier_id"),
        Index("ix_po_tenant_warehouse", "tenant_id", "warehouse_id"),
    )


class PurchaseOrderItem(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Line item on a purchase order."""

    __tablename__ = "purchase_order_item"

    purchase_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("purchase_order.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    product_id: Mapped[UUID] = mapped_column(
        ForeignKey("product.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    quantity: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=1,
        server_default=text("1"),
    )
    unit_purchase_price: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    supplier_product_code: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
    )
    notes: Mapped[str | None] = mapped_column(Text())

    __table_args__ = (
        UniqueConstraint("tenant_id", "purchase_order_id", "supplier_product_code", name="uq_po_item_code"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_purchase_price >= 0", name="price_nonnegative"),
        Index("poi_po_tenant", "tenant_id", "purchase_order_id"),
        Index("poi_po_product", "tenant_id", "product_id"),
    )


class PurchaseOrderHistory(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Immutable history of purchase order status changes."""

    __tablename__ = "purchase_order_history"

    purchase_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("purchase_order.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[str] = mapped_column(
        PGENUM(PurchaseOrderStatus, native_enum=False),
        nullable=False,
    )
    new_status: Mapped[str] = mapped_column(
        PGENUM(PurchaseOrderStatus, native_enum=False),
        nullable=False,
    )
    changed_by: Mapped[UUID] = mapped_column(
        ForeignKey("app_user.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    changed_at: Mapped[datetime] = mapped_column(
        nullable=False,
        default=datetime.utcnow,
    )
    reason: Mapped[str | None] = mapped_column(Text())

    __table_args__ = (
        Index("poh_po_tenant", "tenant_id", "purchase_order_id"),
        Index("poh_po_status_timestamp", "purchase_order_id", "changed_at"),
    )
