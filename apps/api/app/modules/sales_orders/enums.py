"""Sales order lifecycle enums."""

from enum import StrEnum


class SalesOrderStatus(StrEnum):
    """Lifecycle state of a sales order."""
    DRAFT = "draft"
    CONFIRMED = "confirmed"
    PROCESSING = "processing"
    PARTIALLY_FULFILLED = "partially_fulfilled"
    FULFILLED = "fulfilled"
    CANCELLED = "cancelled"


class OrderItemStatus(StrEnum):
    """Line item status."""
    ACTIVE = "active"
    CANCELLED = "cancelled"
