"""Warehouse lifecycle enums."""

from enum import StrEnum


class WarehouseStatus(StrEnum):
    """Lifecycle state of a warehouse."""

    ACTIVE = "active"
    INACTIVE = "inactive"


class StorageLocationStatus(StrEnum):
    """Lifecycle state of a storage location."""

    ACTIVE = "active"
    INACTIVE = "inactive"
