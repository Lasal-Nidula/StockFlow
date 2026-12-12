"""Catalogue lifecycle enums."""

from enum import StrEnum


class CatalogStatus(StrEnum):
    """Lifecycle state for catalogue records that can be archived."""

    ACTIVE = "active"
    ARCHIVED = "archived"


class ProductStatus(StrEnum):
    """Lifecycle state of a product."""

    ACTIVE = "active"
    ARCHIVED = "archived"


class VariantStatus(StrEnum):
    """Lifecycle state of a product variant."""

    ACTIVE = "active"
    ARCHIVED = "archived"


class CategoryStatus(StrEnum):
    """Lifecycle state of a category."""

    ACTIVE = "active"
    ARCHIVED = "archived"
