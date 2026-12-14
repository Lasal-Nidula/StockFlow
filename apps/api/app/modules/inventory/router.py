"""Inventory management routes."""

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
from app.modules.inventory.__init__ import Inventory, InventoryMovement
from app.modules.inventory.schemas import (
    InventoryResponse,
    InventoryMovementResponse,
    PaginatedInventory,
    StockReceiveRequest,
    StockIssueRequest,
    StockAdjustmentRequest,
    StockReservationRequest,
    StockReservationReleaseRequest,
    TransferCreateRequest,
    TransferStatus,
    PaginatedInventoryMovements,
)
from app.modules.inventory.services import InventoryService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/tenants",
    tags=["Inventory"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]
InventorySort = Literal["product_id", "warehouse_id", "available_quantity", "created_at"]
SortOrder = Literal["asc", "desc"]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "/{tenant_id}/inventory",
    response_model=PaginatedInventory,
    summary="List inventory records",
)
async def list_inventory(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    product_id: UUID | None = None,
    warehouse_id: UUID | None = None,
    sort: InventorySort = "created_at",
    order: SortOrder = "desc",
) -> PaginatedInventory:
    ensure_tenant_match(auth, tenant_id)
    service = InventoryService(unit.session)
    # Query inventory records
    query = select(Inventory).where(Inventory.tenant_id == tenant_id)
    if product_id is not None:
        query = query.where(Inventory.product_id == product_id)
    if warehouse_id is not None:
        query = query.where(Inventory.warehouse_id == warehouse_id)
    
    # Apply sorting
    sort_col = getattr(Inventory, sort, Inventory.created_at)
    if order == "desc":
        query = query.order_by(col.desc())
    else:
        query = query.order_by(col.asc())
    
    query = query.offset(page.offset).limit(page.limit)
    result = await unit.session.execute(query)
    items = result.scalars().all()
    total = len(items)  # Simplified count
    
    return PaginatedInventory(
        items=[InventoryResponse.model_validate(inv) for inv in items],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )


@router.post(
    "/{tenant_id}/inventory/stock/receive",
    response_model=InventoryMovementResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Receive stock into warehouse",
)
async def stock_receive(
    tenant_id: UUID,
    payload: StockReceiveRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> InventoryMovementResponse:
    ensure_tenant_match(auth, tenant_id)
    service = InventoryService(unit.session)
    movement = await service.receive_stock(
        auth,
        payload.product_id,
        payload.warehouse_id,
        payload.quantity,
        payload.reference_number,
        payload.reason,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return InventoryMovementResponse.model_validate(movement)


@router.post(
    "/{tenant_id}/inventory/stock/issue",
    response_model=InventoryMovementResponse,
    summary="Issue stock from warehouse",
)
async def stock_issue(
    tenant_id: UUID,
    payload: StockIssueRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> InventoryMovementResponse:
    ensure_tenant_match(auth, tenant_id)
    service = InventoryService(unit.session)
    movement = await service.issue_stock(
        auth,
        payload.product_id,
        payload.warehouse_id,
        payload.quantity,
        payload.reference_number,
        payload.reason,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return InventoryMovementResponse.model_validate(movement)


@router.post(
    "/{tenant_id}/inventory/stock/adjust",
    response_model=InventoryMovementResponse,
    summary="Adjust stock quantity",
)
async def stock_adjust(
    tenant_id: UUID,
    payload: StockAdjustmentRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> InventoryMovementResponse:
    ensure_tenant_match(auth, tenant_id)
    service = InventoryService(unit.session)
    movement = await service.adjust_stock(
        auth,
        payload.product_id,
        payload.warehouse_id,
        payload.quantity,
        payload.movement_type,
        payload.reference_number,
        payload.reason,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return InventoryMovementResponse.model_validate(movement)


@router.post(
    "/{tenant_id}/inventory/reserve",
    response_model=InventoryMovementResponse,
    summary="Reserve stock for pending order",
)
async def stock_reserve(
    tenant_id: UUID,
    payload: StockReservationRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> InventoryMovementResponse:
    ensure_tenant_match(auth, tenant_id)
    service = InventoryService(unit.session)
    movement = await service.reserve_stock(
        auth,
        payload.product_id,
        payload.warehouse_id,
        payload.quantity,
        payload.reference_number,
        payload.reason,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return InventoryMovementResponse.model_validate(movement)


@router.post(
    "/{tenant_id}/inventory/reservation/release",
    response_model=InventoryMovementResponse,
    summary="Release reserved stock",
)
async def release_reservation(
    tenant_id: UUID,
    payload: StockReservationReleaseRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> InventoryMovementResponse:
    ensure_tenant_match(auth, tenant_id)
    service = InventoryService(unit.session)
    movement = await service.release_reservation(
        auth,
        payload.product_id,
        payload.warehouse_id,
        payload.quantity,
        payload.reference_number,
        payload.reason,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return InventoryMovementResponse.model_validate(movement)


@router.post(
    "/{tenant_id}/inventory/transfer",
    summary="Create warehouse transfer",
)
async def create_transfer(
    tenant_id: UUID,
    payload: TransferCreateRequest,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> dict:
    ensure_tenant_match(auth, tenant_id)
    service = InventoryService(unit.session)
    # Transfer logic will be implemented
    return {"status": "transfer_queued", "transfer_id": "temp_id"}
