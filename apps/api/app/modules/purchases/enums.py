"""Purchase lifecycle enums."""

from enum import StrEnum


class PurchaseOrderStatus(StrEnum):
    """Lifecycle state of a purchase order."""
    DRAFT = "draft"
    SUBMITTED = "submitted"
    APPROVED = "approved"
    PARTIALLY_RECEIVED = "partially_received"
    RECEIVED = "received"
    CANCELLED = "cancelled"


class PurchaseOrderItemStatus(StrEnum):
    """Line item status."""
    ACTIVE = "active"
    CANCELLED = "cancelled"
