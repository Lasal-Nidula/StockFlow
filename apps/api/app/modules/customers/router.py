"""Customer management routes."""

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
from app.modules.customers.enums import CustomerStatus
from app.modules.customers.schemas import (
    CustomerCreate,
    CustomerUpdate,
    CustomerResponse,
    PaginatedCustomers,
)
from app.modules.customers.services import CustomerCatalogService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/{tenant_id}/customers",
    tags=["Customers"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "",
    response_model=PaginatedCustomers,
    summary="List customers",
)
async def list_customers(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    status: CustomerStatus | None = None,
) -> PaginatedCustomers:
    ensure_tenant_match(auth, tenant_id)
    service = CustomerCatalogService(unit.session)
    
    return await service.list_customers(tenant_id, page, status, q)


@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create customer",
)
async def create_customer(
    tenant_id: UUID,
    payload: CustomerCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> CustomerResponse:
    ensure_tenant_match(auth, tenant_id)
    service = CustomerCatalogService(unit.session)
    movement = await service.create_customer(
        auth, payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
    return movement


@router.get(
    "/{customer_id}",
    response_model=CustomerResponse,
    summary="Retrieve customer",
)
async def get_customer(
    tenant_id: UUID,
    customer_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> CustomerResponse:
    ensure_tenant_match(auth, tenant_id)
    service = CustomerCatalogService(unit.session)
    customer = await service._get_customer(tenant_id, customer_id)
    return await service._get_customer_response(customer)


@router.patch(
    "/{customer_id}",
    response_model=CustomerResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update customer",
)
async def update_customer(
    tenant_id: UUID,
    customer_id: UUID,
    payload: CustomerUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> CustomerResponse:
    ensure_tenant_match(auth, tenant_id)
    service = CustomerCatalogService(unit.session)
    customer = await service.update_customer(auth, customer_id, payload,
        ip_address=_client_ip(request), user_agent=_user_agent(request))
    return customer


@router.patch(
    "/{customer_id}/deactivate",
    response_model=CustomerResponse,
    dependencies=[Depends(require_csrf)],
    summary="Deactivate customer",
)
async def deactivate_customer(
    tenant_id: UUID,
    customer_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> CustomerResponse:
    ensure_tenant_match(auth, tenant_id)
    service = CustomerCatalogService(unit.session)
    customer = await service.deactivate_customer(auth, customer_id,
        ip_address=_client_ip(request), user_agent=_user_agent(request))
    return customer
