"""Analytics API routes."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, status

from app.modules.auth.dependencies import (
    TenantAuth,
    UnitOfWorkDep,
    enforce_origin,
    ensure_tenant_match,
    require_csrf,
)
from app.modules.analytics.enums import SalesTimeframe
from app.modules.analytics.schemas import (
    DashboardOverviewResponse,
    SalesAnalyticsResponse,
    InventoryAnalyticsResponse,
    PurchaseAnalyticsResponse,
    OrderAnalyticsResponse,
    RecentActivityResponse,
    AnalyticsQueryParams,
)
from app.modules.analytics.services import AnalyticsCatalogService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/{tenant_id}/analytics",
    tags=["Analytics"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "/overview",
    response_model=DashboardOverviewResponse,
    summary="Get dashboard overview metrics",
)
async def get_dashboard_overview(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
) -> DashboardOverviewResponse:
    """Get overall dashboard metrics scoped to the tenant."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    overview = await service.get_dashboard_overview(tenant_id)
    return overview


@router.get(
    "/sales",
    response_model=SalesAnalyticsResponse,
    summary="Get sales analytics",
)
async def get_sales_analytics(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
    params: AnalyticsQueryParams = Depends(),
) -> SalesAnalyticsResponse:
    """Get sales analytics scoped to the tenant."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    analytics = await service.get_sales_analytics(tenant_id, params)
    return analytics


@router.get(
    "/inventory",
    response_model=InventoryAnalyticsResponse,
    summary="Get inventory analytics",
)
async def get_inventory_analytics(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
    params: AnalyticsQueryParams = Depends(),
) -> InventoryAnalyticsResponse:
    """Get inventory analytics scoped to the tenant."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    analytics = await service.get_inventory_analytics(tenant_id, params)
    return analytics


@router.get(
    "/purchases",
    response_model=PurchaseAnalyticsResponse,
    summary="Get purchase analytics",
)
async def get_purchase_analytics(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
    params: AnalyticsQueryParams = Depends(),
) -> PurchaseAnalyticsResponse:
    """Get purchase analytics scoped to the tenant."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    analytics = await service.get_purchase_analytics(tenant_id, params)
    return analytics


@router.get(
    "/orders",
    response_model=OrderAnalyticsResponse,
    summary="Get order analytics",
)
async def get_order_analytics(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
    params: AnalyticsQueryParams = Depends(),
) -> OrderAnalyticsResponse:
    """Get order analytics scoped to the tenant."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    analytics = await service.get_order_analytics(tenant_id, params)
    return analytics


@router.get(
    "/top-products",
    summary="Get top-selling products",
)
async def get_top_products(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
    params: AnalyticsQueryParams = Depends(),
) -> dict:
    """Get top-selling products by revenue."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    return await service.get_top_products(tenant_id, params)


@router.get(
    "/warehouse-performance",
    summary="Get warehouse performance metrics",
)
async def get_warehouse_performance(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
    params: AnalyticsQueryParams = Depends(),
) -> dict:
    """Get warehouse performance and stock distribution."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    return await service.get_warehouse_performance(tenant_id, params)


@router.get(
    "/recent-activities",
    response_model=RecentActivityResponse,
    summary="Get recent business activities",
)
async def get_recent_activities(
    tenant_id: UUID,
    auth: TenantAuth,
    unit: UnitOfWorkDep,
    params: AnalyticsQueryParams = Depends(),
) -> RecentActivityResponse:
    """Get recent business activities scoped to the tenant."""
    ensure_tenant_match(auth, tenant_id)
    service = AnalyticsCatalogService(unit.session)
    activities = await service.get_recent_activities(tenant_id, params)
    return activities