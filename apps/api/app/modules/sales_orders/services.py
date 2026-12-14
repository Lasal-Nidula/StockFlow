"""Sales order use cases: order management, fulfillment, and inventory integration."""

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
from app.modules.warehouses.repositories import WarehouseRepository
from app.modules.customers.repositories import CustomerRepository
from app.modules.sales_orders.enums import SalesOrderStatus
from app.modules.sales_orders.models import SalesOrder, SalesOrderItem, SalesOrderHistory
from app.modules.sales_orders.schemas import (
    SalesOrderCreate,
    SalesOrderUpdate,
    SalesOrderResponse,
    SalesOrderItemCreate,
    SalesOrderItemResponse,
)


class SalesOrderCatalogService:
    """Tenant-scoped sales order operations with inventory integration."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._products = ProductRepository(session)
        self._customers = CustomerRepository(session)
        self._warehouses = WarehouseRepository(session)
        self._inventory = Inventory
        self._movements = InventoryMovement
        self._audit = AuditService()

    async def _validate_tenant_resources(
        self, tenant_id: UUID, customer_id: UUID, warehouse_id: UUID
    ) -> None:
        """Validate that customer and warehouse belong to the tenant."""
        customer = await self._customers.get(tenant_id, customer_id)
        if customer is None or customer.tenant_id != tenant_id:
            raise ForbiddenError("Customer does not belong to your tenant.", code="customer_tenant_mismatch")
        warehouse = await self._warehouses.get(tenant_id, warehouse_id)
        if warehouse is None or warehouse.tenant_id != tenant_id:
            raise ForbiddenError("Warehouse does not belong to your tenant.", code="warehouse_tenant_mismatch")

    async def create_sales_order(
        self, auth: AuthContext, payload: SalesOrderCreate, *
        ip_address: str | None, user_agent: str | None,
    ) -> SalesOrderResponse:
        """Create a new sales order draft."""
        tenant_id = auth.tenant.id
        await self._validate_tenant_resources(tenant_id, payload.customer_id, payload.warehouse_id)

        # Validate all products and check stock
        total_subtotal = Decimal("0")
        total_discount = Decimal("0")
        items_data = []

        for item_data in payload.items:
            # Get product
            product = await self._products.get(tenant_id, item_data.product_id)
            if product is None:
                raise NotFoundError(
                    f"Product {item_data.product_id} not found.", code="product_not_found"
                )
            
            # Check available quantity
            inventory = await self._get_or_create_inventory(
                tenant_id, item_data.product_id, payload.warehouse_id
            )
            
            # Calculate item subtotal
            item_subtotal = Decimal(str(item_data.unit_price)) * Decimal(str(item_data.quantity))
            item_discount = item_subtotal * (Decimal(str(item_data.discount_percentage)) / Decimal("100"))
            item_total = item_subtotal - item_discount
            
            # Check if enough stock available
            if inventory.available_quantity < item_data.quantity:
                raise BadRequestError(
                    f"Insufficient stock for {product.name}. Available: {inventory.available_quantity}, Requested: {item_data.quantity}",
                    code="insufficient_stock"
                )
            
            items_data.append({
                "product": product,
                "inventory": inventory,
                "quantity": item_data.quantity,
                "unit_price": Decimal(str(item_data.unit_price)),
                "discount_percentage": Decimal(str(item_data.discount_percentage)),
                "subtotal": item_total,
                "notes": item_data.notes,
            })
            
            total_subtotal += item_subtotal
            total_discount += item_discount

        # Generate unique sales order number
        po_number = f"SO-{auth.tenant.id}-{auth.user.id}-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}"

        # Create sales order
        sales_order = SalesOrder(
            tenant_id=tenant_id,
            customer_id=payload.customer_id,
            warehouse_id=payload.warehouse_id,
            sales_order_number=po_number,
            status=SalesOrderStatus.DRAFT,
            subtotal=float(total_subtotal),
            tax_amount=float(total_subtotal * Decimal("0.1") if payload.include_taxes else Decimal("0")),
            discount_amount=float(total_discount),
            total_amount=float(total_subtotal - total_discount + (total_subtotal * Decimal("0.1") if payload.include_taxes else Decimal("0"))),
            notes=payload.notes,
            include_taxes=payload.include_taxes,
            include_discounts=payload.include_discounts,
        )
        self._session.add(sales_order)
        await self._session.flush()

        # Create line items and reserve stock
        for item_data in items_data:
            po_item = SalesOrderItem(
                tenant_id=tenant_id,
                sales_order_id=sales_order.id,
                product_id=item_data["product"].id,
                quantity=item_data["quantity"],
                unit_price=float(item_data["unit_price"]),
                discount_percentage=float(item_data["discount_percentage"]),
                notes=item_data["notes"],
            )
            self._session.add(po_item)

            # Reserve stock (reduce available quantity)
            inventory = item_data["inventory"]
            inventory.available_quantity -= item_data["quantity"]
            inventory.reserved_quantity += item_data["quantity"]

            # Create inventory movement for reservation
            movement = InventoryMovement(
                tenant_id=tenant_id,
                product_id=item_data["product"].id,
                warehouse_id=payload.warehouse_id,
                movement_type="RESERVATION",
                quantity=int(item_data["quantity"]),
                previous_balance=inventory.available_quantity + item_data["quantity"],
                new_balance=inventory.reserved_quantity,
                reference_number=po_number,
                reason=f"Sales order reservation: {po_number}",
                user_id=auth.user.id,
            )
            self._session.add(movement)

        await self._session.flush()

        await self._audit.record(
            "sales_order.created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="sales_order",
            target_id=sales_order.id,
            metadata={"so_number": po_number, "items_count": len(payload.items)},
            ip_address=ip_address,
            user_agent=user_agent,
        )

        return await self._get_so_response(sales_order)

    async def confirm_sales_order(
        self, auth: AuthContext, so_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> SalesOrderResponse:
        """Confirm a sales order (draft -> confirmed)."""
        tenant_id = auth.tenant.id
        so = await self._get_sales_order(tenant_id, so_id)

        if so.status != SalesOrderStatus.DRAFT:
            raise BadRequestError("Only draft sales orders can be confirmed.", code="invalid_so_status")

        so.status = SalesOrderStatus.CONFIRMED
        await self._session.flush()

        await self._audit.record(
            "sales_order.confirmed",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="sales_order",
            target_id=so.id,
            metadata={"so_number": so.sales_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_so_response(so)

    async def process_sales_order(
        self, auth: AuthContext, so_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> SalesOrderResponse:
        """Move to processing status."""
        tenant_id = auth.tenant.id
        so = await self._get_sales_order(tenant_id, so_id)

        if so.status != SalesOrderStatus.CONFIRMED:
            raise BadRequestError("Only confirmed sales orders can be processed.", code="invalid_so_status")

        so.status = SalesOrderStatus.PROCESSING
        await self._session.flush()

        await self._audit.record(
            "sales_order.processed",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="sales_order",
            target_id=so.id,
            metadata={"so_number": so.sales_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_so_response(so)

    async def fulfill_sales_order(
        self, auth: AuthContext, so_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> SalesOrderResponse:
        """Fulfill a sales order (reduce inventory)."""
        tenant_id = auth.tenant.id
        so = await self._get_sales_order(tenant_id, so_id)

        if so.status not in [SalesOrderStatus.CONFIRMED, SalesOrderStatus.PROCESSING]:
            raise BadRequestError("Only confirmed or processed sales orders can be fulfilled.", code="invalid_so_status")

        # Fulfil each line item
        all_fully_fulfilled = True
        for item in so.items:
            if item.quantity_fulfilled < item.quantity:
                # Partial or non-fulfilled
                to_fulfill = item.quantity - item.quantity_fulfilled
                
                # Check remaining stock
                inventory = await self._get_or_create_inventory(
                    tenant_id, item.product_id, so.warehouse_id
                )
                if inventory.available_quantity < to_fulfill:
                    raise BadRequestError(
                        f"Insufficient stock to fulfill remaining quantity.",
                        code="insufficient_stock"
                    )
                
                # Reduce available inventory
                inventory.available_quantity -= to_fulfill
                item.quantity_fulfilled += to_fulfill
                
                # Create inventory movement for dispatch
                movement = InventoryMovement(
                    tenant_id=tenant_id,
                    product_id=item.product_id,
                    warehouse_id=so.warehouse_id,
                    movement_type="ISSUE",
                    quantity=to_fulfill,
                    previous_balance=inventory.available_quantity + to_fulfill,
                    new_balance=inventory.available_quantity,
                    reference_number=so.sales_order_number,
                    reason=f"Sales order fulfillment: {so.sales_order_number}",
                    user_id=auth.user.id,
                )
                self._session.add(movement)
                
                # Release reservation
                inventory.reserved_quantity = max(0, inventory.reserved_quantity - to_fulfill)
                
                if item.quantity_fulfilled < item.quantity:
                    all_fully_fulfilled = False

        await self._session.flush()

        # Update order status
        if all_fully_fulfilled and so.status != SalesOrderStatus.FULFILLED:
            so.status = SalesOrderStatus.FULFILLED
        elif so.status != SalesOrderStatus.PARTIALLY_FULFILLED:
            so.status = SalesOrderStatus.PARTIALLY_FULFILLED

        await self._audit.record(
            "sales_order.fulfilled",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="sales_order",
            target_id=so.id,
            metadata={"so_number": so.sales_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_so_response(so)

    async def cancel_sales_order(
        self, auth: AuthContext, so_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> SalesOrderResponse:
        """Cancel a sales order."""
        tenant_id = auth.tenant.id
        so = await self._get_sales_order(tenant_id, so_id)

        if so.status in [SalesOrderStatus.FULFILLED, SalesOrderStatus.CANCELLED]:
            raise BadRequestError("Cannot cancel a fulfilled or cancelled sales order.", code="so_cannot_cancel")

        # Release all reservations
        for item in so.items:
            inventory = await self._get_or_create_inventory(
                tenant_id, item.product_id, so.warehouse_id
            )
            # Release reserved quantity back to available
            if inventory.reserved_quantity > 0:
                inventory.available_quantity += inventory.reserved_quantity
                inventory.reserved_quantity = 0
                
                # Create movement for reservation release
                movement = InventoryMovement(
                    tenant_id=tenant_id,
                    product_id=item.product_id,
                    warehouse_id=so.warehouse_id,
                    movement_type="RESERVATION_RELEASE",
                    quantity=0,  # Will be handled by the balance change
                    previous_balance=0,
                    new_balance=inventory.available_quantity,
                    reference_number=so.sales_order_number,
                    reason=f"Sales order cancellation: {so.sales_order_number}",
                    user_id=auth.user.id,
                )
                self._session.add(movement)

        so.status = SalesOrderStatus.CANCELLED
        await self._session.flush()

        await self._audit.record(
            "sales_order.cancelled",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="sales_order",
            target_id=so.id,
            metadata={"so_number": so.sales_order_number},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return await self._get_so_response(so)

    async def _get_sales_order(self, tenant_id: UUID, so_id: UUID) -> SalesOrder:
        so = await self._session.get(SalesOrder, so_id)
        if so is None or so.tenant_id != tenant_id:
            raise NotFoundError("Sales order not found.", code="so_not_found")
        return so

    async def _get_or_create_inventory(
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

    async def _get_so_response(self, so: SalesOrder) -> SalesOrderResponse:
        items = []
        for item in so.items:
            subtotal = float(item.unit_price) * float(item.quantity)
            discount = subtotal * (float(item.discount_percentage) / 100)
            item_total = subtotal - discount
            
            items.append(SalesOrderItemResponse(
                id=item.id,
                product_id=item.product_id,
                product_name="",  # Would need product lookup
                quantity=item.quantity,
                unit_price=item.unit_price,
                discount_percentage=item.discount_percentage,
                notes=item.notes,
                status=item.status,
                subtotal=subtotal,
            ))

        subtotal = sum(item.subtotal for item in items)
        tax_amount = float(subtotal * Decimal("0.1") if so.include_taxes else Decimal("0"))
        discount_amount = float(sum(item.discount_percentage for item in items) / len(items) * subtotal) if items else Decimal("0")
        total_amount = subtotal + tax_amount - discount_amount
        
        return SalesOrderResponse(
            id=so.id,
            sales_order_number=so.sales_order_number,
            customer_id=so.customer_id,
            customer_name="",  # Would need customer lookup
            warehouse_id=so.warehouse_id,
            warehouse_name="",  # Would need warehouse lookup
            status=so.status,
            purchase_date=so.purchase_date,
            subtotal=subtotal,
            tax_amount=tax_amount if tax_amount else None,
            discount_amount=discount_amount if discount_amount else None,
            total_amount=total_amount,
            items=items,
            notes=so.notes,
            created_at=so.created_at,
            updated_at=so.updated_at,
        )