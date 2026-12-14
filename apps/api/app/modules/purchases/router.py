"""Purchase management routes."""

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
from app.modules.purchases.enums import PurchaseOrderStatus
from app.modules.purchases.schemas import (
    PaginatedPurchaseOrders,
    PurchaseOrderCreate,
    PurchaseOrderUpdate,
    PurchaseOrderResponse,
    PurchaseOrderItemCreate,
)
from app.modules.purchases.services import PurchaseCatalogService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/{tenant_id}/purchases",
    tags=["Purchases"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]
PurchaseSort = Literal["po_number", "status", "purchase_date", "supplier_name"]
SortOrder = Literal["asc", "desc"]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "",
    response_model=PaginatedPurchaseOrders,
    summary="List purchase orders",
)
async def list_purchase_orders(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    supplier_id: UUID | None = None,
    status: PurchaseOrderStatus | None = None,
    sort: PurchaseSort = "purchase_date",
    order: SortOrder = "desc",
) -> PaginatedPurchaseOrders:
    ensure_tenant_match(auth, tenant_id)
    service = PurchaseCatalogService(unit.session)

    query = select(PurchaseOrder).where(PurchaseOrder.tenant_id == tenant_id)
    if supplier_id is not None:
        query = query.where(PurchaseOrder.supplier_id == supplier_id)
    if status is not None:
        query = query.where(PurchaseOrder.status == status)

    # Apply sorting
    sort_col = getattr(PurchaseOrder, sort, PurchaseOrder.purchase_date)
    if order == "desc":
        query = query.order_by(sort_col.desc())
    else:
        query = query.order_by(sort_col.asc())

    query = query.offset(page.offset).limit(page.limit)
    result = await unit.session.execute(query)
    items = result.scalars().all()
    total = len(items)  # Simplified count

    return PaginatedPurchaseOrders(
        items=[await service._get_po_response(po) for po in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "",
    response_model=PurchaseOrderResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create purchase order",
)
async def create_purchase_order(
    tenant_id: UUID,
    payload: PurchaseOrderCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> PurchaseOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = PurchaseCatalogService(unit.session)
    movement = await service.create_purchase_order(
        auth,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return movement


@router.patch(
    "/{po_id}/submit",
    response_model=PurchaseOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Submit purchase order for approval",
)
async def submit_purchase_order(
    tenant_id: UUID,
    po_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> PurchaseOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = PurchaseCatalogService(unit.session)
    movement = await service.submit_purchase_order(
        auth, po_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return movement


@router.patch(
    "/{po_id}/approve",
    response_model=PurchaseOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Approve purchase order",
)
async def approve_purchase_order(
    tenant_id: UUID,
    po_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> PurchaseOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = PurchaseCatalogService(unit.session)
    movement = await service.approve_purchase_order(
        auth, po_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return movement


@router.patch(
    "/{po_id}/receive",
    response_model=PurchaseOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Receive purchase order",
)
async def receive_purchase_order(
    tenant_id: UUID,
    po_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> PurchaseOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = PurchaseCatalogService(unit.session)
    movement = await service.receive_purchase_order(
        auth, po_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return movement


@router.patch(
    "/{po_id}/cancel",
    response_model=PurchaseOrderResponse,
    dependencies=[Depends(require_csrf)],
    summary="Cancel purchase order",
)
async def cancel_purchase_order(
    tenant_id: UUID,
    po_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> PurchaseOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = PurchaseCatalogService(unit.session)
    movement = await service.cancel_purchase_order(
        auth, po_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return movement


@router.get(
    "/{po_id}",
    response_model=PurchaseOrderResponse,
    summary="Retrieve purchase order",
)
async def get_purchase_order(
    tenant_id: UUID,
    po_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> PurchaseOrderResponse:
    ensure_tenant_match(auth, tenant_id)
    service = PurchaseCatalogService(unit.session)
    po = await service._get_purchase_order(tenant_id, po_id)
    return await service._get_po_response(po)
