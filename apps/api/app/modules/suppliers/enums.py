"""Supplier lifecycle enums."""

from enum import StrEnum


class SupplierStatus(StrEnum):
    """Lifecycle state of a supplier."""

    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"
