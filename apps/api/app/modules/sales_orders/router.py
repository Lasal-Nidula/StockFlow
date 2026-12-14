"""Sales order management routes."""

from typing import Annotated, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status

from app.modules.auth.dependencies import (
    TenantAuth,
    UnitOfWorkDep,
    enforce_origin,
    ensure_tenant_match,
    require_csrf,
)
from app.modules.sales_orders.enums import SalesOrderStatus
from app.modules.sales_orders.schemas import (
    SalesOrderCreate,
    SalesOrderUpdate,
    SalesOrderResponse,
    SalesOrderItemCreate,
    PaginatedSalesOrders,
)
from app.modules.sales_orders.services import SalesOrderCatalogService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/{tenant_id}/sales-orders",
    tags=["Sales Orders"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]
SalesOrderSort = Literal["so_number", "status", "purchase_date", "customer_name"]
SortOrder = Literal["asc", "desc"]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "",
    response_model=PaginatedSalesOrders,
    summary="List sales orders",
)
async def list_sales_orders(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    status: SalesOrderStatus | None = None,
    sort: SalesOrderSort = "purchase_date",
    order: SortOrder = "desc",
) -> PaginatedSalesOrders:
    ensure_tenant_match(auth, tenant_id)
    service = SalesOrderCatalogService(unit.session)
    
    query = select(SalesOrder).where(SalesOrder.tenant_id == tenant_id)
    if status is not None:
        query = query.where(SalesOrder.status == status.value)
    if q is not None:
        query = query.where(
            (SalesOrder.sales_order_number.ilike(f"%{q}%"))
            | (SalesOrder.customer.has(Customer.name.ilike(f"%{q}%")))
        )
    
    # Apply sorting
    sort_col = getattr(SalesOrder, sort, SalesOrder.purchase_date)
    if order == "desc":
        query = query.order_by(sort_col.desc())
    else:
        query = query.order_by(sort_col.asc())
    
    query = query.offset(page.offset).limit(page.limit)
    result = await unit.session.execute(query)
    items = result.scalars().all()
    total = len(items)  # Simplified count
    
    return PaginatedSalesOrders(
        items=[await service._get_so_response(so) for so in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "",
    response_model=SalesOrderResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create sales order",
)
async def create_sales_order(
    tenant_id: UUID,
    payload: SalesOrderCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SalesOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = SalesOrderCatalogService(unit.session)
    movement = await service.create_sales_order(
        auth, payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return movement


@router.patch(
    "/{so_id}/confirm",
    response_model=SalesOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Confirm sales order",
)
async def confirm_sales_order(
    tenant_id: UUID,
    so_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SalesOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = SalesOrderCatalogService(unit.session)
    movement = await service.confirm_sales_order(auth, so_id,
        ip_address=_client_ip(request), user_agent=_user_agent(request))
    return movement


@router.patch(
    "/{so_id}/process",
    response_model=SalesOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Move to processing",
)
async def process_sales_order(
    tenant_id: UUID,
    so_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SalesOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = SalesOrderCatalogService(unit.session)
    movement = await service.process_sales_order(auth, so_id,
        ip_address=_client_ip(request), user_agent=_user_agent(request))
    return movement


@router.patch(
    "/{so_id}/fulfill",
    response_model=SalesOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Fulfill sales order",
)
async def fulfill_sales_order(
    tenant_id: UUID,
    so_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SalesOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = SalesOrderCatalogService(unit.session)
    movement = await service.fulfill_sales_order(auth, so_id,
        ip_address=_client_ip(request), user_agent=_user_agent(request))
    return movement


@router.patch(
    "/{so_id}/cancel",
    response_model=SalesOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Cancel sales order",
)
async def cancel_sales_order(
    tenant_id: UUID,
    so_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SalesOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = SalesOrderCatalogService(unit.session)
    movement = await service.cancel_sales_order(auth, so_id,
        ip_address=_client_ip(request), user_agent=_user_agent(request))
    return movement


@router.get(
    "/{so_id}",
    response_model=SalesOrderResponse,
    summary="Retrieve sales order",
)
async def get_sales_order(
    tenant_id: UUID,
    so_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SalesOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = SalesOrderCatalogService(unit.session)
    so = await service._get_sales_order(tenant_id, so_id)
    return await service._get_so_response(so)
