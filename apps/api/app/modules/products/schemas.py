"""Request and response contracts for catalogue products."""

from datetime import datetime
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.products.enums import CategoryStatus, ProductStatus, VariantStatus

CODE_PATTERN = r"^[A-Za-z0-9._-]+$"
CURRENCY_PATTERN = r"^[A-Za-z]{3}$"


class UnitOfMeasureCreate(BaseModel):
    """Create a tenant unit of measure."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=20, pattern=CODE_PATTERN)
    name: str = Field(min_length=1, max_length=80)
    allows_fraction: bool = False
    is_active: bool = True


class UnitOfMeasureUpdate(BaseModel):
    """Patch a tenant unit of measure."""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=1, max_length=20, pattern=CODE_PATTERN)
    name: str | None = Field(default=None, min_length=1, max_length=80)
    allows_fraction: bool | None = None
    is_active: bool | None = None


class UnitOfMeasureResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    allows_fraction: bool
    is_active: bool
    created_at: datetime
    updated_at: datetime


class CategoryCreate(BaseModel):
    """Create a product category."""

    model_config = ConfigDict(extra="forbid")

    parent_id: UUID | None = None
    name: str = Field(min_length=1, max_length=120)
    slug: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    sort_order: int = Field(default=0, ge=0)


class CategoryUpdate(BaseModel):
    """Patch a product category."""

    model_config = ConfigDict(extra="forbid")

    parent_id: UUID | None = None
    name: str | None = Field(default=None, min_length=1, max_length=120)
    slug: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=4000)
    status: CategoryStatus | None = None
    sort_order: int | None = Field(default=None, ge=0)


class CategoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    parent_id: UUID | None
    name: str
    slug: str
    description: str | None
    status: CategoryStatus
    sort_order: int
    created_at: datetime
    updated_at: datetime


class ProductCreate(BaseModel):
    """Create a product without variants."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    brand: str | None = None
    category_id: UUID | None = None
    unit_of_measure_id: UUID | None = None


class ProductUpdate(BaseModel):
    """Patch a product."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=8000)
    brand: str | None = None
    category_id: UUID | None = None
    unit_of_measure_id: UUID | None = None
    status: ProductStatus | None = None


class ProductVariantCreate(BaseModel):
    """Create a product variant."""

    model_config = ConfigDict(extra="forbid")

    sku: str = Field(min_length=1, max_length=64)
    name: str = Field(min_length=1, max_length=200)
    barcode: str | None = Field(default=None, max_length=64)
    price_minor: int = Field(default=0, ge=0)
    cost_minor: int = Field(default=0, ge=0)
    currency: str = Field(default="USD", pattern=CURRENCY_PATTERN)
    attributes: dict[str, Any] = Field(default_factory=dict)
    is_default: bool = False


class ProductVariantUpdate(BaseModel):
    """Patch a product variant."""

    model_config = ConfigDict(extra="forbid")

    sku: str | None = Field(default=None, min_length=1, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    barcode: str | None = Field(default=None, max_length=64)
    price_minor: int | None = Field(default=None, ge=0)
    cost_minor: int | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, pattern=CURRENCY_PATTERN)
    attributes: dict[str, Any] | None = None
    is_default: bool | None = None
    status: VariantStatus | None = None


class ProductVariantResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    sku: str
    name: str
    barcode: str | None
    price_minor: int
    cost_minor: int
    currency: str
    attributes: dict[str, Any]
    is_default: bool
    status: VariantStatus
    created_at: datetime
    updated_at: datetime


class ProductResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    category_id: UUID | None
    unit_of_measure_id: UUID | None
    brand: str | None
    name: str
    description: str | None
    status: ProductStatus
    variant_count: int = 0
    created_at: datetime
    updated_at: datetime


class ProductDetailResponse(ProductResponse):
    variants: list[ProductVariantResponse] = Field(default_factory=list)
    image_url: str | None = None


class PaginatedUnitsOfMeasure(BaseModel):
    items: list[UnitOfMeasureResponse]
    total: int
    limit: int
    offset: int


class PaginatedCategories(BaseModel):
    items: list[CategoryResponse]
    total: int
    limit: int
    offset: int


class PaginatedProducts(BaseModel):
    items: list[ProductResponse]
    total: int
    limit: int
    offset: int


class PaginatedProductVariants(BaseModel):
    items: list[ProductVariantResponse]
    total: int
    limit: int
    offset: int
