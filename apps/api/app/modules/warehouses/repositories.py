"""Persistence access for warehouses and storage locations."""

from typing import Any
from uuid import UUID

from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.warehouses.models import StorageLocation, Warehouse

WAREHOUSE_SORT_COLUMNS = {
    "code": Warehouse.code,
    "name": Warehouse.name,
    "status": Warehouse.status,
    "created_at": Warehouse.created_at,
    "updated_at": Warehouse.updated_at,
}
LOCATION_SORT_COLUMNS = {
    "code": StorageLocation.code,
    "name": StorageLocation.name,
    "created_at": StorageLocation.created_at,
    "updated_at": StorageLocation.updated_at,
}


def _ordered(column: Any, descending: bool) -> Any:
    return column.desc() if descending else column.asc()


class WarehouseRepository:
    """Tenant-scoped warehouse access with location aggregates."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(self, tenant_id: UUID, warehouse_id: UUID) -> Warehouse | None:
        result = await self._session.execute(
            select(Warehouse).where(
                Warehouse.tenant_id == tenant_id,
                Warehouse.id == warehouse_id,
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
    ) -> tuple[list[tuple[Warehouse, int]], int]:
        filters = [Warehouse.tenant_id == tenant_id]
        if query:
            pattern = f"%{query}%"
            filters.append(or_(Warehouse.code.ilike(pattern), Warehouse.name.ilike(pattern)))
        if status is not None:
            filters.append(Warehouse.status == status)

        location_counts = (
            select(
                StorageLocation.warehouse_id.label("warehouse_id"),
                func.count().label("location_count"),
            )
            .where(StorageLocation.tenant_id == tenant_id)
            .group_by(StorageLocation.warehouse_id)
            .subquery()
        )

        column = WAREHOUSE_SORT_COLUMNS.get(sort, Warehouse.name)
        rows = await self._session.execute(
            select(Warehouse, func.coalesce(location_counts.c.location_count, 0))
            .outerjoin(location_counts, location_counts.c.warehouse_id == Warehouse.id)
            .where(*filters)
            .order_by(_ordered(column, descending), Warehouse.name.asc())
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(Warehouse).where(*filters)
        )
        return [(warehouse, int(count)) for warehouse, count in rows.all()], int(total.scalar_one())

    async def code_exists(
        self,
        tenant_id: UUID,
        code: str,
        *,
        exclude_id: UUID | None = None,
    ) -> bool:
        filters = [Warehouse.tenant_id == tenant_id, Warehouse.code == code]
        if exclude_id is not None:
            filters.append(Warehouse.id != exclude_id)
        result = await self._session.execute(
            select(func.count()).select_from(Warehouse).where(*filters)
        )
        return bool(result.scalar_one())

    async def get_default(self, tenant_id: UUID) -> Warehouse | None:
        result = await self._session.execute(
            select(Warehouse).where(
                Warehouse.tenant_id == tenant_id,
                Warehouse.is_default.is_(True),
            )
        )
        return result.scalar_one_or_none()

    async def first_active(self, tenant_id: UUID) -> Warehouse | None:
        result = await self._session.execute(
            select(Warehouse)
            .where(Warehouse.tenant_id == tenant_id, Warehouse.status == "active")
            .order_by(Warehouse.created_at.asc())
            .limit(1)
        )
        return result.scalar_one_or_none()

    async def clear_default(self, tenant_id: UUID, *, except_id: UUID | None = None) -> None:
        statement = update(Warehouse).where(
            Warehouse.tenant_id == tenant_id,
            Warehouse.is_default.is_(True),
        )
        if except_id is not None:
            statement = statement.where(Warehouse.id != except_id)
        await self._session.execute(statement.values(is_default=False))

    async def add(self, warehouse: Warehouse) -> Warehouse:
        self._session.add(warehouse)
        await self._session.flush()
        return warehouse


class StorageLocationRepository:
    """Tenant-scoped storage location access."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session

    async def get(
        self, tenant_id: UUID, warehouse_id: UUID, location_id: UUID
    ) -> StorageLocation | None:
        result = await self._session.execute(
            select(StorageLocation).where(
                StorageLocation.tenant_id == tenant_id,
                StorageLocation.warehouse_id == warehouse_id,
                StorageLocation.id == location_id,
            )
        )
        return result.scalar_one_or_none()

    async def list_for_warehouse(
        self,
        tenant_id: UUID,
        warehouse_id: UUID,
        *,
        query: str | None,
        status: str | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> tuple[list[StorageLocation], int]:
        filters = [
            StorageLocation.tenant_id == tenant_id,
            StorageLocation.warehouse_id == warehouse_id,
        ]
        if query:
            pattern = f"%{query}%"
            filters.append(
                or_(
                    StorageLocation.code.ilike(pattern),
                    StorageLocation.name.ilike(pattern),
                    StorageLocation.zone.ilike(pattern),
                )
            )
        if status is not None:
            filters.append(StorageLocation.status == status)

        column = LOCATION_SORT_COLUMNS.get(sort, StorageLocation.code)
        rows = await self._session.execute(
            select(StorageLocation)
            .where(*filters)
            .order_by(_ordered(column, descending))
            .offset(offset)
            .limit(limit)
        )
        total = await self._session.execute(
            select(func.count()).select_from(StorageLocation).where(*filters)
        )
        return list(rows.scalars().all()), int(total.scalar_one())

    async def code_exists(
        self,
        tenant_id: UUID,
        warehouse_id: UUID,
        code: str,
        *,
        exclude_id: UUID | None = None,
    ) -> bool:
        filters = [
            StorageLocation.tenant_id == tenant_id,
            StorageLocation.warehouse_id == warehouse_id,
            StorageLocation.code == code,
        ]
        if exclude_id is not None:
            filters.append(StorageLocation.id != exclude_id)
        result = await self._session.execute(
            select(func.count()).select_from(StorageLocation).where(*filters)
        )
        return bool(result.scalar_one())

    async def add(self, location: StorageLocation) -> StorageLocation:
        self._session.add(location)
        await self._session.flush()
        return location

    async def delete(self, location: StorageLocation) -> None:
        await self._session.delete(location)
        await self._session.flush()
