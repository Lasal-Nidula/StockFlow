"""SQLAlchemy models for sales orders and items."""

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
from sqlalchemy.dialects.postgresql import CITEXT, ENUM as PGENUM
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.sales_orders.enums import SalesOrderStatus
from app.modules.customers.models import Customer
from app.modules.products.models import Product
from app.modules.warehouses.models import Warehouse

def _in(values: Iterable[str]) -> str:
    return ", ".join(f"'{value}'" for value in values)


class SalesOrder(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Sales order for a customer."""

    __tablename__ = "sales_order"

    customer_id: Mapped[UUID] = mapped_column(
        ForeignKey("customer.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    warehouse_id: Mapped[UUID] = mapped_column(
        ForeignKey("warehouse.id", ondelete="RESTRICT"),
        nullable=False,
        index=True,
    )
    sales_order_number: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        unique=True,
    )
    status: Mapped[str] = mapped_column(
        PGENUM(SalesOrderStatus, native_enum=False),
        nullable=False,
        default=SalesOrderStatus.DRAFT.value,
        server_default=text("'draft'"),
    )
    subtotal: Mapped[float] = mapped_column(
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    tax_amount: Mapped[float] = mapped_column(
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    discount_amount: Mapped[float] = mapped_column(
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
    )
    total_amount: Mapped[float] = mapped_column(
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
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
        UniqueConstraint("tenant_id", "sales_order_number", name="uo_so_tenant_number"),
        CheckConstraint(f"status IN ({_in(SalesOrderStatus)})", name="status"),
        Index("so_tenant_status", "tenant_id", "status"),
        Index("so_tenant_customer", "tenant_id", "customer_id"),
        Index("so_tenant_warehouse", "tenant_id", "warehouse_id"),
    )


class SalesOrderItem(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Line item on a sales order."""

    __tablename__ = "sales_order_item"

    sales_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("sales_order.id", ondelete="CASCADE"),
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
    unit_price: Mapped[float] = mapped_column(
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
        
    )
    discount_percentage: Mapped[float] = mapped_column(
        nullable=False,
        default=0.0,
        server_default=text("0.0"),
        
    )
    notes: Mapped[str | None] = mapped_column(Text())

    __table_args__ = (
        UniqueConstraint("tenant_id", "sales_order_id", "product_id", name="uo_so_item_product"),
        CheckConstraint("quantity > 0", name="quantity_positive"),
        CheckConstraint("unit_price >= 0", name="price_nonnegative"),
        CheckConstraint("discount_percentage >= 0", name="discount_nonnegative"),
        CheckConstraint("discount_percentage <= 100", name="discount_max_100"),
        Index("soi_po_tenant", "tenant_id", "sales_order_id"),
        Index("soi_po_product", "tenant_id", "product_id"),
    )


class SalesOrderHistory(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Immutable history of sales order status changes."""

    __tablename__ = "sales_order_history"

    sales_order_id: Mapped[UUID] = mapped_column(
        ForeignKey("sales_order.id", ondelete="CASCADE"),
        nullable=False,
        index=True,
    )
    previous_status: Mapped[str] = mapped_column(
        PGENUM(SalesOrderStatus, native_enum=False),
        nullable=False,
    )
    new_status: Mapped[str] = mapped_column(
        PGENUM(SalesOrderStatus, native_enum=False),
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
        Index("soh_so_tenant", "tenant_id", "sales_order_id"),
        Index("soh_so_status_timestamp", "sales_order_id", "changed_at"),
    )
