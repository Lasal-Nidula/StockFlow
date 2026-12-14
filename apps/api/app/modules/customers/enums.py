"""Customer enums."""

from enum import StrEnum


class CustomerStatus(StrEnum):
    """Lifecycle state of a customer."""
    ACTIVE = "active"
    INACTIVE = "inactive"
    ARCHIVED = "archived"
