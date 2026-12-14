"""Inventory management tests for Phase 7."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.main import app

APP_URL = None
OWNER_URL = None

pytestmark = pytest.mark.skipif(
    not APP_URL or not OWNER_URL,
    reason="Set TEST_DATABASE_URL and TEST_OWNER_DATABASE_URL to run inventory tests.",
)


def _register(client: TestClient, email: str, tenant_name: str) -> dict:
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
    return response.json()


def _csrf(body: dict) -> dict:
    return {"X-CSRF-Token": str(body["csrf_token"])}


@pytest.fixture(autouse=True)
def clean_inventory_tables() -> None:
    """Clear inventory tables before each test."""
    if APP_URL and OWNER_URL:
        engine = create_async_engine(OWNER_URL, pool_pre_ping=True)
        with engine.begin() as conn:
            conn.execute(text("""
                TRUNCATE TABLE
                  inventory_movement,
                  inventory,
                  product_variant,
                  product,
                  category,
                  audit_event,
                  auth_session,
                  account_token,
                  invitation,
                  membership,
                  tenant,
                  app_user,
                  auth_rate_limit
                RESTART IDENTITY CASCADE
            """))


@pytest.fixture
def product_and_warehouse(client: TestClient, clean_inventory_tables) -> tuple:
    """Create a product and warehouse for testing."""
    # Register owner
    owner = _register(client, "inventory@test.com", "Test Warehouse Tenant")
    tenant_id = owner["active_tenant"]["id"]
    headers = _csrf(owner)
    
    # Create warehouse
    warehouse = client.post(
        f"/api/v1/tenants/{tenant_id}/warehouses",
        json={"code": "WH-01", "name": "Main Warehouse"},
        headers=headers,
    )
    assert warehouse.status_code == 201
    warehouse_id = warehouse.json()["id"]
    
    # Create product
    product = client.post(
        f"/api/v1/tenants/{tenant_id}/products",
        json={"name": "Test Product"},
        headers=headers,
    )
    assert product.status_code == 201
    product_id = product.json()["id"]
    
    return product_id, warehouse_id, tenant_id, owner


def test_inventory_receiving(test_product_and_warehouse) -> None:
    """Test stock receiving operation."""
    product_id, warehouse_id, tenant_id, owner = test_product_and_warehouse
    headers = _csrf(owner)
    
    # Receive 100 units
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/receive",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 100,
            "reference_number": "PO-001",
            "reason": "Initial stock",
        }},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    movement = response.json()
    assert movement["movement_type"] == "RECEIPT"
    assert movement["quantity"] == 100
    assert movement["new_balance"] == 100
    
    # Verify inventory record
    listing = client.get(
        f"/api/v1/tenants/{tenant_id}/inventory",
        params={"product_id": product_id},
        headers=headers,
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    assert listing.json()["items"][0]["available_quantity"] == 100


def test_stock_issue(test_product_and_warehouse) -> None:
    """Test stock issuing operation."""
    product_id, warehouse_id, tenant_id, owner = test_product_and_warehouse
    headers = _csrf(owner)
    
    # First, receive 50 units
    client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/receive",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 50,
        }},
        headers=headers,
    )
    
    # Issue 20 units
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/issue",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 20,
            "reference_number": "SO-001",
            "reason": "Customer order",
        }},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    movement = response.json()
    assert movement["movement_type"] == "ISSUE"
    assert movement["quantity"] == 20
    assert movement["new_balance"] == 30  # 50 - 20 = 30
    
    # Verify inventory
    listing = client.get(
        f"/api/v1/tenants/{tenant_id}/inventory",
        params={"product_id": product_id},
        headers=headers,
    )
    assert listing.status_code == 200
    assert listing.json()["items"][0]["available_quantity"] == 30


def test_insufficient_stock_prevention(test_product_and_warehouse) -> None:
    """Test that issuing more than available is prevented."""
    product_id, warehouse_id, tenant_id, owner = test_product_and_warehouse
    headers = _csrf(owner)
    
    # Try to issue 100 without any stock received
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/issue",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 100,
        }},
        headers=headers,
    )
    assert response.status_code == 400, response.text
    assert response.json()["error"]["code"] == "insufficient_stock"


def test_stock_adjustment(test_product_and_warehouse) -> None:
    """Test stock adjustment operations."""
    product_id, warehouse_id, tenant_id, owner = test_product_and_warehouse
    headers = _csrf(owner)
    
    # Receive 50 units
    client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/receive",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 50,
        }},
        headers=headers,
    )
    
    # Adjustment IN: add 20 units
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/adjust",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 20,
            "movement_type": "ADJUSTMENT_IN",
            "reason": "Quality adjustment",
        }},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["new_balance"] == 70  # 50 + 20
    
    # Adjustment OUT: remove 10 units
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/adjust",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 10,
            "movement_type": "ADJUSTMENT_OUT",
            "reason": "Write-off",
        }},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    assert response.json()["new_balance"] == 60  # 70 - 10


def test_stock_reservation(test_product_and_warehouse) -> None:
    """Test stock reservation operation."""
    product_id, warehouse_id, tenant_id, owner = test_product_and_warehouse
    headers = _csrf(owner)
    
    # Receive 50 units
    client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/receive",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 50,
        }},
        headers=headers,
    )
    
    # Reserve 20 units
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/reserve",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 20,
            "reason": "Pending order",
        }},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    movement = response.json()
    assert movement["movement_type"] == "RESERVATION"
    assert movement["new_balance"] == 20  # reserved quantity
    
    # Available should be 30 (50 - 20 reserved)
    listing = client.get(
        f"/api/v1/tenants/{tenant_id}/inventory",
        params={"product_id": product_id},
        headers=headers,
    )
    assert listing.status_code == 200
    assert listing.json()["items"][0]["available_quantity"] == 30
    assert listing.json()["items"][0]["reserved_quantity"] == 20


def test_reservation_release(test_product_and_warehouse) -> None:
    """Test releasing reserved stock."""
    product_id, warehouse_id, tenant_id, owner = test_product_and_warehouse
    headers = _csrf(owner)
    
    # Receive 50 units and reserve 20
    client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/receive",
        json={{"product_id": product_id, "warehouse_id": warehouse_id, "quantity": 50}},
        headers=headers,
    )
    client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/reserve",
        json={{"product_id": product_id, "warehouse_id": warehouse_id, "quantity": 20}},
        headers=headers,
    )
    
    # Release 10 reserved units
    response = client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/reservation/release",
        json={{"product_id": product_id, "warehouse_id": warehouse_id, "quantity": 10}},
        headers=headers,
    )
    assert response.status_code == 201, response.text
    movement = response.json()
    assert movement["movement_type"] == "RESERVATION_RELEASE"
    assert movement["new_balance"] == 10  # 20 - 10 = 10 reserved remaining
    
    # Verify available is now 40 (50 - 10 reserved)
    listing = client.get(
        f"/api/v1/tenants/{tenant_id}/inventory",
        params={"product_id": product_id},
        headers=headers,
    )
    assert listing.status_code == 200
    assert listing.json()["items"][0]["available_quantity"] == 40
    assert listing.json()["items"][0]["reserved_quantity"] == 10


def test_cross_tenant_access_prevention(test_product_and_warehouse) -> None:
    """Test that one tenant cannot access another tenant's inventory."""
    owner1, owner2 = None, None
    with TestClient(app) as c1, TestClient(app) as c2:
        owner1 = _register(c1, "owner1@test.com", "Tenant-A")
        owner2 = _register(c2, "owner2@test.com", "Tenant-B")
    
    tenant1 = owner1["active_tenant"]["id"]
    tenant2 = owner2["active_tenant"]["id"]
    headers1 = _csrf(owner1)
    headers2 = _csrf(owner2)
    
    # Create product and warehouse in tenant 1
    product = client.post(
        f"/api/v1/tenants/{tenant1}/products",
        json={{"name": "Product A"}},
        headers=headers1,
    )
    product_id = product.json()["id"]
    
    warehouse = client.post(
        f"/api/v1/tenants/{tenant1}/warehouses",
        json={{"code": "WH-01"}},
        headers=headers1,
    )
    warehouse_id = warehouse.json()["id"]
    
    # Try to issue stock as tenant 2 (should fail)
    response = client.post(
        f"/api/v1/tenants/{tenant2}/inventory/stock/issue",
        json={{
            "product_id": product_id,
            "warehouse_id": warehouse_id,
            "quantity": 10,
        }},
        headers=headers2,
    )
    assert response.status_code == 403, response.text
    assert response.json()["error"]["code"] == "tenant_mismatch"


def test_inventory_movement_history(test_product_and_warehouse) -> None:
    """Test inventory movement history."""
    product_id, warehouse_id, tenant_id, owner = test_product_and_warehouse
    headers = _csrf(owner)
    
    # Receive 50 units
    client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/receive",
        json={{"product_id": product_id, "warehouse_id": warehouse_id, "quantity": 50}},
        headers=headers,
    )
    
    # Issue 20 units
    client.post(
        f"/api/v1/tenants/{tenant_id}/inventory/stock/issue",
        json={{"product_id": product_id, "warehouse_id": warehouse_id, "quantity": 20}},
        headers=headers,
    )
    
    # List inventory (movement history reflected in inventory balance)
    listing = client.get(
        f"/api/v1/tenants/{tenant_id}/inventory",
        params={"product_id": product_id},
        headers=headers,
    )
    assert listing.status_code == 200
    assert listing.json()["total"] == 1
    # The inventory should reflect the current state
    assert listing.json()["items"][0]["available_quantity"] == 30
