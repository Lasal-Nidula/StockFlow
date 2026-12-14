"""Analytics enums."""

from enum import StrEnum


class DashboardMetric(StrEnum):
    """Key dashboard metrics."""
    TOTAL_PRODUCTS = "total_products"
    TOTAL_INVENTORY_QUANTITY = "total_inventory_quantity"
    TOTAL_INVENTORY_VALUE = "total_inventory_value"
    TOTAL_WAREHOUSES = "total_warehouses"
    TOTAL_SUPPLIERS = "total_suppliers"
    TOTAL_CUSTOMERS = "total_customers"
    TOTAL_SALES = "total_sales"
    PENDING_ORDERS = "pending_orders"
    COMPLETED_ORDERS = "completed_orders"
    LOW_STOCK_PRODUCTS = "low_stock_products"


class SalesTimeframe(StrEnum):
    """Sales analysis timeframes."""
    DAILY = "daily"
    WEEKLY = "weekly"
    MONTHLY = "monthly"
    YEARLY = "yearly"


class OrderStatusGroup(StrEnum):
    """Order status groups for analytics."""
    DRAFT = "draft"
    PENDING = "pending"  # confirmed + processing
    PROCESSING = "processing"
    FULFILLED = "fulfilled"  # partially_fulfilled + received
    CANCELLED = "cancelled"
    RECEIVED = "received"


class ValuationMethod(StrEnum):
    """Inventory valuation methods."""
    AVG_COST = "avg_cost"
    FIFO = "fifo"
    LIFO = "lifo"
