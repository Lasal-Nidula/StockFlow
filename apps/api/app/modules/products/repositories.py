"""Persistence access for products, variants, categories, and units.

Repositories never commit; the request unit of work owns transaction boundaries.
Every query also filters by tenant as defence in depth alongside RLS.
"""

from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.products.enums import ProductStatus, VariantStatus
from app.modules.products.models import Category, Product, ProductVariant, UnitOfMeasure

PRODUCT_SORT_COLUMNS = {
    "name": Product.name,
    "status": Product.status,
    "created_at": Product.created_at,
    "updated_at": Product.updated_at,
}
CATEGORY_SORT_COLUMNS = {
    "name": Category.name,
    "slug": Category.slug,
    "sort_order": Category.sort_order,
    "created_at": Category.created_at,
    "updated_at": Category.updated_at,
}
UNIT_SORT_COLUMNS = {
    "code": UnitOfMeasure.code,
    "name": UnitOfMeasure.name,
    "created_at": UnitOfMeasure.created_at,
    "updated_at": UnitOfMeasure.updated_at,
}
VARIANT_SORT_COLUMNS = {
    "sku": ProductVariant.sku,
    "name": ProductVariant.name,
    "created_at": ProductVariant.created_at,
    "updated_at": ProductVariant.updated_at,
}


def _ordered(column: Any, descending: bool) -> Any:
    return column.desc() if descending else column.asc()


class UnitOfMeasureRepository:
    """Tenant-scoped unit of measure access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID, unit_id: UUID) -> UnitOfMeasure | None:
        result = await self._session.execute(
            select(UnitOfMeasure).where(
                UnitOfMeasure.tenant_id == tenant_id,
                UnitOfMeasure.id == unit_id,
            )
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        tenant_id: UUID,
        *,
        query: str | None,
        is_active: bool | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> tuple[list[UnitOfMeasure], int]:
        filters = [UnitOfMeasure.tenant_id == tenant_id]
        if query:
            pattern = f"%{query}%"
            filters.append(
                or_(UnitOfMeasure.code.ilike(pattern), UnitOfMeasure.name.ilike(pattern))
            )
        if is_active is not None:
            filters.append(UnitOfMeasure.is_active.is_(is_active))

        column = UNIT_SORT_COLUMNS.get(sort, UnitOfMeasure.code)
        rows = await self._session.execute(
            select(UnitOfMeasure)
            .where(*filters)
            .order_by(_ordered(column, descending))
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(UnitOfMeasure).where(*filters)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def code_exists(
        self, tenant_id: UUID, code: str, *, exclude_id: UUID | None = None
    ) -> bool:
        filters = [UnitOfMeasure.tenant_id == tenant_id, UnitOfMeasure.code == code]
        if exclude_id is not None:
            filters.append(UnitOfMeasure.id != exclude_id)
        result = await self._session.execute(
            select(func.count()).select_from(UnitOfMeasure).where(*filters)
        )
        return bool(result.scalar_one())

    async def is_referenced(self, tenant_id: UUID, unit_id: UUID) -> bool:
        result = await self._session.execute(
            select(func.count())
            .select_from(Product)
            .where(Product.tenant_id == tenant_id, Product.unit_of_measure_id == unit_id)
        )
        return bool(result.scalar_one())

    async def add(self, unit: UnitOfMeasure) -> UnitOfMeasure:
        self._session.add(unit)
        await self._session.flush()
        return unit

    async def delete(self, unit: UnitOfMeasure) -> None:
        await self._session.delete(unit)
        await self._session.flush()


class CategoryRepository:
    """Tenant-scoped category access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID, category_id: UUID) -> Category | None:
        result = await self._session.execute(
            select(Category).where(
                Category.tenant_id == tenant_id,
                Category.id == category_id,
            )
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        tenant_id: UUID,
        *,
        query: str | None,
        status: str | None,
        parent_id: UUID | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> tuple[list[Category], int]:
        filters = [Category.tenant_id == tenant_id]
        if query:
            pattern = f"%{query}%"
            filters.append(or_(Category.name.ilike(pattern), Category.slug.ilike(pattern)))
        if status is not None:
            filters.append(Category.status == status)
        if parent_id is not None:
            filters.append(Category.parent_id == parent_id)

        column = CATEGORY_SORT_COLUMNS.get(sort, Category.sort_order)
        rows = await self._session.execute(
            select(Category)
            .where(*filters)
            .order_by(_ordered(column, descending), Category.name.asc())
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(Category).where(*filters)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def slug_exists(
        self,
        tenant_id: UUID,
        slug: str,
        *,
        exclude_id: UUID | None = None,
    ) -> bool:
        filters = [Category.tenant_id == tenant_id, Category.slug == slug]
        if exclude_id is not None:
            filters.append(Category.id != exclude_id)
        result = await self._session.execute(
            select(func.count()).select_from(Category).where(*filters)
        )
        return bool(result.scalar_one())

    async def has_children(self, tenant_id: UUID, category_id: UUID) -> bool:
        result = await self._session.execute(
            select(func.count())
            .select_from(Category)
            .where(Category.tenant_id == tenant_id, Category.parent_id == category_id)
        )
        return bool(result.scalar_one())

    async def is_referenced(self, tenant_id: UUID, category_id: UUID) -> bool:
        result = await self._session.execute(
            select(func.count())
            .select_from(Product)
            .where(Product.tenant_id == tenant_id, Product.category_id == category_id)
        )
        return bool(result.scalar_one())

    async def add(self, category: Category) -> Category:
        self._session.add(category)
        await self._session.flush()
        return category

    async def delete(self, category: Category) -> None:
        await self._session.delete(category)
        await self._session.flush()


class ProductRepository:
    """Tenant-scoped product access with variant aggregates."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID, product_id: UUID) -> Product | None:
        result = await self._session.execute(
            select(Product).where(
                Product.tenant_id == tenant_id,
                Product.id == product_id,
            )
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        tenant_id: UUID,
        *,
        query: str | None,
        status: str | None,
        category_id: UUID | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> tuple[list[tuple[Product, int]], int]:
        filters = [Product.tenant_id == tenant_id]
        if query:
            pattern = f"%{query}%"
            filters.append(or_(Product.name.ilike(pattern), Product.description.ilike(pattern)))
        if status is not None:
            filters.append(Product.status == status)
        if category_id is not None:
            filters.append(Product.category_id == category_id)

        variant_counts = (
            select(
                ProductVariant.product_id.label("product_id"),
                func.count().label("variant_count"),
            )
            .where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.status == VariantStatus.ACTIVE.value,
            )
            .group_by(ProductVariant.product_id)
            .subquery()
        )

        column = PRODUCT_SORT_COLUMNS.get(sort, Product.name)
        rows = await self._session.execute(
            select(Product, func.coalesce(variant_counts.c.variant_count, 0))
            .outerjoin(variant_counts, variant_counts.c.product_id == Product.id)
            .where(*filters)
            .order_by(_ordered(column, descending), Product.name.asc())
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(Product).where(*filters)
        )
        return [(product, int(count)) for product, count in rows.all()], int(total.scalar_one())

    async def add(self, product: Product) -> Product:
        self._session.add(product)
        await self._session.flush()
        return product

    async def archive_variants(self, tenant_id: UUID, product_id: UUID) -> None:
        await self._session.execute(
            update(ProductVariant)
            .where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.product_id == product_id,
            )
            .values(status=VariantStatus.ARCHIVED.value, is_default=False)
        )


class ProductVariantRepository:
    """Tenant-scoped variant access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID, variant_id: UUID) -> ProductVariant | None:
        result = await self._session.execute(
            select(ProductVariant).where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.id == variant_id,
            )
        )
        return result.scalar_one_or_none()

    async def get_for_product(
        self, tenant_id: UUID, product_id: UUID, variant_id: UUID
    ) -> ProductVariant | None:
        result = await self._session.execute(
            select(ProductVariant).where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.product_id == product_id,
                ProductVariant.id == variant_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_product(
        self,
        tenant_id: UUID,
        product_id: UUID,
        *,
        query: str | None,
        status: str | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> tuple[list[ProductVariant], int]:
        filters = [
            ProductVariant.tenant_id == tenant_id,
            ProductVariant.product_id == product_id,
        ]
        if query:
            pattern = f"%{query}%"
            filters.append(
                or_(
                    ProductVariant.sku.ilike(pattern),
                    ProductVariant.name.ilike(pattern),
                    ProductVariant.barcode.ilike(pattern),
                )
            )
        if status is not None:
            filters.append(ProductVariant.status == status)

        column = VARIANT_SORT_COLUMNS.get(sort, ProductVariant.sku)
        rows = await self._session.execute(
            select(ProductVariant)
            .where(*filters)
            .order_by(_ordered(column, descending))
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(ProductVariant).where(*filters)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def sku_exists(
        self,
        tenant_id: UUID,
        sku: str,
        *,
        exclude_id: UUID | None = None,
    ) -> bool:
        filters = [ProductVariant.tenant_id == tenant_id, ProductVariant.sku == sku]
        if exclude_id is not None:
            filters.append(ProductVariant.id != exclude_id)
        result = await self._session.execute(
            select(func.count()).select_from(ProductVariant).where(*filters)
        )
        return bool(result.scalar_one())

    async def barcode_exists(
        self,
        tenant_id: UUID,
        barcode: str,
        *,
        exclude_id: UUID | None = None,
    ) -> bool:
        filters = [ProductVariant.tenant_id == tenant_id, ProductVariant.barcode == barcode]
        if exclude_id is not None:
            filters.append(ProductVariant.id != exclude_id)
        result = await self._session.execute(
            select(func.count()).select_from(ProductVariant).where(*filters)
        )
        return bool(result.scalar_one())

    async def get_default(self, tenant_id: UUID, product_id: UUID) -> ProductVariant | None:
        result = await self._session.execute(
            select(ProductVariant).where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.product_id == product_id,
                ProductVariant.is_default.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def first_active(self, tenant_id: UUID, product_id: UUID) -> ProductVariant | None:
        result = await self._session.execute(
            select(ProductVariant)
            .where(
                ProductVariant.tenant_id == tenant_id,
                ProductVariant.product_id == product_id,
                ProductVariant.status == VariantStatus.ACTIVE.value,
            )
            .order_by(ProductVariant.created_at.asc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def clear_default(self, product_id: UUID, *, except_id: UUID | None = None) -> None:
        statement = update(ProductVariant).where(
            ProductVariant.product_id == product_id,
            ProductVariant.is_default.is_(True),
        )
        if except_id is not None:
            statement = statement.where(ProductVariant.id != except_id)
        await self._session.execute(statement.values(is_default=False))

    async def add(self, variant: ProductVariant) -> ProductVariant:
        self._session.add(variant)
        await self._session.flush()
        return variant

    async def delete(self, variant: ProductVariant) -> None:
        await self._session.delete(variant)
        await self._session.flush()


def product_status_values() -> tuple[str, ...]:
    """Return product status values for service-side validation."""
    return tuple(status.value for status in ProductStatus)
