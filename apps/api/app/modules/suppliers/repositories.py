"""Persistence access for suppliers and their contacts."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.suppliers.models import Supplier, SupplierContact

SUPPLIER_SORT_COLUMNS = {
    "code": Supplier.code,
    "name": Supplier.name,
    "status": Supplier.status,
    "created_at": Supplier.created_at,
    "updated_at": Supplier.updated_at,
}
CONTACT_SORT_COLUMNS = {
    "name": SupplierContact.name,
    "created_at": SupplierContact.created_at,
    "updated_at": SupplierContact.updated_at,
}


def _ordered(column: Any, descending: bool) -> Any:
    return column.desc() if descending else column.asc()


class SupplierRepository:
    """Tenant-scoped supplier access with contact aggregates."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID, supplier_id: UUID) -> Supplier | None:
        result = await self._session.execute(
            select(Supplier).where(
                Supplier.tenant_id == tenant_id,
                Supplier.id == supplier_id,
            )
        )
        return result.scalar_one_or_none()

    async def list(
        self,
        tenant_id: UUID,
        *,
        query: str | None,
        status: str | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> tuple[list[tuple[Supplier, int]], int]:
        filters = [Supplier.tenant_id == tenant_id]
        if query:
            pattern = f"%{query}%"
            filters.append(
                or_(
                    Supplier.code.ilike(pattern),
                    Supplier.name.ilike(pattern),
                    Supplier.email.ilike(pattern),
                )
            )
        if status is not None:
            filters.append(Supplier.status == status)

        contact_counts = (
            select(
                SupplierContact.supplier_id.label("supplier_id"),
                func.count().label("contact_count"),
            )
            .where(SupplierContact.tenant_id == tenant_id)
            .group_by(SupplierContact.supplier_id)
            .subquery()
        )

        column = SUPPLIER_SORT_COLUMNS.get(sort, Supplier.name)
        rows = await self._session.execute(
            select(Supplier, func.coalesce(contact_counts.c.contact_count, 0))
            .outerjoin(contact_counts, contact_counts.c.supplier_id == Supplier.id)
            .where(*filters)
            .order_by(_ordered(column, descending), Supplier.name.asc())
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(Supplier).where(*filters)
        )
        return [(supplier, int(count)) for supplier, count in rows.all()], int(total.scalar_one())

    async def code_exists(
        self,
        tenant_id: UUID,
        code: str,
        *,
        exclude_id: UUID | None = None,
    ) -> bool:
        filters = [Supplier.tenant_id == tenant_id, Supplier.code == code]
        if exclude_id is not None:
            filters.append(Supplier.id != exclude_id)
        result = await self._session.execute(
            select(func.count()).select_from(Supplier).where(*filters)
        )
        return bool(result.scalar_one())

    async def add(self, supplier: Supplier) -> Supplier:
        self._session.add(supplier)
        await self._session.flush()
        return supplier


class SupplierContactRepository:
    """Tenant-scoped supplier contact access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(
        self, tenant_id: UUID, supplier_id: UUID, contact_id: UUID
    ) -> SupplierContact | None:
        result = await self._session.execute(
            select(SupplierContact).where(
                SupplierContact.tenant_id == tenant_id,
                SupplierContact.supplier_id == supplier_id,
                SupplierContact.id == contact_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_supplier(
        self,
        tenant_id: UUID,
        supplier_id: UUID,
        *,
        query: str | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> tuple[list[SupplierContact], int]:
        filters = [
            SupplierContact.tenant_id == tenant_id,
            SupplierContact.supplier_id == supplier_id,
        ]
        if query:
            pattern = f"%{query}%"
            filters.append(
                or_(
                    SupplierContact.name.ilike(pattern),
                    SupplierContact.email.ilike(pattern),
                    SupplierContact.title.ilike(pattern),
                )
            )

        column = CONTACT_SORT_COLUMNS.get(sort, SupplierContact.name)
        rows = await self._session.execute(
            select(SupplierContact)
            .where(*filters)
            .order_by(_ordered(column, descending))
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(SupplierContact).where(*filters)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def clear_primary(self, supplier_id: UUID, *, except_id: UUID | None = None) -> None:
        statement = update(SupplierContact).where(
            SupplierContact.supplier_id == supplier_id,
            SupplierContact.is_primary.is_(True),
        )
        if except_id is not None:
            statement = statement.where(SupplierContact.id != except_id)
        await self._session.execute(statement.values(is_primary=False))

    async def get_primary(self, tenant_id: UUID, supplier_id: UUID) -> SupplierContact | None:
        result = await self._session.execute(
            select(SupplierContact).where(
                SupplierContact.tenant_id == tenant_id,
                SupplierContact.supplier_id == supplier_id,
                SupplierContact.is_primary.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def add(self, contact: SupplierContact) -> SupplierContact:
        self._session.add(contact)
        await self._session.flush()
        return contact

    async def delete(self, contact: SupplierContact) -> None:
        await self._session.delete(contact)
        await self._session.flush()
