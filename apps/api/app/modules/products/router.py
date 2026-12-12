"""Catalogue routes for products, variants, categories, and units."""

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
from app.modules.products.enums import CategoryStatus, ProductStatus, VariantStatus
from app.modules.products.schemas import (
    CategoryCreate,
    CategoryResponse,
    CategoryUpdate,
    PaginatedCategories,
    PaginatedProducts,
    PaginatedProductVariants,
    PaginatedUnitsOfMeasure,
    ProductCreate,
    ProductDetailResponse,
    ProductResponse,
    ProductUpdate,
    ProductVariantCreate,
    ProductVariantResponse,
    ProductVariantUpdate,
    UnitOfMeasureCreate,
    UnitOfMeasureResponse,
    UnitOfMeasureUpdate,
)
from app.modules.products.services import ProductCatalogService
from app.utils.pagination import PageParams, get_page_params

router = APIRouter(
    prefix="/tenants",
    tags=["Products"],
    dependencies=[Depends(enforce_origin)],
)

PageDep = Annotated[PageParams, Depends(get_page_params)]
UnitSort = Literal["code", "name", "created_at", "updated_at"]
CategorySort = Literal["name", "slug", "sort_order", "created_at", "updated_at"]
ProductSort = Literal["name", "status", "created_at", "updated_at"]
VariantSort = Literal["sku", "name", "created_at", "updated_at"]
SortOrder = Literal["asc", "desc"]


def _client_ip(request: Request) -> str | None:
    return request.client.host if request.client is not None else None


def _user_agent(request: Request) -> str | None:
    return request.headers.get("user-agent")


@router.get(
    "/{tenant_id}/units-of-measure",
    response_model=PaginatedUnitsOfMeasure,
    summary="List units of measure",
)
async def list_units(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    is_active: bool | None = None,
    sort: UnitSort = "code",
    order: SortOrder = "asc",
) -> PaginatedUnitsOfMeasure:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).list_units(
        auth,
        query=q,
        is_active=is_active,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/units-of-measure",
    response_model=UnitOfMeasureResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a unit of measure",
)
async def create_unit(
    tenant_id: UUID,
    payload: UnitOfMeasureCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> UnitOfMeasureResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).create_unit(
        auth,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/units-of-measure/{unit_id}",
    response_model=UnitOfMeasureResponse,
    summary="Read a unit of measure",
)
async def get_unit(
    tenant_id: UUID,
    unit_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> UnitOfMeasureResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).get_unit(auth, unit_id)


@router.patch(
    "/{tenant_id}/units-of-measure/{unit_id}",
    response_model=UnitOfMeasureResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a unit of measure",
)
async def update_unit(
    tenant_id: UUID,
    unit_id: UUID,
    payload: UnitOfMeasureUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> UnitOfMeasureResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).update_unit(
        auth,
        unit_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/units-of-measure/{unit_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Delete an unused unit of measure",
)
async def delete_unit(
    tenant_id: UUID,
    unit_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await ProductCatalogService(unit.session).delete_unit(
        auth,
        unit_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/categories",
    response_model=PaginatedCategories,
    summary="List product categories",
)
async def list_categories(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    category_status: Annotated[CategoryStatus | None, Query(alias="status")] = None,
    parent_id: UUID | None = None,
    sort: CategorySort = "sort_order",
    order: SortOrder = "asc",
) -> PaginatedCategories:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).list_categories(
        auth,
        query=q,
        status=category_status,
        parent_id=parent_id,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/categories",
    response_model=CategoryResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a product category",
)
async def create_category(
    tenant_id: UUID,
    payload: CategoryCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> CategoryResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).create_category(
        auth,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/categories/{category_id}",
    response_model=CategoryResponse,
    summary="Read a product category",
)
async def get_category(
    tenant_id: UUID,
    category_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> CategoryResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).get_category(auth, category_id)


@router.patch(
    "/{tenant_id}/categories/{category_id}",
    response_model=CategoryResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a product category",
)
async def update_category(
    tenant_id: UUID,
    category_id: UUID,
    payload: CategoryUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> CategoryResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).update_category(
        auth,
        category_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/categories/{category_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Delete an unused product category",
)
async def delete_category(
    tenant_id: UUID,
    category_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await ProductCatalogService(unit.session).delete_category(
        auth,
        category_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/products",
    response_model=PaginatedProducts,
    summary="List products",
)
async def list_products(
    tenant_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    product_status: Annotated[ProductStatus | None, Query(alias="status")] = None,
    category_id: UUID | None = None,
    sort: ProductSort = "name",
    order: SortOrder = "asc",
) -> PaginatedProducts:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).list_products(
        auth,
        query=q,
        status=product_status,
        category_id=category_id,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/products",
    response_model=ProductResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a product",
)
async def create_product(
    tenant_id: UUID,
    payload: ProductCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> ProductResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).create_product(
        auth,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/products/{product_id}",
    response_model=ProductDetailResponse,
    summary="Read a product with variants",
)
async def get_product(
    tenant_id: UUID,
    product_id: UUID,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> ProductDetailResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).get_product(auth, product_id)


@router.patch(
    "/{tenant_id}/products/{product_id}",
    response_model=ProductResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a product",
)
async def update_product(
    tenant_id: UUID,
    product_id: UUID,
    payload: ProductUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> ProductResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).update_product(
        auth,
        product_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/products/{product_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Archive a product and its variants",
)
async def archive_product(
    tenant_id: UUID,
    product_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await ProductCatalogService(unit.session).archive_product(
        auth,
        product_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.get(
    "/{tenant_id}/products/{product_id}/variants",
    response_model=PaginatedProductVariants,
    summary="List product variants",
)
async def list_variants(
    tenant_id: UUID,
    product_id: UUID,
    page: PageDep,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
    q: Annotated[str | None, Query(max_length=120)] = None,
    variant_status: Annotated[VariantStatus | None, Query(alias="status")] = None,
    sort: VariantSort = "sku",
    order: SortOrder = "asc",
) -> PaginatedProductVariants:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).list_variants(
        auth,
        product_id,
        query=q,
        status=variant_status,
        offset=page.offset,
        limit=page.limit,
        sort=sort,
        descending=order == "desc",
    )


@router.post(
    "/{tenant_id}/products/{product_id}/variants",
    response_model=ProductVariantResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_csrf)],
    summary="Create a product variant",
)
async def create_variant(
    tenant_id: UUID,
    product_id: UUID,
    payload: ProductVariantCreate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> ProductVariantResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).create_variant(
        auth,
        product_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.patch(
    "/{tenant_id}/products/{product_id}/variants/{variant_id}",
    response_model=ProductVariantResponse,
    dependencies=[Depends(require_csrf)],
    summary="Update a product variant",
)
async def update_variant(
    tenant_id: UUID,
    product_id: UUID,
    variant_id: UUID,
    payload: ProductVariantUpdate,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> ProductVariantResponse:
    ensure_tenant_match(auth, tenant_id)
    return await ProductCatalogService(unit.session).update_variant(
        auth,
        product_id,
        variant_id,
        payload,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )


@router.delete(
    "/{tenant_id}/products/{product_id}/variants/{variant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_csrf)],
    summary="Archive a product variant",
)
async def archive_variant(
    tenant_id: UUID,
    product_id: UUID,
    variant_id: UUID,
    request: Request,
    unit: UnitOfWorkDep,
    auth: TenantAuth,
) -> None:
    ensure_tenant_match(auth, tenant_id)
    await ProductCatalogService(unit.session).archive_variant(
        auth,
        product_id,
        variant_id,
        ip_address=_client_ip(request),
        user_agent=_user_agent(request),
    )
