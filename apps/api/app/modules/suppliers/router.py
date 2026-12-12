"""Supplier directory routes."""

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
from app.modules.suppliers.enums import SupplierStatus
from app.modules.suppliers.schemas import (
    PaginatedSupplierContacts,
    PaginatedSuppliers,
    SupplierContactCreate,
    SupplierContactResponse,
    SupplierContactUpdate,
    SupplierCreate,
    SupplierDetailResponse,
    SupplierResponse,
    SupplierUpdate,
)
from app.modules.suppliers.services import SupplierCatalogService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/tenants",
    tags=["Suppliers"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]
SupplierSort = Literal["code", "name", "status", "created_at", "updated_at"]
ContactSort = Literal["name", "created_at", "updated_at"]
SortOrder = Literal["asc", "desc"]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "/{tenant_id}/suppliers",
    response_model=PaginatedSuppliers,
    summary="List suppliers",
)
async def list_suppliers(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    supplier_status: Annotated[SupplierStatus | None, Query(alias="status")] = None,
    sort: SupplierSort = "name",
    order: SortOrder = "asc",
) -> PaginatedSuppliers:
    ensure_tenant_match(auth, tenant_id)
    return await SupplierCatalogService(unit.session).list_suppliers(
        auth,
        query=q,
        status=supplier_status,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/suppliers",
    response_model=SupplierResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a supplier",
)
async def create_supplier(
    tenant_id: UUID,
    payload: SupplierCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SupplierResponse:
    ensure_tenant_match(auth, tenant_id)
    return await SupplierCatalogService(unit.session).create_supplier(
        auth,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/suppliers/{supplier_id}",
    response_model=SupplierDetailResponse,
    summary="Read a supplier with contacts",
)
async def get_supplier(
    tenant_id: UUID,
    supplier_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SupplierDetailResponse:
    ensure_tenant_match(auth, tenant_id)
    return await SupplierCatalogService(unit.session).get_supplier(auth, supplier_id)


@router.patch(
    "/{tenant_id}/suppliers/{supplier_id}",
    response_model=SupplierResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a supplier",
)
async def update_supplier(
    tenant_id: UUID,
    supplier_id: UUID,
    payload: SupplierUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SupplierResponse:
    ensure_tenant_match(auth, tenant_id)
    return await SupplierCatalogService(unit.session).update_supplier(
        auth,
        supplier_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/suppliers/{supplier_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Archive a supplier",
)
async def archive_supplier(
    tenant_id: UUID,
    supplier_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await SupplierCatalogService(unit.session).archive_supplier(
        auth,
        supplier_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/suppliers/{supplier_id}/contacts",
    response_model=PaginatedSupplierContacts,
    summary="List supplier contacts",
)
async def list_contacts(
    tenant_id: UUID,
    supplier_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    sort: ContactSort = "name",
    order: SortOrder = "asc",
) -> PaginatedSupplierContacts:
    ensure_tenant_match(auth, tenant_id)
    return await SupplierCatalogService(unit.session).list_contacts(
        auth,
        supplier_id,
        query=q,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/suppliers/{supplier_id}/contacts",
    response_model=SupplierContactResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a supplier contact",
)
async def create_contact(
    tenant_id: UUID,
    supplier_id: UUID,
    payload: SupplierContactCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SupplierContactResponse:
    ensure_tenant_match(auth, tenant_id)
    return await SupplierCatalogService(unit.session).create_contact(
        auth,
        supplier_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.patch(
    "/{tenant_id}/suppliers/{supplier_id}/contacts/{contact_id}",
    response_model=SupplierContactResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a supplier contact",
)
async def update_contact(
    tenant_id: UUID,
    supplier_id: UUID,
    contact_id: UUID,
    payload: SupplierContactUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> SupplierContactResponse:
    ensure_tenant_match(auth, tenant_id)
    return await SupplierCatalogService(unit.session).update_contact(
        auth,
        supplier_id,
        contact_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/suppliers/{supplier_id}/contacts/{contact_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Delete a supplier contact",
)
async def delete_contact(
    tenant_id: UUID,
    supplier_id: UUID,
    contact_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await SupplierCatalogService(unit.session).delete_contact(
        auth,
        supplier_id,
        contact_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
