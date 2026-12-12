"""Catalogue schema validation tests."""

import pytest
from pydantic import ValidationError

from app.modules.products.schemas import ProductVariantCreate
from app.modules.suppliers.schemas import SupplierCreate
from app.modules.warehouses.schemas import WarehouseCreate


def test_variant_rejects_negative_amounts() -> None:
    with pytest.raises(ValidationError):
        ProductVariantCreate(sku="SKU-1", name="Variant", price_minor=-1)

    with pytest.raises(ValidationError):
        ProductVariantCreate(sku="SKU-1", name="Variant", cost_minor=-1)


def test_variant_rejects_invalid_currency() -> None:
    with pytest.raises(ValidationError):
        ProductVariantCreate(sku="SKU-1", name="Variant", currency="US")


def test_warehouse_validates_country_code() -> None:
    with pytest.raises(ValidationError):
        WarehouseCreate(code="WH-1", name="Main", country_code="USA")


def test_supplier_rejects_negative_lead_time() -> None:
    with pytest.raises(ValidationError):
        SupplierCreate(code="SUP-1", name="Supplier", lead_time_days=-1)
