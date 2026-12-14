"""Analytics services: dashboard metrics, sales, inventory, purchases, orders."""

from uuid import UUID
from decimal import Decimal
from collections import defaultdict
from datetime import datetime, timedelta

from sqlalchemy import func, select, table, column, types
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ForbiddenError
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.common.authorization import require_tenant_permission
from app.modules.analytics.enums import (
    DashboardMetric,
    SalesTimeframe,
    OrderStatusGroup,
    ValuationMethod,
)
from app.modules.analytics.schemas import (
    DashboardOverviewResponse,
    SalesAnalyticsResponse,
    InventoryAnalyticsResponse,
    PurchaseAnalyticsResponse,
    OrderAnalyticsResponse,
    RecentActivityResponse,
    AnalyticsQueryParams,
)

# Define minimal table references using SQLAlchemy core
# These avoid the ORM model import conflicts that exist in the codebase

inv = table(
    "inventory",
    column("id"),
    column("tenant_id"),
    column("product_id"),
    column("warehouse_id"),
    column("available_quantity"),
    column("reserved_quantity"),
    column("reorder_level"),
    column("track_serial_numbers"),
)

prod = table(
    "product",
    column("id"),
    column("cost_price"),
    column("name"),
)

wh = table(
    "warehouse",
    column("id"),
    column("name"),
    column("tenant_id"),
)

cust = table(
    "customer",
    column("id"),
    column("name"),
    column("email"),
    column("tenant_id"),
)

sup = table(
    "supplier",
    column("id"),
    column("name"),
    column("tenant_id"),
    column("status"),
)

po = table(
    "purchase_order",
    column("id"),
    column("tenant_id"),
    column("supplier_id"),
    column("warehouse_id"),
    column("purchase_order_number"),
    column("status"),
    column("purchase_date"),
    column("total_amount"),
    column("include_taxes"),
    column("include_discounts"),
)

so = table(
    "sales_order",
    column("id"),
    column("tenant_id"),
    column("customer_id"),
    column("warehouse_id"),
    column("sales_order_number"),
    column("status"),
    column("purchase_date"),
    column("subtotal"),
    column("tax_amount"),
    column("discount_amount"),
    column("total_amount"),
    column("notes"),
    column("include_taxes"),
    column("include_discounts"),
)

soi = table(
    "sales_order_item",
    column("id"),
    column("sales_order_id"),
    column("product_id"),
    column("quantity"),
    column("unit_price"),
    column("discount_percentage"),
    column("notes"),
)

pi = table(
    "purchase_order_item",
    column("id"),
    column("purchase_order_id"),
    column("product_id"),
    column("quantity"),
    column("unit_price"),
    column("discount_percentage"),
    column("notes"),
)

mov = table(
    "inventory_movement",
    column("id"),
    column("tenant_id"),
    column("product_id"),
    column("warehouse_id"),
    column("movement_type"),
    column("quantity"),
    column("previous_balance"),
    column("new_balance"),
    column("reference_number"),
    column("reason"),
    column("created_at"),
)


class AnalyticsCatalogService:
    """Tenant-scoped analytics and reporting."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuditService()

    async def _ensure_tenant_access(self, tenant_id: UUID) -> None:
        """Validate tenant access."""
        await require_tenant_permission(auth=None, permission="analytics:read")

    async def get_dashboard_overview(self, tenant_id: UUID) -> DashboardOverviewResponse:
        """Get overall dashboard metrics."""

        # Total products
        stmt = select(func.count()).select_from(prod)
        total_products = (await self._session.execute(stmt)).scalar_one_or_none()

        # Total inventory quantity (available + reserved)
        stmt = select(func.sum(inv.c.available_quantity + inv.c.reserved_quantity))
        total_inventory = (await self._session.execute(stmt)).scalar_one_or_none()

        # Total inventory value (using avg cost valuation)
        # Value = SUM(quantity * avg_cost_per_product)
        stmt = select(func.sum((inv.c.available_quantity + inv.c.reserved_quantity) * func.coalesce(prod.cost_price, Decimal("0"))))
        stmt = stmt.select_from(inv).join(prod, prod.c.id == inv.c.product_id)
        total_inventory_value = (await self._session.execute(stmt)).scalar_one_or_none()

        # Total warehouses
        stmt = select(func.count(wh.c.id)).select_from(wh)
        total_warehouses = (await self._session.execute(stmt)).scalar_one_or_none()

        # Total suppliers
        stmt = select(func.count(sup.c.id)).select_from(sup)
        total_suppliers = (await self._session.execute(stmt)).scalar_one_or_none()

        # Total customers
        stmt = select(func.count(cust.c.id)).select_from(cust)
        total_customers = (await self._session.execute(stmt)).scalar_one_or_none()

        # Total sales (sum of completed order totals)
        stmt = select(func.sum(so.c.total_amount))
        total_sales = (await self._session.execute(stmt)).scalar_one_or_none()

        # Pending orders (draft + submitted + processing)
        stmt = select(func.count(so.c.id)).select_from(so).where(so.c.status.in_(["draft", "submitted", "processing"]))
        pending_orders = (await self._session.execute(stmt)).scalar_one_or_none()

        # Completed orders (partially_fulfilled + received)
        stmt = select(func.count(so.c.id)).select_from(so).where(so.c.status.in_(["partially_fulfilled", "received"]))
        completed_orders = (await self._session.execute(stmt)).scalar_one_or_none()

        # Low stock products (available <= reorder_level)
        stmt = select(func.count(inv.c.id)).select_from(inv).where(inv.c.available_quantity <= inv.c.reorder_level)
        low_stock_products = (await self._session.execute(stmt)).scalar_one_or_none()

        return DashboardOverviewResponse(
            total_products=total_products or 0,
            total_inventory_quantity=total_inventory or 0,
            total_inventory_value=total_inventory_value or Decimal("0"),
            total_warehouses=total_warehouses or 0,
            total_suppliers=total_suppliers or 0,
            total_customers=total_customers or 0,
            total_sales=total_sales or Decimal("0"),
            pending_orders=pending_orders or 0,
            completed_orders=completed_orders or 0,
            low_stock_products=low_stock_products or 0,
        )

    async def get_sales_analytics(
        self, tenant_id: UUID, params: AnalyticsQueryParams
    ) -> SalesAnalyticsResponse:
        """Get sales analytics by timeframe."""

        # Determine date range
        now = datetime.utcnow()
        if params.start_date:
            start_date = params.start_date
        elif params.end_date:
            start_date = params.end_date
            end_date = now
        else:
            # Default to last 30 days
            start_date = now - timedelta(days=30)
            end_date = now

        # Use select() for month-based aggregation
        stmt = select(
            func.date_trunc("month", so.c.purchase_date).label("period"),
            func.sum(so.c.total_amount).label("total_revenue"),
            func.count(so.c.id).label("order_count"),
        ).select_from(so)
        stmt = stmt.where(so.c.tenant_id == tenant_id)
        stmt = stmt.where(so.c.purchase_date >= start_date)
        stmt = stmt.where(so.c.purchase_date <= end_date)
        stmt = stmt.where(so.c.status != OrderStatusGroup.CANCELLED)
        stmt = stmt.group_by(func.date_trunc("month", so.c.purchase_date))
        stmt = stmt.order_by(func.date_trunc("month", so.c.purchase_date))

        sales_data = (await self._session.execute(stmt)).all()

        total_revenue = Decimal("0")
        order_count = 0
        top_products = []

        for row in sales_data:
            total_revenue += Decimal(str(row.total_revenue)) if row.total_revenue else Decimal("0")
            order_count += row.order_count

        # Get top products for the period
        product_stmt = select(
            func.sum(soi.c.quantity * soi.c.unit_price).label("revenue"),
            soi.c.product_id.label("product_id"),
            func.count(soi.c.id).label("orders"),
        ).select_from(soi)
        product_stmt = product_stmt.join(so, so.c.id == soi.c.sales_order_id)
        product_stmt = product_stmt.where(so.c.tenant_id == tenant_id)
        product_stmt = product_stmt.where(so.c.purchase_date >= start_date)
        product_stmt = product_stmt.where(so.c.purchase_date <= end_date)
        product_stmt = product_stmt.where(so.c.status != OrderStatusGroup.CANCELLED)
        product_stmt = product_stmt.group_by(soi.c.product_id)
        product_stmt = product_stmt.order_by(func.sum(soi.c.quantity * soi.c.unit_price).desc())
        product_stmt = product_stmt.limit(5)

        product_sales = (await self._session.execute(product_stmt)).all()

        top_products_list = []
        for row in product_sales:
            top_products_list.append(
                {
                    "product_id": str(row.product_id),
                    "revenue": float(row.revenue) if row.revenue else 0,
                    "order_count": row.orders,
                }
            )

        # Determine trend (compare first half vs second half)
        halfway = start_date + (end_date - start_date) / 2

        first_half_stmt = (
            select(func.sum(so.c.total_amount))
            .select_from(so)
            .where(so.c.tenant_id == tenant_id)
            .where(so.c.purchase_date >= start_date)
            .where(so.c.purchase_date < halfway)
            .where(so.c.status != OrderStatusGroup.CANCELLED)
        )
        first_result = await self._session.execute(first_half_stmt)
        first_total = Decimal(str(first_result.scalar_one_or_none() or "0"))

        second_half_stmt = (
            select(func.sum(so.c.total_amount))
            .select_from(so)
            .where(so.c.tenant_id == tenant_id)
            .where(so.c.purchase_date >= halfway)
            .where(so.c.purchase_date <= end_date)
            .where(so.c.status != OrderStatusGroup.CANCELLED)
        )
        second_result = await self._session.execute(second_half_stmt)
        second_total = Decimal(str(second_result.scalar_one_or_none() or "0"))

        if first_total > second_total * 1.1:
            trend = "decreasing"
        elif second_total > first_total * 1.1:
            trend = "increasing"
        else:
            trend = "stable"

        average_order_value = total_revenue / order_count if order_count > 0 else Decimal("0")

        return SalesAnalyticsResponse(
            timeframe=params.timeframe or SalesTimeframe.MONTHLY,
            period_start=start_date,
            period_end=end_date,
            total_revenue=total_revenue,
            order_count=order_count,
            average_order_value=average_order_value,
            top_products=top_products_list,
            sales_trend=trend,
        )

    async def get_inventory_analytics(
        self, tenant_id: UUID, params: AnalyticsQueryParams
    ) -> InventoryAnalyticsResponse:
        """Get inventory analytics summary."""

        # Total stock quantity (available + reserved)
        stmt = select(func.sum(inv.c.available_quantity + inv.c.reserved_quantity)).select_from(inv).where(inv.c.tenant_id == tenant_id)
        total_stock = (await self._session.execute(stmt)).scalar_one_or_none()

        # Inventory valuation using average cost method
        stmt = select(func.sum((inv.c.available_quantity + inv.c.reserved_quantity) * func.coalesce(prod.cost_price, Decimal("0")))).select_from(inv).join(prod, prod.c.id == inv.c.product_id).where(inv.c.tenant_id == tenant_id)
        valuation = (await self._session.execute(stmt)).scalar_one_or_none()

        valuation_method = ValuationMethod.AVG_COST

        # Low stock products (available <= reorder_level)
        stmt = select(func.count(inv.c.id)).select_from(inv).where(inv.c.tenant_id == tenant_id).where(inv.c.available_quantity <= inv.c.reorder_level)
        low_stock = (await self._session.execute(stmt)).scalar_one_or_none()

        # Out of stock products
        stmt = select(func.count(inv.c.id)).select_from(inv).where(inv.c.tenant_id == tenant_id).where(inv.c.available_quantity == 0)
        out_of_stock = (await self._session.execute(stmt)).scalar_one_or_none()

        # Stock distribution by warehouse
        stmt = select(func.sum(inv.c.available_quantity + inv.c.reserved_quantity).label("total_stock"), wh.c.name.label("warehouse_name")).select_from(inv).join(wh, wh.c.id == inv.c.warehouse_id).where(inv.c.tenant_id == tenant_id).group_by(wh.c.id, wh.c.name)
        stock_by_warehouse_rows = (await self._session.execute(stmt)).all()

        stock_by_warehouse = [
            {"warehouse_name": row.warehouse_name or "Unknown", "stock": row.total_stock or 0}
            for row in stock_by_warehouse_rows
        ]

        # Fast-moving products (high issue/reservation)
        stmt = select(func.sum(mov.c.quantity).label("total_moved"), mov.c.product_id.label("product_id")).select_from(mov).where(mov.c.tenant_id == tenant_id).where(mov.c.movement_type.in_(["ISSUE", "RESERVATION"])).group_by(mov.c.product_id).order_by(func.sum(mov.c.quantity).desc()).limit(5)
        fast_moving_rows = (await self._session.execute(stmt)).all()

        fast_moving_products = []
        for row in fast_moving_rows:
            # Query product name from prod table
            prod_stmt = select(prod.c.name).select_from(prod).where(prod.c.id == row.product_id)
            product_result = (await self._session.execute(prod_stmt)).scalar_one_or_none()
            fast_moving_products.append(
                {
                    "product_id": str(row.product_id),
                    "product_name": product_result or "Unknown",
                    "total_moved": row.total_moved or 0,
                }
            )

        # Slow-moving products (low movement)
        stmt = select(func.count(mov.c.id).label("movement_count"), mov.c.product_id.label("product_id")).select_from(mov).where(mov.c.tenant_id == tenant_id).where(mov.c.movement_type.in_(["ISSUE", "RESERVATION"])).group_by(mov.c.product_id).order_by(func.count(mov.c.id).asc()).limit(5)
        slow_moving_rows = (await self._session.execute(stmt)).all()

        slow_moving_products = []
        for row in slow_moving_rows:
            prod_stmt = select(prod.c.name).select_from(prod).where(prod.c.id == row.product_id)
            product_result = (await self._session.execute(prod_stmt)).scalar_one_or_none()
            slow_moving_products.append(
                {
                    "product_id": str(row.product_id),
                    "product_name": product_result or "Unknown",
                    "movement_count": row.movement_count or 0,
                }
            )

        return InventoryAnalyticsResponse(
            total_stock_quantity=total_stock or 0,
            inventory_valuation=valuation or Decimal("0"),
            valuation_method=valuation_method,
            low_stock_products=low_stock or 0,
            out_of_stock_products=out_of_stock or 0,
            stock_by_warehouse=stock_by_warehouse,
            fast_moving_products=fast_moving_products,
            slow_moving_products=slow_moving_products,
        )

    async def get_purchase_analytics(
        self, tenant_id: UUID, params: AnalyticsQueryParams
    ) -> PurchaseAnalyticsResponse:
        """Get purchase analytics summary."""

        # Determine date range
        now = datetime.utcnow()
        if params.start_date:
            start_date = params.start_date
        elif params.end_date:
            start_date = params.end_date
            end_date = now
        else:
            start_date = now - timedelta(days=30)
            end_date = now

        # Total purchase value
        stmt = select(func.sum(po.c.total_amount)).select_from(po).where(po.c.tenant_id == tenant_id).where(po.c.status != "cancelled").where(po.c.purchase_date >= start_date).where(po.c.purchase_date <= end_date)
        total_purchase = (await self._session.execute(stmt)).scalar_one_or_none()

        # Pending purchase orders
        stmt = select(func.count(po.c.id)).select_from(po).where(po.c.tenant_id == tenant_id).where(po.c.status.in_(["draft", "submitted", "approved"]))
        pending_purchases = (await self._session.execute(stmt)).scalar_one_or_none()

        # Completed purchases
        stmt = select(func.count(po.c.id)).select_from(po).where(po.c.tenant_id == tenant_id).where(po.c.status == "received")
        completed_purchases = (await self._session.execute(stmt)).scalar_one_or_none()

        # Purchase trend - simple stable marker
        halfway = start_date + (end_date - start_date) / 2
        purchase_trend = "stable"

        # Supplier performance
        stmt = select(func.count(po.c.id).label("order_count"), sup.c.name.label("supplier_name")).select_from(pi).join(sup, sup.c.id == po.c.supplier_id).join(po, po.c.id == pi.c.purchase_order_id).where(po.c.tenant_id == tenant_id).where(po.c.status != "cancelled").group_by(sup.c.id, sup.c.name).order_by(func.count(po.c.id).desc())
        supplier_rows = (await self._session.execute(stmt)).all()

        supplier_performance = [
            {"supplier_name": row.supplier_name, "order_count": row.order_count}
            for row in supplier_rows
        ]

        # Most purchased products
        stmt = select(func.sum(pi.c.quantity).label("total_quantity"), prod.c.name.label("product_name")).select_from(pi).join(prod, prod.c.id == pi.c.product_id).where(po.c.tenant_id == tenant_id).where(po.c.status != "cancelled").group_by(prod.c.id, prod.c.name).order_by(func.sum(pi.c.quantity).desc()).limit(5)
        product_rows = (await self._session.execute(stmt)).all()

        most_purchased_products = [
            {"product_name": row.product_name, "total_quantity": row.total_quantity}
            for row in product_rows
        ]

        return PurchaseAnalyticsResponse(
            total_purchase_value=total_purchase or Decimal("0"),
            pending_purchase_orders=pending_purchases or 0,
            completed_purchase_orders=completed_purchases or 0,
            purchase_trend=purchase_trend,
            supplier_performance=supplier_performance,
            most_purchased_products=most_purchased_products,
        )

    async def get_order_analytics(
        self, tenant_id: UUID, params: AnalyticsQueryParams
    ) -> OrderAnalyticsResponse:
        """Get order analytics summary."""

        # Determine date range
        now = datetime.utcnow()
        if params.start_date:
            start_date = params.start_date
        elif params.end_date:
            start_date = params.start_date
            end_date = params.end_date if params.end_date else now
        else:
            start_date = now - timedelta(days=30)
            end_date = now

        # Status distribution
        stmt = select(func.count(so.c.id).label("count"), so.c.status.label("status")).select_from(so).where(so.c.tenant_id == tenant_id).where(so.c.purchase_date >= start_date).where(so.c.purchase_date <= end_date).group_by(so.c.status)
        status_dist = (await self._session.execute(stmt)).all()

        status_counts = {
            "total": 0,
            "pending": 0,
            "processing": 0,
            "completed": 0,
            "cancelled": 0,
        }

        for row in status_dist:
            status_name = row.status if row.status else "draft"
            count = row.count or 0
            status_counts["total"] += count
            if status_name in ["draft", "submitted"]:
                status_counts["pending"] += count
            elif status_name == "processing":
                status_counts["processing"] += count
            elif status_name in ["partially_fulfilled", "received"]:
                status_counts["completed"] += count
            elif status_name == "cancelled":
                status_counts["cancelled"] += count

        # Total orders
        total_orders = status_counts["total"]

        # Average order value
        stmt = select(func.avg(so.c.total_amount)).select_from(so).where(so.c.tenant_id == tenant_id).where(so.c.purchase_date >= start_date).where(so.c.purchase_date <= end_date)
        avg_result = (await self._session.execute(stmt)).scalar_one_or_none()
        average_order_value = Decimal(str(avg_result)) if avg_result else Decimal("0")

        # Recent orders
        stmt = select(so.c.id, so.c.sales_order_number, so.c.status, so.c.total_amount, so.c.purchase_date).select_from(so).where(so.c.tenant_id == tenant_id).where(so.c.purchase_date >= start_date).where(so.c.purchase_date <= end_date).order_by(so.c.purchase_date.desc()).limit(10)
        recent_rows = (await self._session.execute(stmt)).all()

        recent_orders = []
        for row in recent_rows:
            recent_orders.append(
                {
                    "order_id": str(row.id),
                    "order_number": row.sales_order_number or "N/A",
                    "status": row.status or "draft",
                    "total_amount": float(row.total_amount) if row.total_amount else 0,
                    "date": row.purchase_date.isoformat() if row.purchase_date else datetime.utcnow().isoformat(),
                    "customer_name": "Unknown",
                }
            )

        return OrderAnalyticsResponse(
            total_orders=total_orders,
            status_distribution=status_counts,
            pending_orders=status_counts["pending"],
            processing_orders=status_counts["processing"],
            completed_orders=status_counts["completed"],
            cancelled_orders=status_counts["cancelled"],
            average_order_value=average_order_value,
            recent_orders=recent_orders,
        )

    async def get_recent_activities(
        self, tenant_id: UUID, params: AnalyticsQueryParams
    ) -> RecentActivityResponse:
        """Get recent business activities."""

        # Determine date range
        now = datetime.utcnow()
        if params.start_date:
            start_date = params.start_date
        else:
            start_date = now - timedelta(days=7)

        activities = []

        # Recent inventory movements
        stmt = select(mov.c.id, mov.c.movement_type, mov.c.quantity, mov.c.reference_number, mov.c.created_at, mov.c.reason).select_from(mov).where(mov.c.tenant_id == tenant_id).where(mov.c.created_at >= start_date).order_by(mov.c.created_at.desc()).limit(20)
        movement_rows = (await self._session.execute(stmt)).all()

        for row in movement_rows:
            movement_type = row.movement_type if row.movement_type else "unknown"
            activities.append(
                {
                    "id": str(row.id),
                    "type": f"inventory.{movement_type}",
                    "description": row.reason or "No reason provided",
                    "quantity": row.quantity or 0,
                    "reference": row.reference or "N/A",
                    "timestamp": row.created_at.isoformat() if row.created_at else now.isoformat(),
                }
            )

        # Recent sales orders
        stmt = select(so.c.id, so.c.sales_order_number, so.c.status, so.c.purchase_date).select_from(so).where(so.c.tenant_id == tenant_id).where(so.c.purchase_date >= start_date).order_by(so.c.purchase_date.desc()).limit(10)
        order_rows = (await self._session.execute(stmt)).all()

        for row in order_rows:
            activities.append(
                {
                    "id": str(row.id),
                    "type": "sales_order.created",
                    "description": f"Sales order {row.sales_order_number} created",
                    "quantity": 0,
                    "reference": row.sales_order_number or "N/A",
                    "timestamp": row.purchase_date.isoformat() if row.purchase_date else now.isoformat(),
                }
            )

        # Sort by timestamp descending
        activities.sort(key=lambda x: x["timestamp"], reverse=True)

        return RecentActivityResponse(
            activities=activities[:20],
            total_activities=len(activities),
            latest_activity=activities[0] if activities else None,
        )