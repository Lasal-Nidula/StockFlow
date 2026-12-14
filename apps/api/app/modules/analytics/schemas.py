"""Analytics request and response schemas."""

from datetime import datetime
from decimal import Decimal
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.analytics.enums import DashboardMetric, SalesTimeframe, OrderStatusGroup, ValuationMethod


class DashboardOverviewResponse(BaseModel):
    """Overall dashboard metrics."""
    model_config = ConfigDict(from_attributes=True)

    total_products: int
    total_inventory_quantity: int
    total_inventory_value: Decimal
    total_warehouses: int
    total_suppliers: int
    total_customers: int
    total_sales: Decimal
    pending_orders: int
    completed_orders: int
    low_stock_products: int


class SalesAnalyticsResponse(BaseModel):
    """Sales analytics by timeframe."""
    model_config = ConfigDict(from_attributes=True)

    timeframe: SalesTimeframe
    period_start: datetime
    period_end: datetime
    total_revenue: Decimal
    order_count: int
    average_order_value: Decimal
    top_products: list[dict]
    sales_trend: str  # "increasing", "decreasing", "stable"


class InventoryAnalyticsResponse(BaseModel):
    """Inventory analytics summary."""
    model_config = ConfigDict(from_attributes=True)

    total_stock_quantity: int
    inventory_valuation: Decimal
    valuation_method: ValuationMethod
    low_stock_products: int
    out_of_stock_products: int
    stock_by_warehouse: list[dict]
    fast_moving_products: list[dict]
    slow_moving_products: list[dict]


class PurchaseAnalyticsResponse(BaseModel):
    """Purchase analytics summary."""
    model_config = ConfigDict(from_attributes=True)

    total_purchase_value: Decimal
    pending_purchase_orders: int
    completed_purchase_orders: int
    purchase_trend: str  # "increasing", "decreasing", "stable"
    supplier_performance: list[dict]
    most_purchased_products: list[dict]


class OrderAnalyticsResponse(BaseModel):
    """Order status distribution and metrics."""
    model_config = ConfigDict(from_attributes=True)

    total_orders: int
    status_distribution: dict  # {status: count}
    pending_orders: int
    processing_orders: int
    completed_orders: int
    cancelled_orders: int
    average_order_value: Decimal
    recent_orders: list[dict]


class RecentActivityResponse(BaseModel):
    """Recent business activities."""
    model_config = ConfigDict(from_attributes=True)

    activities: list[dict]
    total_activities: int
    latest_activity: dict | None


class AnalyticsQueryParams(BaseModel):
    """Common query parameters for analytics endpoints."""
    model_config = ConfigDict(extra="forbid")

    start_date: datetime | None = Field(
        default=None, description="Start date for filtering"
    )
    end_date: datetime | None = Field(
        default=None, description="End date for filtering"
    )
    timeframe: SalesTimeframe | None = Field(
        default=None, description="Predefined timeframe"
    )
    warehouse_id: UUID | None = Field(
        default=None, description="Warehouse filter"
    )
    supplier_id: UUID | None = Field(
        default=None, description="Supplier filter"
    )
    customer_id: UUID | None = Field(
        default=None, description="Customer filter"
    )
