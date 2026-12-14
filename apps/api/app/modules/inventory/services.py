"""Inventory use cases: stock operations, reservations, transfers, and movements."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import (
    ConflictError,
    NotFoundError,
    BadRequestError,
    ForbiddenError,
)
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.common.authorization import require_tenant_permission
from app.modules.inventory.__init__ import Inventory, InventoryMovement
from app.modules.products.enums import ProductStatus, VariantStatus
from app.modules.warehouses.enums import WarehouseStatus
from app.modules.warehouses.models import Warehouse
from app.modules.inventory.__init__ import Inventory, InventoryMovement
from app.modules.inventory.schemas import (
    InventoryResponse,
    InventoryMovementResponse,
    StockReceiveRequest,
    StockIssueRequest,
    StockAdjustmentRequest,
    StockReservationRequest,
    StockReservationReleaseRequest,
    TransferCreateRequest,
    TransferStatus,
)
from app.modules.products.repositories import ProductRepository
from app.modules.warehouses.repositories import WarehouseRepository


class InventoryService:
    """Tenant-scoped inventory operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._products = ProductRepository(session)
        self._warehouses = WarehouseRepository(session) if 'WarehouseRepository' in dir() else None
        self._inventory = Inventory
        self._movements = InventoryMovement
        self._audit = AuditService()

    async def _get_inventory(
        self, tenant_id: UUID, product_id: UUID, warehouse_id: UUID
    ) -> Inventory:
        result = await self._session.execute(
            select(Inventory).where(
                Inventory.tenant_id == tenant_id,
                Inventory.product_id == product_id,
                Inventory.warehouse_id == warehouse_id,
            )
        )
        inventory = result.scalar_one_or_none()
        if inventory is None:
            # Create auto-inventory record
            inventory = Inventory(
                tenant_id=tenant_id,
                product_id=product_id,
                warehouse_id=warehouse_id,
                available_quantity=0,
                reserved_quantity=0,
                reorder_level=0,
            )
            self._session.add(inventory)
            await self._session.flush()
        return inventory

    async def receive_stock(
        self,
        auth: AuthContext,
        product_id: UUID,
        warehouse_id: UUID,
        quantity: int,
        reference_number: str | None = None,
        reason: str | None = None,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> InventoryMovement:
        """Receive stock into warehouse."""
        tenant_id = auth.tenant.id
        await self._validate_product_warehouse(tenant_id, product_id, warehouse_id)
        inventory = await self._get_inventory(tenant_id, product_id, warehouse_id)

        previous_balance = inventory.available_quantity
        new_balance = previous_balance + quantity
        inventory.available_quantity = new_balance

        movement = InventoryMovement(
            tenant_id=tenant_id,
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type="RECEIPT",
            quantity=quantity,
            previous_balance=previous_balance,
            new_balance=new_balance,
            reference_number=reference_number,
            reason=reason,
            user_id=auth.user.id,
        )
        self._session.add(movement)
        await self._audit.record(
            "inventory.receipt",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="inventory",
            target_id=inventory.id,
            metadata={"product_id": str(product_id), "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return movement

    async def issue_stock(
        self,
        auth: AuthContext,
        product_id: UUID,
        warehouse_id: UUID,
        quantity: int,
        reference_number: str | None = None,
        reason: str | None = None,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> InventoryMovement:
        """Issue stock from warehouse."""
        tenant_id = auth.tenant.id
        await self._validate_product_warehouse(tenant_id, product_id, warehouse_id)
        inventory = await self._get_inventory(tenant_id, product_id, warehouse_id)

        if inventory.available_quantity < quantity:
            raise BadRequestError(
                "Insufficient available stock.",
                code="insufficient_stock",
            )

        previous_balance = inventory.available_quantity
        new_balance = previous_balance - quantity
        inventory.available_quantity = new_balance

        movement = InventoryMovement(
            tenant_id=tenant_id,
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type="ISSUE",
            quantity=quantity,
            previous_balance=previous_balance,
            new_balance=new_balance,
            reference_number=reference_number,
            reason=reason,
            user_id=auth.user.id,
        )
        self._session.add(movement)
        await self._audit.record(
            "inventory.issue",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="inventory",
            target_id=inventory.id,
            metadata={"product_id": str(product_id), "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return movement

    async def adjust_stock(
        self,
        auth: AuthContext,
        product_id: UUID,
        warehouse_id: UUID,
        quantity: int,
        movement_type: str,
        reference_number: str | None = None,
        reason: str | None = None,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> InventoryMovement:
        """Adjust stock (in or out)."""
        tenant_id = auth.tenant.id
        await self._validate_product_warehouse(tenant_id, product_id, warehouse_id)
        inventory = await self._get_inventory(tenant_id, product_id, warehouse_id)

        if movement_type == "ADJUSTMENT_IN":
            previous_balance = inventory.available_quantity
            new_balance = previous_balance + quantity
            inventory.available_quantity = new_balance
        elif movement_type == "ADJUSTMENT_OUT":
            if inventory.available_quantity < quantity:
                raise BadRequestError(
                    "Insufficient available stock for adjustment out.",
                    code="insufficient_stock",
                )
            previous_balance = inventory.available_quantity
            new_balance = previous_balance - quantity
            inventory.available_quantity = new_balance
        else:
            raise BadRequestError(
                "Invalid movement type.",
                code="invalid_movement_type",
            )

        movement = InventoryMovement(
            tenant_id=tenant_id,
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type=movement_type,
            quantity=abs(quantity),
            previous_balance=previous_balance,
            new_balance=new_balance,
            reference_number=reference_number,
            reason=reason,
            user_id=auth.user.id,
        )
        self._session.add(movement)
        await self._audit.record(
            "inventory.adjustment",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="inventory",
            target_id=inventory.id,
            metadata={"product_id": str(product_id), "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return movement

    async def reserve_stock(
        self,
        auth: AuthContext,
        product_id: UUID,
        warehouse_id: UUID,
        quantity: int,
        reference_number: str | None = None,
        reason: str | None = None,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> InventoryMovement:
        """Reserve stock for pending order."""
        tenant_id = auth.tenant.id
        await self._validate_product_warehouse(tenant_id, product_id, warehouse_id)
        inventory = await self._get_inventory(tenant_id, product_id, warehouse_id)

        if inventory.available_quantity < quantity:
            raise BadRequestError(
                "Insufficient available stock for reservation.",
                code="insufficient_stock",
            )

        if inventory.reserved_quantity + quantity > inventory.available_quantity + inventory.reserved_quantity:
            # Check if total stock (available + reserved) is enough
            pass  # Will be validated below

        # Check total stock
        total_stock = inventory.available_quantity + inventory.reserved_quantity
        if total_stock < quantity:
            raise BadRequestError(
                "Insufficient total stock (available + reserved).",
                code="insufficient_stock",
            )

        previous_reserved = inventory.reserved_quantity
        inventory.reserved_quantity += quantity

        movement = InventoryMovement(
            tenant_id=tenant_id,
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type="RESERVATION",
            quantity=quantity,
            previous_balance=previous_reserved,
            new_balance=inventory.reserved_quantity,
            reference_number=reference_number,
            reason=reason,
            user_id=auth.user.id,
        )
        self._session.add(movement)
        await self._audit.record(
            "inventory.reservation",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="inventory",
            target_id=inventory.id,
            metadata={"product_id": str(product_id), "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return movement

    async def release_reservation(
        self,
        auth: AuthContext,
        product_id: UUID,
        warehouse_id: UUID,
        quantity: int | None = None,
        reference_number: str | None = None,
        reason: str | None = None,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> InventoryMovement:
        """Release previously reserved stock."""
        tenant_id = auth.tenant.id
        await self._validate_product_warehouse(tenant_id, product_id, warehouse_id)
        inventory = await self._get_inventory(tenant_id, product_id, warehouse_id)

        release_qty = quantity if quantity is not None else inventory.reserved_quantity
        if release_qty > inventory.reserved_quantity:
            raise BadRequestError(
                "Cannot release more than reserved quantity.",
                code="invalid_reservation_quantity",
            )

        previous_reserved = inventory.reserved_quantity
        inventory.reserved_quantity -= release_qty

        movement = InventoryMovement(
            tenant_id=tenant_id,
            product_id=product_id,
            warehouse_id=warehouse_id,
            movement_type="RESERVATION_RELEASE",
            quantity=release_qty,
            previous_balance=previous_reserved,
            new_balance=inventory.reserved_quantity,
            reference_number=reference_number,
            reason=reason,
            user_id=auth.user.id,
        )
        self._session.add(movement)
        await self._audit.record(
            "inventory.reservation_release",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="inventory",
            target_id=inventory.id,
            metadata={"product_id": str(product_id), "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return movement

    async def _validate_product_warehouse(
        self, tenant_id: UUID, product_id: UUID, warehouse_id: UUID
    ) -> None:
        """Validate that product and warehouse belong to the same tenant."""
        # product belonging to tenant
        product = await self._products.get(tenant_id, product_id)
        if product is None:
            raise NotFoundError("Product not found.", code="product_not_found")

        # warehouse belonging to tenant
        warehouse = await self._session.get(Warehouse, warehouse_id)
        if warehouse is None or warehouse.tenant_id != tenant_id:
            raise ForbiddenError(
                "Warehouse does not belong to your tenant.",
                code="warehouse_tenant_mismatch",
            )

    async def get_low_stock_products(
        self, warehouse_id: UUID, min_available: int | None = None
    ) -> list[dict]:
        """Get products with low stock in a warehouse."""
        from sqlalchemy import select, func

        stmt = select(
            Inventory.product_id,
            Inventory.available_quantity,
            Inventory.reorder_level,
        ).where(
            Inventory.warehouse_id == warehouse_id,
        )
        if min_available is not None:
            stmt = stmt.where(Inventory.available_quantity < min_available)

        result = await self._session.execute(stmt)
        rows = result.all()

        # Get product names
        from app.modules.products.repositories import ProductRepository
        product_repo = ProductRepository(self._session)
        product_ids = [row.product_id for row in rows]
        products = await product_repo.get_many(self._session.tenant_id if hasattr(self._session, 'tenant_id') else None, product_ids) if hasattr(product_repo, 'get_many') else []

        result_list = []
        for row in rows:
            product = next((p for p in products if p.id == row.product_id), None)
            result_list.append(
                {
                    "product_id": str(row.product_id),
                    "product_name": product.name if product else "Unknown",
                    "available_quantity": row.available_quantity,
                    "reorder_level": row.reorder_level,
                    "is_out_of_stock": row.available_quantity == 0,
                    "is_low_stock": 0 < row.available_quantity <= row.reorder_level,
                }
            )
        return result_list
