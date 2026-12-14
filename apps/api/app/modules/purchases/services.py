"""Purchase use cases: purchase orders, goods receiving, and status management."""

from uuid import UUID
from decimal import Decimal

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
from app.modules.products.repositories import ProductRepository
from app.modules.suppliers.repositories import SupplierRepository
from app.modules.warehouses.repositories import WarehouseRepository
from app.modules.purchases.enums import PurchaseOrderStatus
from app.modules.purchases.models import PurchaseOrder, PurchaseOrderItem, PurchaseOrderHistory
from app.modules.purchases.schemas import (
    PurchaseOrderCreate,
    PurchaseOrderUpdate,
    PurchaseOrderResponse,
    PurchaseOrderItemResponse,
    PurchaseOrderItemCreate,
)


class PurchaseCatalogService:
    """Tenant-scoped purchase order operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._products = ProductRepository(session)
        self._suppliers = SupplierRepository(session)
        self._warehouses = WarehouseRepository(session)
        self._inventory = Inventory
        self._movements = InventoryMovement
        self._audit = AuditService()

    async def _validate_tenant_resources(
        self, tenant_id: UUID, supplier_id: UUID, warehouse_id: UUID
    ) -> None:
        supplier = await self._suppliers.get(tenant_id, supplier_id)
        warehouse = await self._warehouses.get(tenant_id, warehouse_id)
        if supplier is None or supplier.tenant_id != tenant_id:
            raise ForbiddenError("Supplier does not belong to your tenant.", code="supplier_tenant_mismatch")
        if warehouse is None or warehouse.tenant_id != tenant_id:
            raise ForbiddenError("Warehouse does not belong to your tenant.", code="warehouse_tenant_mismatch")

    async def create_purchase_order(
        self, auth: AuthContext, payload: PurchaseOrderCreate, *
        ip_address: str | None, user_agent: str | None,
    ) -> PurchaseOrderResponse:
        tenant_id = auth.tenant.id
        await self._validate_tenant_resources(tenant_id, payload.supplier_id, payload.warehouse_id)

        po_number = f"PO-{auth.tenant.id}-{auth.user.id}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        po = PurchaseOrder(
            tenant_id=tenant_id,
            supplier_id=payload.supplier_id,
            warehouse_id=payload.warehouse_id,
            purchase_order_number=po_number,
            status=PurchaseOrderStatus.DRAFT,
            notes=payload.notes,
        )
        self._session.add(po)
        await self._session.flush()

        for item in payload.items:
            po_item = PurchaseOrderItem(
                tenant_id=tenant_id,
                purchase_order_id=po.id,
                product_id=item.product_id,
                quantity=item.quantity,
                unit_purchase_price=item.unit_purchase_price,
                supplier_product_code=item.supplier_product_code,
                notes=item.notes,
            )
            self._session.add(po_item)

        await self._audit.record(
            "purchase_order.created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="purchase_order",
            target_id=po.id,
            metadata={"po_number": po_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        await self._session.flush()

        return await self._get_po_response(po)

    async def submit_purchase_order(
        self, auth: AuthContext, po_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> PurchaseOrderResponse:
        tenant_id = auth.tenant.id
        po = await self._get_purchase_order(tenant_id, po_id)

        if po.status != PurchaseOrderStatus.DRAFT:
            raise BadRequestError("Only draft purchase orders can be submitted.", code="invalid_po_status")

        po.status = PurchaseOrderStatus.SUBMITTED
        await self._session.flush()

        await self._audit.record(
            "purchase_order.submitted",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="purchase_order",
            target_id=po.id,
            metadata={"po_number": po.purchase_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_po_response(po)

    async def approve_purchase_order(
        self, auth: AuthContext, po_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> PurchaseOrderResponse:
        tenant_id = auth.tenant.id
        po = await self._get_purchase_order(tenant_id, po_id)

        if po.status != PurchaseOrderStatus.SUBMITTED:
            raise BadRequestError("Only submitted purchase orders can be approved.", code="invalid_po_status")

        po.status = PurchaseOrderStatus.APPROVED
        await self._session.flush()

        await self._audit.record(
            "purchase_order.approved",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="purchase_order",
            target_id=po.id,
            metadata={"po_number": po.purchase_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_po_response(po)

    async def receive_purchase_order(
        self, auth: AuthContext, po_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> PurchaseOrderResponse:
        tenant_id = auth.tenant.id
        po = await self._get_purchase_order(tenant_id, po_id)

        if po.status not in [PurchaseOrderStatus.APPROVED, PurchaseOrderStatus.PARTIALLY_RECEIVED]:
            raise BadRequestError("Only approved or partially received purchase orders can be received.", code="invalid_po_status")

        for item in po.items:
            if item.quantity_received < item.quantity:
                await self._receive_item_items(
                    tenant_id, po.id, item, item.quantity_received, ip_address, user_agent
                )

        all_received = all(item.quantity_received >= item.quantity for item in po.items)
        if all_received and po.status != PurchaseOrderStatus.RECEIVED:
            po.status = PurchaseOrderStatus.RECEIVED

        await self._session.flush()
        await self._audit.record(
            "purchase_order.received",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="purchase_order",
            target_id=po.id,
            metadata={"po_number": po.purchase_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_po_response(po)

    async def cancel_purchase_order(
        self, auth: AuthContext, po_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> PurchaseOrderResponse:
        tenant_id = auth.tenant.id
        po = await self._get_purchase_order(tenant_id, po_id)

        if po.status in [PurchaseOrderStatus.RECEIVED, PurchaseOrderStatus.CANCELLED]:
            raise BadRequestError("Cannot cancel a received or cancelled purchase order.", code="po_cannot_cancel")

        po.status = PurchaseOrderStatus.CANCELLED
        await self._session.flush()

        await self._audit.record(
            "purchase_order.cancelled",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="purchase_order",
            target_id=po.id,
            metadata={"po_number": po.purchase_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_po_response(po)

    async def _receive_item_items(
        self, tenant_id: UUID, po_id: UUID, item: 'PurchaseOrderItem', quantity: int,
        ip_address: str | None, user_agent: str | None,
    ) -> None:
        from app.modules.inventory.__init__ import Inventory

        inventory = await self._get_or_create_inventory(
            tenant_id, item.product_id, po.warehouse_id
        )

        already_received = item.quantity_received or 0
        to_receive = quantity - already_received
        if to_receive <= 0:
            return

        inventory.available_quantity += to_receive
        item.quantity_received = already_received + to_receive

        previous_balance = inventory.available_quantity - to_receive
        new_balance = inventory.available_quantity

        movement = InventoryMovement(
            tenant_id=tenant_id,
            product_id=item.product_id,
            warehouse_id=po.warehouse_id,
            movement_type="RECEIPT",
            quantity=to_receive,
            previous_balance=previous_balance,
            new_balance=new_balance,
            reference_number=po.purchase_order_number,
            reason=f"Purchase order receipt: {po.purchase_order_number}",
        )
        self._session.add(movement)
        await self._session.flush()

    async def _get_or_create_inventory(
        self, tenant_id: UUID, product_id: UUID, warehouse_id: UUID
    ) -> 'Inventory':
        result = await self._session.execute(
            select(Inventory).where(
                Inventory.tenant_id == tenant_id,
                Inventory.product_id == product_id,
                Inventory.warehouse_id == warehouse_id,
            )
        )
        inventory = result.scalar_one_or_none()
        if inventory is None:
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

    async def _get_purchase_order(self, tenant_id: UUID, po_id: UUID) -> 'PurchaseOrder':
        po = await self._session.get(PurchaseOrder, po_id)
        if po is None or po.tenant_id != tenant_id:
            raise NotFoundError("Purchase order not found.", code="po_not_found")
        return po

    async def _get_po_response(self, po: 'PurchaseOrder') -> 'PurchaseOrderResponse':
        items = []
        for item in po.items:
            subtotal = item.quantity * item.unit_purchase_price
            items.append(PurchaseOrderItemResponse(
                id=item.id,
                product_id=item.product_id,
                product_name="",
                quantity=item.quantity,
                unit_purchase_price=item.unit_purchase_price,
                supplier_product_code=item.supplier_product_code,
                notes=item.notes,
                status=item.status,
                subtotal=subtotal,
            ))

        subtotal = sum(item.subtotal for item in items)
        tax_amount = Decimal(subtotal) * Decimal("0.1") if po.include_taxes else None
        discount_amount = Decimal(subtotal) * Decimal("0.05") if po.include_discounts else None
        total_amount = Decimal(subtotal) + (tax_amount or Decimal("0")) - (discount_amount or Decimal("0"))

        return PurchaseOrderResponse(
            id=po.id,
            purchase_order_number=po.purchase_order_number,
            supplier_id=po.supplier_id,
            supplier_name="",
            warehouse_id=po.warehouse_id,
            warehouse_name="",
            status=po.status,
            purchase_date=po.purchase_date,
            subtotal=subtotal,
            tax_amount=tax_amount if tax_amount else None,
            discount_amount=discount_amount if discount_amount else None,
            total_amount=total_amount,
            items=items,
            notes=po.notes,
            created_at=po.created_at,
            updated_at=po.updated_at,
        )
