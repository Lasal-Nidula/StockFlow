"""Warehouse and storage location routes."""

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
from app.modules.warehouses.enums import StorageLocationStatus, WarehouseStatus
from app.modules.warehouses.schemas import (
    PaginatedStorageLocations,
    PaginatedWarehouses,
    StorageLocationCreate,
    StorageLocationResponse,
    StorageLocationUpdate,
    WarehouseCreate,
    WarehouseResponse,
    WarehouseUpdate,
)
from app.modules.warehouses.services import WarehouseCatalogService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/tenants",
    tags=["Warehouses"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]
WarehouseSort = Literal["code", "name", "status", "created_at", "updated_at"]
LocationSort = Literal["code", "name", "created_at", "updated_at"]
SortOrder = Literal["asc", "desc"]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "/{tenant_id}/warehouses",
    response_model=PaginatedWarehouses,
    summary="List warehouses",
)
async def list_warehouses(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    warehouse_status: Annotated[WarehouseStatus | None, Query(alias="status")] = None,
    sort: WarehouseSort = "name",
    order: SortOrder = "asc",
) -> PaginatedWarehouses:
    ensure_tenant_match(auth, tenant_id)
    return await WarehouseCatalogService(unit.session).list_warehouses(
        auth,
        query=q,
        status=warehouse_status,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/warehouses",
    response_model=WarehouseResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a warehouse",
)
async def create_warehouse(
    tenant_id: UUID,
    payload: WarehouseCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> WarehouseResponse:
    ensure_tenant_match(auth, tenant_id)
    return await WarehouseCatalogService(unit.session).create_warehouse(
        auth,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/warehouses/{warehouse_id}",
    response_model=WarehouseResponse,
    summary="Read a warehouse",
)
async def get_warehouse(
    tenant_id: UUID,
    warehouse_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> WarehouseResponse:
    ensure_tenant_match(auth, tenant_id)
    return await WarehouseCatalogService(unit.session).get_warehouse(auth, warehouse_id)


@router.patch(
    "/{tenant_id}/warehouses/{warehouse_id}",
    response_model=WarehouseResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a warehouse",
)
async def update_warehouse(
    tenant_id: UUID,
    warehouse_id: UUID,
    payload: WarehouseUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> WarehouseResponse:
    ensure_tenant_match(auth, tenant_id)
    return await WarehouseCatalogService(unit.session).update_warehouse(
        auth,
        warehouse_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/warehouses/{warehouse_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Deactivate a warehouse",
)
async def deactivate_warehouse(
    tenant_id: UUID,
    warehouse_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await WarehouseCatalogService(unit.session).deactivate_warehouse(
        auth,
        warehouse_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/warehouses/{warehouse_id}/locations",
    response_model=PaginatedStorageLocations,
    summary="List storage locations",
)
async def list_locations(
    tenant_id: UUID,
    warehouse_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    location_status: Annotated[StorageLocationStatus | None, Query(alias="status")] = None,
    sort: LocationSort = "code",
    order: SortOrder = "asc",
) -> PaginatedStorageLocations:
    ensure_tenant_match(auth, tenant_id)
    return await WarehouseCatalogService(unit.session).list_locations(
        auth,
        warehouse_id,
        query=q,
        status=location_status,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/warehouses/{warehouse_id}/locations",
    response_model=StorageLocationResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a storage location",
)
async def create_location(
    tenant_id: UUID,
    warehouse_id: UUID,
    payload: StorageLocationCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> StorageLocationResponse:
    ensure_tenant_match(auth, tenant_id)
    return await WarehouseCatalogService(unit.session).create_location(
        auth,
        warehouse_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.patch(
    "/{tenant_id}/warehouses/{warehouse_id}/locations/{location_id}",
    response_model=StorageLocationResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a storage location",
)
async def update_location(
    tenant_id: UUID,
    warehouse_id: UUID,
    location_id: UUID,
    payload: StorageLocationUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> StorageLocationResponse:
    ensure_tenant_match(auth, tenant_id)
    return await WarehouseCatalogService(unit.session).update_location(
        auth,
        warehouse_id,
        location_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/warehouses/{warehouse_id}/locations/{location_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Delete a storage location",
)
async def delete_location(
    tenant_id: UUID,
    warehouse_id: UUID,
    location_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await WarehouseCatalogService(unit.session).delete_location(
        auth,
        warehouse_id,
        location_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
