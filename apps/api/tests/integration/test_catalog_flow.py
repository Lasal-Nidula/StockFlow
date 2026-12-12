"""Database-backed catalogue flow and tenant isolation tests.

Skipped unless both database URLs are configured. The tests exercise the
public API end to end, including RLS-backed tenant scoping and uniqueness.
"""

import asyncio
import os
from collections.abc import Iterator
from typing import cast
from uuid import UUID, uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.main import app

APP_URL = os.getenv("TEST_DATABASE_URL")
OWNER_URL = os.getenv("TEST_OWNER_DATABASE_URL")

pytestmark = pytest.mark.skipif(
    not APP_URL or not OWNER_URL,
    reason="Set TEST_DATABASE_URL and TEST_OWNER_DATABASE_URL to run catalogue tests.",
)

_TRUNCATE = text(
    """
    TRUNCATE TABLE
      audit_event,
      auth_session,
      account_token,
      invitation,
      membership,
      tenant,
      app_user,
      auth_rate_limit
    RESTART IDENTITY CASCADE
    """
)


async def _truncate() -> None:
    assert OWNER_URL is not None
    engine = create_async_engine(OWNER_URL, pool_pre_ping=True)
    async with engine.begin() as connection:
        await connection.execute(_TRUNCATE)
    await engine.dispose()


async def _add_membership(tenant_id: str, user_id: str, role: str) -> None:
    assert OWNER_URL is not None
    engine = create_async_engine(OWNER_URL, pool_pre_ping=True)
    async with engine.begin() as connection:
        await connection.execute(
            text(
                """
                INSERT INTO membership (id, tenant_id, user_id, role, status, joined_at)
                VALUES (:id, :tenant_id, :user_id, :role, 'active', now())
                """
            ),
            {
                "id": uuid4(),
                "tenant_id": UUID(tenant_id),
                "user_id": UUID(user_id),
                "role": role,
            },
        )
    await engine.dispose()


@pytest.fixture
def clean_catalog_tables() -> Iterator[None]:
    asyncio.run(_truncate())
    yield
    asyncio.run(_truncate())


def _register(client: TestClient, email: str, tenant_name: str) -> dict[str, object]:
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "a-long-test-password",
            "display_name": "Test Owner",
            "tenant_name": tenant_name,
        },
    )
    assert response.status_code == 201, response.text
    return cast(dict[str, object], response.json())


def _csrf(body: dict[str, object]) -> dict[str, str]:
    return {"X-CSRF-Token": str(body["csrf_token"])}


def test_catalog_crud_and_cross_tenant_isolation(clean_catalog_tables: None) -> None:
    with TestClient(app) as first, TestClient(app) as second:
        first_body = _register(first, "first@example.com", "First Tenant")
        second_body = _register(second, "second@example.com", "Second Tenant")
        first_tenant = str(first_body["active_tenant"]["id"])  # type: ignore[index]
        second_tenant = str(second_body["active_tenant"]["id"])  # type: ignore[index]
        headers = _csrf(first_body)

        unit = first.post(
            f"/api/v1/tenants/{first_tenant}/units-of-measure",
            json={"code": "ea", "name": "Each", "allows_fraction": False},
            headers=headers,
        )
        assert unit.status_code == 201, unit.text
        assert unit.json()["code"] == "EA"

        category = first.post(
            f"/api/v1/tenants/{first_tenant}/categories",
            json={"name": "Beverages", "slug": "beverages"},
            headers=headers,
        )
        assert category.status_code == 201, category.text
        category_id = category.json()["id"]

        product = first.post(
            f"/api/v1/tenants/{first_tenant}/products",
            json={
                "name": "Orange Juice",
                "description": "Fresh",
                "category_id": category_id,
                "unit_of_measure_id": unit.json()["id"],
            },
            headers=headers,
        )
        assert product.status_code == 201, product.text
        product_id = product.json()["id"]

        variant = first.post(
            f"/api/v1/tenants/{first_tenant}/products/{product_id}/variants",
            json={
                "sku": "OJ-1L",
                "name": "1 litre",
                "barcode": "1234567890123",
                "price_minor": 450,
                "cost_minor": 250,
                "currency": "usd",
            },
            headers=headers,
        )
        assert variant.status_code == 201, variant.text
        assert variant.json()["currency"] == "USD"
        assert variant.json()["is_default"] is True

        duplicate_sku = first.post(
            f"/api/v1/tenants/{first_tenant}/products/{product_id}/variants",
            json={"sku": "OJ-1L", "name": "Duplicate"},
            headers=headers,
        )
        assert duplicate_sku.status_code == 409
        assert duplicate_sku.json()["error"]["code"] == "sku_taken"

        warehouse = first.post(
            f"/api/v1/tenants/{first_tenant}/warehouses",
            json={
                "code": "main",
                "name": "Main Warehouse",
                "country_code": "us",
                "is_default": True,
            },
            headers=headers,
        )
        assert warehouse.status_code == 201, warehouse.text
        assert warehouse.json()["code"] == "MAIN"
        assert warehouse.json()["country_code"] == "US"
        warehouse_id = warehouse.json()["id"]

        location = first.post(
            f"/api/v1/tenants/{first_tenant}/warehouses/{warehouse_id}/locations",
            json={"code": "a-01", "name": "Aisle A", "zone": "Dry"},
            headers=headers,
        )
        assert location.status_code == 201, location.text
        assert location.json()["code"] == "A-01"

        supplier = first.post(
            f"/api/v1/tenants/{first_tenant}/suppliers",
            json={
                "code": "acme",
                "name": "Acme Foods",
                "email": "Orders@Acme.Example",
                "lead_time_days": 5,
            },
            headers=headers,
        )
        assert supplier.status_code == 201, supplier.text
        assert supplier.json()["code"] == "ACME"
        assert supplier.json()["email"] == "orders@acme.example"
        supplier_id = supplier.json()["id"]

        contact = first.post(
            f"/api/v1/tenants/{first_tenant}/suppliers/{supplier_id}/contacts",
            json={"name": "Casey", "email": "casey@acme.example"},
            headers=headers,
        )
        assert contact.status_code == 201, contact.text
        assert contact.json()["is_primary"] is True

        listing = first.get(
            f"/api/v1/tenants/{first_tenant}/products",
            params={"q": "orange"},
        )
        assert listing.status_code == 200
        assert listing.json()["total"] == 1
        assert listing.json()["items"][0]["variant_count"] == 1

        detail = first.get(f"/api/v1/tenants/{first_tenant}/products/{product_id}")
        assert detail.status_code == 200
        assert detail.json()["variants"][0]["sku"] == "OJ-1L"

        # The second tenant cannot reach the first tenant's active tenant path.
        forbidden = second.get(
            f"/api/v1/tenants/{first_tenant}/products/{product_id}",
        )
        assert forbidden.status_code == 403
        assert forbidden.json()["error"]["code"] == "tenant_mismatch"

        # With its own tenant path, the row is invisible even when the ID is known.
        hidden = second.get(
            f"/api/v1/tenants/{second_tenant}/products/{product_id}",
        )
        assert hidden.status_code == 404

        # A cross-tenant category reference is rejected before insert.
        cross_reference = second.post(
            f"/api/v1/tenants/{second_tenant}/products",
            json={"name": "Cross", "category_id": category_id},
            headers=_csrf(second_body),
        )
        assert cross_reference.status_code == 404


def test_uniqueness_is_scoped_per_tenant(clean_catalog_tables: None) -> None:
    with TestClient(app) as first, TestClient(app) as second:
        first_body = _register(first, "first@example.com", "First Tenant")
        second_body = _register(second, "second@example.com", "Second Tenant")
        first_tenant = str(first_body["active_tenant"]["id"])  # type: ignore[index]
        second_tenant = str(second_body["active_tenant"]["id"])  # type: ignore[index]
        first_headers = _csrf(first_body)
        second_headers = _csrf(second_body)

        first_product = first.post(
            f"/api/v1/tenants/{first_tenant}/products",
            json={"name": "Shared SKU"},
            headers=first_headers,
        )
        assert first_product.status_code == 201

        first_variant = first.post(
            f"/api/v1/tenants/{first_tenant}/products/{first_product.json()['id']}/variants",
            json={"sku": "SHARED-SKU", "name": "First"},
            headers=first_headers,
        )
        assert first_variant.status_code == 201

        second_product = second.post(
            f"/api/v1/tenants/{second_tenant}/products",
            json={"name": "Shared SKU"},
            headers=second_headers,
        )
        assert second_product.status_code == 201

        second_variant = second.post(
            f"/api/v1/tenants/{second_tenant}/products/{second_product.json()['id']}/variants",
            json={"sku": "SHARED-SKU", "name": "Second"},
            headers=second_headers,
        )
        assert second_variant.status_code == 201, second_variant.text

        first_warehouse = first.post(
            f"/api/v1/tenants/{first_tenant}/warehouses",
            json={"code": "WH-1", "name": "First"},
            headers=first_headers,
        )
        assert first_warehouse.status_code == 201

        duplicate_warehouse = first.post(
            f"/api/v1/tenants/{first_tenant}/warehouses",
            json={"code": "wh-1", "name": "Duplicate"},
            headers=first_headers,
        )
        assert duplicate_warehouse.status_code == 409
        assert duplicate_warehouse.json()["error"]["code"] == "warehouse_code_taken"

        second_warehouse = second.post(
            f"/api/v1/tenants/{second_tenant}/warehouses",
            json={"code": "WH-1", "name": "Second"},
            headers=second_headers,
        )
        assert second_warehouse.status_code == 201


def test_viewer_can_read_but_cannot_write_catalog(
    clean_catalog_tables: None,
) -> None:
    with TestClient(app) as owner, TestClient(app) as viewer:
        owner_body = _register(owner, "owner@example.com", "Shared Tenant")
        viewer_body = _register(viewer, "viewer@example.com", "Viewer Tenant")
        tenant_id = str(owner_body["active_tenant"]["id"])  # type: ignore[index]
        viewer_id = str(viewer_body["user"]["id"])  # type: ignore[index]

        asyncio.run(_add_membership(tenant_id, viewer_id, "viewer"))

        switched = viewer.post(
            "/api/v1/auth/session/tenant",
            json={"tenant_id": tenant_id},
            headers=_csrf(viewer_body),
        )
        assert switched.status_code == 200, switched.text
        assert switched.json()["active_tenant"]["id"] == tenant_id

        readable = viewer.get(f"/api/v1/tenants/{tenant_id}/products")
        assert readable.status_code == 200

        write = viewer.post(
            f"/api/v1/tenants/{tenant_id}/products",
            json={"name": "Blocked"},
            headers=_csrf(viewer_body),
        )
        assert write.status_code == 403
        assert write.json()["error"]["code"] == "insufficient_role"
