"""SQLAlchemy models for products, variants, categories, and units."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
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
from sqlalchemy.dialects.postgresql import CITEXT, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.models.mixins import TenantScopedMixin, TimestampMixin, UUIDPrimaryKeyMixin
from app.modules.products.enums import CategoryStatus, ProductStatus, VariantStatus


def _in(values: Any) -> str:
    return ", ".join(f"'{value}'" for value in values)


class UnitOfMeasure(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Tenant-defined unit of measure used by products."""

    __tablename__ = "unit_of_measure"

    code: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    name: Mapped[str] = mapped_column(String(80), nullable=False)
    allows_fraction: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=True,
        server_default=text("true"),
    )

    __table_args__ = (UniqueConstraint("tenant_id", "code", name="uq_unit_of_measure_tenant_code"),)


class Category(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Tenant-scoped product category, optionally nested one or more levels."""

    __tablename__ = "category"

    parent_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("category.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    slug: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    description: Mapped[str | None] = mapped_column(Text())
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=CategoryStatus.ACTIVE.value,
        server_default=text("'active'"),
    )
    sort_order: Mapped[int] = mapped_column(
        Integer(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "slug", name="uq_category_tenant_slug"),
        CheckConstraint(f"status IN ({_in(CategoryStatus)})", name="status"),
        Index("ix_category_tenant_parent", "tenant_id", "parent_id"),
    )


class Product(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Tenant-scoped product that owns one or more variants."""

    __tablename__ = "product"

    category_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("category.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    unit_of_measure_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("unit_of_measure.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text())
    brand: Mapped[str | None] = mapped_column(String(120), nullable=True)
    image_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=ProductStatus.ACTIVE.value,
        server_default=text("'active'"),
    )

    __table_args__ = (
        UniqueConstraint("tenant_id", "name", name="uq_product_tenant_name"),
        UniqueConstraint("tenant_id", "id", name="uq_product_tenant_id"),
        CheckConstraint(f"status IN ({_in(ProductStatus)})", name="status"),
        Index("ix_product_tenant_status", "tenant_id", "status"),
        Index("ix_product_tenant_category", "tenant_id", "category_id"),
    )


class ProductVariant(UUIDPrimaryKeyMixin, TenantScopedMixin, TimestampMixin, Base):
    """Sellable or stockable variant of a product."""

    __tablename__ = "product_variant"

    product_id: Mapped[UUID] = mapped_column(nullable=False, index=True)
    sku: Mapped[str] = mapped_column(CITEXT(), nullable=False)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    barcode: Mapped[str | None] = mapped_column(CITEXT(), nullable=True)
    price_minor: Mapped[int] = mapped_column(
        BigInteger(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    cost_minor: Mapped[int] = mapped_column(
        BigInteger(),
        nullable=False,
        default=0,
        server_default=text("0"),
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        default="USD",
        server_default=text("'USD'"),
    )
    attributes: Mapped[dict[str, Any]] = mapped_column(
        JSONB(),
        nullable=False,
        default=dict,
        server_default=text("'{}'::jsonb"),
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean(),
        nullable=False,
        default=False,
        server_default=text("false"),
    )
    status: Mapped[str] = mapped_column(
        String(16),
        nullable=False,
        default=VariantStatus.ACTIVE.value,
        server_default=text("'active'"),
    )

    __table_args__ = (
        ForeignKeyConstraint(
            ["tenant_id", "product_id"],
            ["product.tenant_id", "product.id"],
            name="fk_product_variant_tenant_product",
            ondelete="CASCADE",
        ),
        UniqueConstraint("tenant_id", "sku", name="uq_product_variant_tenant_sku"),
        CheckConstraint("price_minor >= 0", name="price_nonnegative"),
        CheckConstraint("cost_minor >= 0", name="cost_nonnegative"),
        CheckConstraint("currency ~ '^[A-Z]{3}$'", name="currency_format"),
        CheckConstraint(f"status IN ({_in(VariantStatus)})", name="status"),
        Index(
            "uq_product_variant_barcode",
            "tenant_id",
            "barcode",
            unique=True,
            postgresql_where=text("barcode IS NOT NULL"),
        ),
        Index(
            "uq_product_variant_default",
            "product_id",
            unique=True,
            postgresql_where=text("is_default"),
        ),
        Index("ix_product_variant_tenant_product", "tenant_id", "product_id"),
    )
