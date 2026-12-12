"""Catalogue use cases for products, variants, categories, and units."""

import re
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import AppError, ConflictError, NotFoundError
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.common.authorization import require_tenant_permission
from app.modules.products.enums import CategoryStatus, ProductStatus, VariantStatus
from app.modules.products.models import Category, Product, ProductVariant, UnitOfMeasure
from app.modules.products.repositories import (
    CategoryRepository,
    ProductRepository,
    ProductVariantRepository,
    UnitOfMeasureRepository,
)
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

_SLUG_PATTERN = re.compile(r"[^a-z0-9]+")


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _slugify(value: str) -> str:
    slug = _SLUG_PATTERN.sub("-", value.strip().lower()).strip("-")
    if not slug:
        raise AppError(
            "A category slug could not be generated from that value.",
            code="invalid_slug",
            status_code=422,
        )
    return slug


def _unit_response(unit: UnitOfMeasure) -> UnitOfMeasureResponse:
    return UnitOfMeasureResponse.model_validate(unit)


def _category_response(category: Category) -> CategoryResponse:
    return CategoryResponse.model_validate(category)


def _product_response(product: Product, variant_count: int = 0) -> ProductResponse:
    return ProductResponse.model_validate(product).model_copy(
        update={"variant_count": variant_count}
    )


def _variant_response(variant: ProductVariant) -> ProductVariantResponse:
    return ProductVariantResponse.model_validate(variant)


class ProductCatalogService:
    """Tenant-scoped catalogue operations for products and supporting data."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._units = UnitOfMeasureRepository(session)
        self._categories = CategoryRepository(session)
        self._products = ProductRepository(session)
        self._variants = ProductVariantRepository(session)
        self._audit = AuditService()

    # ------------------------------------------------------------------
    # Units of measure
    # ------------------------------------------------------------------
    async def list_units(
        self,
        auth: AuthContext,
        *,
        query: str | None,
        is_active: bool | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedUnitsOfMeasure:
        tenant_id = require_tenant_permission(auth, "product:read")
        rows, total = await self._units.list(
            tenant_id,
            query=_clean(query),
            is_active=is_active,
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedUnitsOfMeasure(
            items=[_unit_response(unit) for unit in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_unit(self, auth: AuthContext, unit_id: UUID) -> UnitOfMeasureResponse:
        tenant_id = require_tenant_permission(auth, "product:read")
        return _unit_response(await self._require_unit(tenant_id, unit_id))

    async def create_unit(
        self,
        auth: AuthContext,
        payload: UnitOfMeasureCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> UnitOfMeasureResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        code = payload.code.strip().upper()
        if await self._units.code_exists(tenant_id, code):
            raise ConflictError("A unit with that code already exists.", code="unit_code_taken")
        unit = UnitOfMeasure(
            tenant_id=tenant_id,
            code=code,
            name=payload.name.strip(),
            allows_fraction=payload.allows_fraction,
            is_active=payload.is_active,
        )
        await self._units.add(unit)
        await self._audit.record(
            "catalog.unit_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="unit_of_measure",
            target_id=unit.id,
            metadata={"code": unit.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _unit_response(unit)

    async def update_unit(
        self,
        auth: AuthContext,
        unit_id: UUID,
        payload: UnitOfMeasureUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> UnitOfMeasureResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        unit = await self._require_unit(tenant_id, unit_id)
        data = payload.model_dump(exclude_unset=True)

        if "code" in data and data["code"] is not None:
            code = str(data["code"]).strip().upper()
            if await self._units.code_exists(tenant_id, code, exclude_id=unit.id):
                raise ConflictError(
                    "A unit with that code already exists.",
                    code="unit_code_taken",
                )
            unit.code = code
        if "name" in data and data["name"] is not None:
            unit.name = str(data["name"]).strip()
        if "allows_fraction" in data and data["allows_fraction"] is not None:
            unit.allows_fraction = bool(data["allows_fraction"])
        if "is_active" in data and data["is_active"] is not None:
            unit.is_active = bool(data["is_active"])

        await self._session.flush()
        await self._audit.record(
            "catalog.unit_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="unit_of_measure",
            target_id=unit.id,
            metadata={"code": unit.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _unit_response(unit)

    async def delete_unit(
        self,
        auth: AuthContext,
        unit_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "product:write")
        unit = await self._require_unit(tenant_id, unit_id)
        if await self._units.is_referenced(tenant_id, unit.id):
            raise ConflictError(
                "This unit is used by a product and cannot be deleted.",
                code="unit_in_use",
            )
        code = unit.code
        await self._units.delete(unit)
        await self._audit.record(
            "catalog.unit_deleted",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="unit_of_measure",
            target_id=unit_id,
            metadata={"code": code},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    # ------------------------------------------------------------------
    # Categories
    # ------------------------------------------------------------------
    async def list_categories(
        self,
        auth: AuthContext,
        *,
        query: str | None,
        status: CategoryStatus | None,
        parent_id: UUID | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedCategories:
        tenant_id = require_tenant_permission(auth, "product:read")
        rows, total = await self._categories.list(
            tenant_id,
            query=_clean(query),
            status=status.value if status else None,
            parent_id=parent_id,
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedCategories(
            items=[_category_response(category) for category in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_category(self, auth: AuthContext, category_id: UUID) -> CategoryResponse:
        tenant_id = require_tenant_permission(auth, "product:read")
        return _category_response(await self._require_category(tenant_id, category_id))

    async def create_category(
        self,
        auth: AuthContext,
        payload: CategoryCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> CategoryResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        await self._validate_parent(tenant_id, payload.parent_id)
        slug = _slugify(payload.slug or payload.name)
        if await self._categories.slug_exists(tenant_id, slug):
            raise ConflictError(
                "A category with that slug already exists.",
                code="category_slug_taken",
            )
        category = Category(
            tenant_id=tenant_id,
            parent_id=payload.parent_id,
            name=payload.name.strip(),
            slug=slug,
            description=_clean(payload.description),
            status=CategoryStatus.ACTIVE.value,
            sort_order=payload.sort_order,
        )
        await self._categories.add(category)
        await self._audit.record(
            "catalog.category_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="category",
            target_id=category.id,
            metadata={"slug": category.slug},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _category_response(category)

    async def update_category(
        self,
        auth: AuthContext,
        category_id: UUID,
        payload: CategoryUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> CategoryResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        category = await self._require_category(tenant_id, category_id)
        data = payload.model_dump(exclude_unset=True)

        if "parent_id" in data:
            parent_id = data["parent_id"]
            await self._validate_parent(tenant_id, parent_id, category.id)
            category.parent_id = parent_id
        if "name" in data and data["name"] is not None:
            category.name = str(data["name"]).strip()
        if "slug" in data:
            slug = _slugify(str(data["slug"])) if data["slug"] else _slugify(category.name)
            if await self._categories.slug_exists(tenant_id, slug, exclude_id=category.id):
                raise ConflictError(
                    "A category with that slug already exists.",
                    code="category_slug_taken",
                )
            category.slug = slug
        if "description" in data:
            category.description = _clean(data["description"])
        if "status" in data and data["status"] is not None:
            category.status = CategoryStatus(data["status"]).value
        if "sort_order" in data and data["sort_order"] is not None:
            category.sort_order = int(data["sort_order"])

        await self._session.flush()
        await self._audit.record(
            "catalog.category_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="category",
            target_id=category.id,
            metadata={"slug": category.slug},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _category_response(category)

    async def delete_category(
        self,
        auth: AuthContext,
        category_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "product:write")
        category = await self._require_category(tenant_id, category_id)
        if await self._categories.has_children(tenant_id, category.id):
            raise ConflictError(
                "This category has child categories and cannot be deleted.",
                code="category_has_children",
            )
        if await self._categories.is_referenced(tenant_id, category.id):
            raise ConflictError(
                "This category is used by a product and cannot be deleted.",
                code="category_in_use",
            )
        slug = category.slug
        await self._categories.delete(category)
        await self._audit.record(
            "catalog.category_deleted",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="category",
            target_id=category_id,
            metadata={"slug": slug},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    # ------------------------------------------------------------------
    # Products
    # ------------------------------------------------------------------
    async def list_products(
        self,
        auth: AuthContext,
        *,
        query: str | None,
        status: ProductStatus | None,
        category_id: UUID | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedProducts:
        tenant_id = require_tenant_permission(auth, "product:read")
        rows, total = await self._products.list(
            tenant_id,
            query=_clean(query),
            status=status.value if status else None,
            category_id=category_id,
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedProducts(
            items=[_product_response(product, count) for product, count in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_product(self, auth: AuthContext, product_id: UUID) -> ProductDetailResponse:
        tenant_id = require_tenant_permission(auth, "product:read")
        product = await self._require_product(tenant_id, product_id)
        variants, total = await self._variants.list_for_product(
            tenant_id,
            product.id,
            query=None,
            status=None,
            offset=0,
            limit=500,
            sort="sku",
            descending=False,
        )
        response = ProductDetailResponse.model_validate(product).model_copy(
            update={
                "variant_count": total,
                "variants": [_variant_response(variant) for variant in variants],
            }
        )
        return response

    async def create_product(
        self,
        auth: AuthContext,
        payload: ProductCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> ProductResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        if payload.category_id is not None:
            await self._require_category(tenant_id, payload.category_id)
        if payload.unit_of_measure_id is not None:
            await self._require_unit(tenant_id, payload.unit_of_measure_id)
        product = Product(
            tenant_id=tenant_id,
            category_id=payload.category_id,
            unit_of_measure_id=payload.unit_of_measure_id,
            name=payload.name.strip(),
            description=_clean(payload.description),
            status=ProductStatus.ACTIVE.value,
        )
        await self._products.add(product)
        await self._audit.record(
            "catalog.product_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="product",
            target_id=product.id,
            metadata={"name": product.name},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _product_response(product)

    async def update_product(
        self,
        auth: AuthContext,
        product_id: UUID,
        payload: ProductUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> ProductResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        product = await self._require_product(tenant_id, product_id)
        data = payload.model_dump(exclude_unset=True)

        if "category_id" in data:
            category_id = data["category_id"]
            if category_id is not None:
                await self._require_category(tenant_id, category_id)
            product.category_id = category_id
        if "unit_of_measure_id" in data:
            unit_id = data["unit_of_measure_id"]
            if unit_id is not None:
                await self._require_unit(tenant_id, unit_id)
            product.unit_of_measure_id = unit_id
        if "name" in data and data["name"] is not None:
            product.name = str(data["name"]).strip()
        if "description" in data:
            product.description = _clean(data["description"])
        if "status" in data and data["status"] is not None:
            product.status = ProductStatus(data["status"]).value
            if product.status == ProductStatus.ARCHIVED.value:
                await self._products.archive_variants(tenant_id, product.id)

        await self._session.flush()
        await self._audit.record(
            "catalog.product_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="product",
            target_id=product.id,
            metadata={"name": product.name},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _product_response(product)

    async def archive_product(
        self,
        auth: AuthContext,
        product_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "product:write")
        product = await self._require_product(tenant_id, product_id)
        product.status = ProductStatus.ARCHIVED.value
        await self._products.archive_variants(tenant_id, product.id)
        await self._session.flush()
        await self._audit.record(
            "catalog.product_archived",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="product",
            target_id=product.id,
            metadata={"name": product.name},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    # ------------------------------------------------------------------
    # Variants
    # ------------------------------------------------------------------
    async def list_variants(
        self,
        auth: AuthContext,
        product_id: UUID,
        *,
        query: str | None,
        status: VariantStatus | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedProductVariants:
        tenant_id = require_tenant_permission(auth, "product:read")
        await self._require_product(tenant_id, product_id)
        rows, total = await self._variants.list_for_product(
            tenant_id,
            product_id,
            query=_clean(query),
            status=status.value if status else None,
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedProductVariants(
            items=[_variant_response(variant) for variant in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_variant(
        self,
        auth: AuthContext,
        product_id: UUID,
        payload: ProductVariantCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> ProductVariantResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        product = await self._require_product(tenant_id, product_id)
        if product.status == ProductStatus.ARCHIVED.value:
            raise ConflictError(
                "Archived products cannot receive new variants.",
                code="product_archived",
            )

        sku = payload.sku.strip()
        if await self._variants.sku_exists(tenant_id, sku):
            raise ConflictError("A variant with that SKU already exists.", code="sku_taken")
        barcode = _clean(payload.barcode)
        if barcode is not None and await self._variants.barcode_exists(tenant_id, barcode):
            raise ConflictError(
                "A variant with that barcode already exists.",
                code="barcode_taken",
            )

        make_default = payload.is_default or (
            await self._variants.get_default(tenant_id, product_id) is None
        )
        if make_default:
            await self._variants.clear_default(product_id)

        variant = ProductVariant(
            tenant_id=tenant_id,
            product_id=product_id,
            sku=sku,
            name=payload.name.strip(),
            barcode=barcode,
            price_minor=payload.price_minor,
            cost_minor=payload.cost_minor,
            currency=payload.currency.strip().upper(),
            attributes=payload.attributes,
            is_default=make_default,
            status=VariantStatus.ACTIVE.value,
        )
        await self._variants.add(variant)
        await self._audit.record(
            "catalog.variant_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="product_variant",
            target_id=variant.id,
            metadata={"sku": variant.sku, "product_id": str(product_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _variant_response(variant)

    async def update_variant(
        self,
        auth: AuthContext,
        product_id: UUID,
        variant_id: UUID,
        payload: ProductVariantUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> ProductVariantResponse:
        tenant_id = require_tenant_permission(auth, "product:write")
        await self._require_product(tenant_id, product_id)
        variant = await self._require_variant(tenant_id, product_id, variant_id)
        data = payload.model_dump(exclude_unset=True)

        if "sku" in data and data["sku"] is not None:
            sku = str(data["sku"]).strip()
            if await self._variants.sku_exists(tenant_id, sku, exclude_id=variant.id):
                raise ConflictError(
                    "A variant with that SKU already exists.",
                    code="sku_taken",
                )
            variant.sku = sku
        if "name" in data and data["name"] is not None:
            variant.name = str(data["name"]).strip()
        if "barcode" in data:
            barcode = _clean(data["barcode"])
            if barcode is not None and await self._variants.barcode_exists(
                tenant_id, barcode, exclude_id=variant.id
            ):
                raise ConflictError(
                    "A variant with that barcode already exists.",
                    code="barcode_taken",
                )
            variant.barcode = barcode
        if "price_minor" in data and data["price_minor"] is not None:
            variant.price_minor = int(data["price_minor"])
        if "cost_minor" in data and data["cost_minor"] is not None:
            variant.cost_minor = int(data["cost_minor"])
        if "currency" in data and data["currency"] is not None:
            variant.currency = str(data["currency"]).strip().upper()
        if "attributes" in data and data["attributes"] is not None:
            variant.attributes = data["attributes"]
        if "is_default" in data and data["is_default"] is not None:
            if data["is_default"]:
                await self._variants.clear_default(product_id, except_id=variant.id)
            variant.is_default = bool(data["is_default"])
        if "status" in data and data["status"] is not None:
            next_status = VariantStatus(data["status"])
            variant.status = next_status.value
            if next_status is VariantStatus.ARCHIVED and variant.is_default:
                await self._variants.clear_default(product_id)
                variant.is_default = False
                await self._session.flush()
                replacement = await self._variants.first_active(tenant_id, product_id)
                if replacement is not None:
                    replacement.is_default = True

        await self._session.flush()
        await self._audit.record(
            "catalog.variant_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="product_variant",
            target_id=variant.id,
            metadata={"sku": variant.sku, "product_id": str(product_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _variant_response(variant)

    async def archive_variant(
        self,
        auth: AuthContext,
        product_id: UUID,
        variant_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "product:write")
        await self._require_product(tenant_id, product_id)
        variant = await self._require_variant(tenant_id, product_id, variant_id)
        was_default = variant.is_default
        variant.status = VariantStatus.ARCHIVED.value
        variant.is_default = False
        if was_default:
            await self._variants.clear_default(product_id)
            await self._session.flush()
            replacement = await self._variants.first_active(tenant_id, product_id)
            if replacement is not None:
                replacement.is_default = True
        await self._session.flush()
        await self._audit.record(
            "catalog.variant_archived",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="product_variant",
            target_id=variant.id,
            metadata={"sku": variant.sku, "product_id": str(product_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    async def _require_unit(self, tenant_id: UUID, unit_id: UUID) -> UnitOfMeasure:
        unit = await self._units.get(tenant_id, unit_id)
        if unit is None:
            raise NotFoundError("Unit of measure not found.", code="unit_not_found")
        return unit

    async def _require_category(self, tenant_id: UUID, category_id: UUID) -> Category:
        category = await self._categories.get(tenant_id, category_id)
        if category is None:
            raise NotFoundError("Category not found.", code="category_not_found")
        return category

    async def _require_product(self, tenant_id: UUID, product_id: UUID) -> Product:
        product = await self._products.get(tenant_id, product_id)
        if product is None:
            raise NotFoundError("Product not found.", code="product_not_found")
        return product

    async def _require_variant(
        self, tenant_id: UUID, product_id: UUID, variant_id: UUID
    ) -> ProductVariant:
        variant = await self._variants.get_for_product(tenant_id, product_id, variant_id)
        if variant is None:
            raise NotFoundError("Variant not found.", code="variant_not_found")
        return variant

    async def _validate_parent(
        self,
        tenant_id: UUID,
        parent_id: UUID | None,
        category_id: UUID | None = None,
    ) -> None:
        if parent_id is None:
            return
        if category_id is not None and parent_id == category_id:
            raise ConflictError(
                "A category cannot be its own parent.",
                code="category_cycle",
            )
        current: UUID | None = parent_id
        seen: set[UUID] = set()
        while current is not None:
            if current in seen:
                raise ConflictError("Category hierarchy contains a cycle.", code="category_cycle")
            seen.add(current)
            parent = await self._categories.get(tenant_id, current)
            if parent is None:
                raise NotFoundError("Parent category not found.", code="category_not_found")
            if category_id is not None and parent.id == category_id:
                raise ConflictError(
                    "A category cannot be moved below one of its descendants.",
                    code="category_cycle",
                )
            current = parent.parent_id
