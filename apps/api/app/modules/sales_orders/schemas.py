"""Request and response contracts for sales orders."""

from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, PositiveFloat

from app.modules.customers.enums import CustomerStatus
from app.modules.sales_orders.enums import SalesOrderStatus
from app.modules.products.models import Product


class SalesOrderItemCreate(BaseModel):
    """Create a sales order line item."""
    model_config = ConfigDict(extra="forbid")

    product_id: UUID = Field(..., ..., description="Product ID")
    quantity: PositiveFloat = Field(..., ge=1, description="Quantity ordered")
    unit_price: PositiveFloat = Field(..., ge=0, description="Price per unit")
    discount_percentage: PositiveFloat = Field(
        default=0.0, ge=0, le=100, description="Discount percentage"
    )
    notes: str | None = Field(default=None, max_length=500, description="Item notes")


class SalesOrderItemResponse(BaseModel):
    """Sales order line item response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    product_id: UUID
    product_name: str
    quantity: PositiveFloat
    unit_price: PositiveFloat
    discount_percentage: PositiveFloat
    notes: str | None
    status: str
    subtotal: PositiveFloat


class SalesOrderCreate(BaseModel):
    """Create a sales order."""
    model_config = ConfigDict(extra="forbid")

    customer_id: UUID = Field(..., ..., description="Customer ID")
    warehouse_id: UUID = Field(..., ..., description="Warehouse ID")
    sales_order_number: str = Field(
        ..., max_length=32, pattern="^[A-Za-z0-9._-]+$",
        description="Unique sales order number"
    )
    purchase_date: datetime = Field(default_factory=datetime.utcnow, description="Order date")
    notes: str | None = Field(default=None, max_length=1000, description="Order notes")
    include_taxes: bool = Field(default=True, description="Include taxes")
    include_discounts: bool = Field(default=False, description="Include discounts")
    items: list[SalesOrderItemCreate] = Field(..., ..., description="Order line items")


class SalesOrderUpdate(BaseModel):
    """Update a sales order."""
    model_config = ConfigDict(extra="forbid")

    status: SalesOrderStatus | None = None
    notes: str | None = Field(default=None, max_length=1000)
    include_taxes: bool | None = None
    include_discounts: bool | None = None


class SalesOrderResponse(BaseModel):
    """Sales order response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    sales_order_number: str
    customer_id: UUID
    customer_name: str
    warehouse_id: UUID
    warehouse_name: str
    status: SalesOrderStatus
    purchase_date: datetime
    subtotal: PositiveFloat
    tax_amount: PositiveFloat | None = None
    discount_amount: PositiveFloat | None = None
    total_amount: PositiveFloat
    items: list[SalesOrderItemResponse]
    notes: str | None
    created_at: datetime
    updated_at: datetime


class PaginatedSalesOrders(BaseModel):
    """Paginated sales orders."""
    items: list[SalesOrderResponse]
    total: int
    limit: int
    offset: int
