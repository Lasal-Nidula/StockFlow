"""Request and response contracts for purchase orders."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PositiveDecimal

from app.modules.suppliers.enums import SupplierStatus
from app.modules.warehouses.enums import WarehouseStatus
from app.modules.purchases.enums import PurchaseOrderStatus


CODE_PATTERN = r"^[A-Za-z0-9._-]+$"


class PurchaseOrderItemCreate(BaseModel):
    """Create a purchase order line item."""
    model_config = ConfigDict(extra="forbid")

    product_id: UUID = Field(..., ..., description="Product ID")
    quantity: PositiveDecimal = Field(..., ge=1, description="Quantity ordered")
    unit_purchase_price: PositiveDecimal = Field(..., ge=0, description="Price per unit in minor units")
    supplier_product_code: str | None = Field(default=None, max_length=64, description="Supplier's product code")
    notes: str | None = Field(default=None, max_length=500, description="Item notes")


class PurchaseOrderItemResponse(BaseModel):
    """Purchase order line item response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    product_name: str
    quantity: PositiveDecimal
    unit_purchase_price: PositiveDecimal
    supplier_product_code: str | None
    notes: str | None
    status: str
    subtotal: PositiveDecimal


class PurchaseOrderCreate(BaseModel):
    """Create a purchase order."""
    model_config = ConfigDict(extra="forbid")

    supplier_id: UUID = Field(..., ..., description="Supplier ID")
    warehouse_id: UUID = Field(..., ..., description="Warehouse ID")
    purchase_order_number: str = Field(
        ..., max_length=32, pattern=CODE_PATTERN, description="Unique purchase order number"
    )
    purchase_date: datetime = Field(default_factory=datetime.utcnow, description "Purchase date")
    notes: str | None = Field(default=None, max_length=1000, description="Purchase notes")
    include_taxes: bool = Field(default=True, description="Include taxes")
    include_discounts: bool = Field(default=False, description="Include discounts")


class PurchaseOrderUpdate(BaseModel):
    """Patch a purchase order."""
    model_config = ConfigDict(extra="forbid")

    status: PurchaseOrderStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)
    include_taxes: bool | None = None
    include_discounts: bool | None = None


class PurchaseOrderResponse(BaseModel):
    """Purchase order response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    purchase_order_number: str
    supplier_id: UUID
    supplier_name: str
    warehouse_id: UUID
    warehouse_name: str
    status: PurchaseOrderStatus
    purchase_date: datetime
    subtotal: PositiveDecimal
    tax_amount: PositiveDecimal | None = None
    discount_amount: PositiveDecimal | None = None
    total_amount: PositiveDecimal
    items: list[PurchaseOrderItemResponse]
    notes: str | None
    created_at: datetime
    updated_at: datetime


class PaginatedPurchaseOrders(BaseModel):
    """Paginated purchase orders."""
    items: list[PurchaseOrderResponse]
    total: int
    limit: int
    offset: int
