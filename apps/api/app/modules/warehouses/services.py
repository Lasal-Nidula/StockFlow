"""Warehouse use cases for warehouses and storage locations."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.common.authorization import require_tenant_permission
from app.modules.warehouses.enums import StorageLocationStatus, WarehouseStatus
from app.modules.warehouses.models import StorageLocation, Warehouse
from app.modules.warehouses.repositories import (
    StorageLocationRepository,
    WarehouseRepository,
)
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


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _warehouse_response(warehouse: Warehouse, location_count: int = 0) -> WarehouseResponse:
    return WarehouseResponse.model_validate(warehouse).model_copy(
        update={"location_count": location_count}
    )


def _location_response(location: StorageLocation) -> StorageLocationResponse:
    return StorageLocationResponse.model_validate(location)


class WarehouseCatalogService:
    """Tenant-scoped warehouse and storage location operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._warehouses = WarehouseRepository(session)
        self._locations = StorageLocationRepository(session)
        self._audit = AuditService()

    async def list_warehouses(
        self,
        auth: AuthContext,
        *,
        query: str | None,
        status: WarehouseStatus | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedWarehouses:
        tenant_id = require_tenant_permission(auth, "warehouse:read")
        rows, total = await self._warehouses.list(
            tenant_id,
            query=_clean(query),
            status=status.value if status else None,
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedWarehouses(
            items=[_warehouse_response(warehouse, count) for warehouse, count in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_warehouse(self, auth: AuthContext, warehouse_id: UUID) -> WarehouseResponse:
        tenant_id = require_tenant_permission(auth, "warehouse:read")
        warehouse = await self._require_warehouse(tenant_id, warehouse_id)
        _, total = await self._locations.list_for_warehouse(
            tenant_id,
            warehouse.id,
            query=None,
            status=None,
            offset=0,
            limit=1,
            sort="code",
            descending=False,
        )
        return _warehouse_response(warehouse, total)

    async def create_warehouse(
        self,
        auth: AuthContext,
        payload: WarehouseCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> WarehouseResponse:
        tenant_id = require_tenant_permission(auth, "warehouse:write")
        code = payload.code.strip().upper()
        if await self._warehouses.code_exists(tenant_id, code):
            raise ConflictError(
                "A warehouse with that code already exists.",
                code="warehouse_code_taken",
            )
        if payload.is_default:
            await self._warehouses.clear_default(tenant_id)
        warehouse = Warehouse(
            tenant_id=tenant_id,
            code=code,
            name=payload.name.strip(),
            address_line1=_clean(payload.address_line1),
            address_line2=_clean(payload.address_line2),
            city=_clean(payload.city),
            region=_clean(payload.region),
            postal_code=_clean(payload.postal_code),
            country_code=_clean(payload.country_code.upper() if payload.country_code else None),
            timezone=payload.timezone.strip(),
            status=WarehouseStatus.ACTIVE.value,
            is_default=payload.is_default,
            capacity=payload.capacity,
        )
        await self._warehouses.add(warehouse)
        await self._audit.record(
            "catalog.warehouse_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="warehouse",
            target_id=warehouse.id,
            metadata={"code": warehouse.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _warehouse_response(warehouse)

    async def update_warehouse(
        self,
        auth: AuthContext,
        warehouse_id: UUID,
        payload: WarehouseUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> WarehouseResponse:
        tenant_id = require_tenant_permission(auth, "warehouse:write")
        warehouse = await self._require_warehouse(tenant_id, warehouse_id)
        data = payload.model_dump(exclude_unset=True)

        if "code" in data and data["code"] is not None:
            code = str(data["code"]).strip().upper()
            if await self._warehouses.code_exists(tenant_id, code, exclude_id=warehouse.id):
                raise ConflictError(
                    "A warehouse with that code already exists.",
                    code="warehouse_code_taken",
                )
            warehouse.code = code
        if "name" in data and data["name"] is not None:
            warehouse.name = str(data["name"]).strip()
        for field in ("address_line1", "address_line2", "city", "region", "postal_code"):
            if field in data:
                setattr(warehouse, field, _clean(data[field]))
        if "country_code" in data:
            country = _clean(data["country_code"])
            warehouse.country_code = country.upper() if country else None
        if "timezone" in data and data["timezone"] is not None:
            warehouse.timezone = str(data["timezone"]).strip()
        if "status" in data and data["status"] is not None:
            warehouse.status = WarehouseStatus(data["status"]).value
        if "is_default" in data and data["is_default"] is not None:
            if data["is_default"]:
                await self._warehouses.clear_default(tenant_id, except_id=warehouse.id)
            warehouse.is_default = bool(data["is_default"])

        await self._session.flush()
        await self._audit.record(
            "catalog.warehouse_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="warehouse",
            target_id=warehouse.id,
            metadata={"code": warehouse.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _warehouse_response(warehouse)

    async def deactivate_warehouse(
        self,
        auth: AuthContext,
        warehouse_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "warehouse:write")
        warehouse = await self._require_warehouse(tenant_id, warehouse_id)
        was_default = warehouse.is_default
        warehouse.status = WarehouseStatus.INACTIVE.value
        warehouse.is_default = False
        if was_default:
            await self._warehouses.clear_default(tenant_id)
            await self._session.flush()
            replacement = await self._warehouses.first_active(tenant_id)
            if replacement is not None and replacement.id != warehouse.id:
                replacement.is_default = True
        await self._session.flush()
        await self._audit.record(
            "catalog.warehouse_deactivated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="warehouse",
            target_id=warehouse.id,
            metadata={"code": warehouse.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def list_locations(
        self,
        auth: AuthContext,
        warehouse_id: UUID,
        *,
        query: str | None,
        status: StorageLocationStatus | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedStorageLocations:
        tenant_id = require_tenant_permission(auth, "warehouse:read")
        await self._require_warehouse(tenant_id, warehouse_id)
        rows, total = await self._locations.list_for_warehouse(
            tenant_id,
            warehouse_id,
            query=_clean(query),
            status=status.value if status else None,
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedStorageLocations(
            items=[_location_response(location) for location in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_location(
        self,
        auth: AuthContext,
        warehouse_id: UUID,
        payload: StorageLocationCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> StorageLocationResponse:
        tenant_id = require_tenant_permission(auth, "warehouse:write")
        await self._require_warehouse(tenant_id, warehouse_id)
        code = payload.code.strip().upper()
        if await self._locations.code_exists(tenant_id, warehouse_id, code):
            raise ConflictError(
                "A location with that code already exists in this warehouse.",
                code="location_code_taken",
            )
        location = StorageLocation(
            tenant_id=tenant_id,
            warehouse_id=warehouse_id,
            code=code,
            name=payload.name.strip(),
            zone=_clean(payload.zone),
            aisle=_clean(payload.aisle),
            rack=_clean(payload.rack),
            bin=_clean(payload.bin),
            status=StorageLocationStatus(payload.status).value,
        )
        await self._locations.add(location)
        await self._audit.record(
            "catalog.location_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="storage_location",
            target_id=location.id,
            metadata={"code": location.code, "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _location_response(location)

    async def update_location(
        self,
        auth: AuthContext,
        warehouse_id: UUID,
        location_id: UUID,
        payload: StorageLocationUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> StorageLocationResponse:
        tenant_id = require_tenant_permission(auth, "warehouse:write")
        await self._require_warehouse(tenant_id, warehouse_id)
        location = await self._require_location(tenant_id, warehouse_id, location_id)
        data = payload.model_dump(exclude_unset=True)

        if "code" in data and data["code"] is not None:
            code = str(data["code"]).strip().upper()
            if await self._locations.code_exists(
                tenant_id, warehouse_id, code, exclude_id=location.id
            ):
                raise ConflictError(
                    "A location with that code already exists in this warehouse.",
                    code="location_code_taken",
                )
            location.code = code
        if "name" in data and data["name"] is not None:
            location.name = str(data["name"]).strip()
        for field in ("zone", "aisle", "rack", "bin"):
            if field in data:
                setattr(location, field, _clean(data[field]))
        if "status" in data and data["status"] is not None:
            location.status = StorageLocationStatus(data["status"]).value

        await self._session.flush()
        await self._audit.record(
            "catalog.location_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="storage_location",
            target_id=location.id,
            metadata={"code": location.code, "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _location_response(location)

    async def delete_location(
        self,
        auth: AuthContext,
        warehouse_id: UUID,
        location_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "warehouse:write")
        await self._require_warehouse(tenant_id, warehouse_id)
        location = await self._require_location(tenant_id, warehouse_id, location_id)
        code = location.code
        await self._locations.delete(location)
        await self._audit.record(
            "catalog.location_deleted",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="storage_location",
            target_id=location_id,
            metadata={"code": code, "warehouse_id": str(warehouse_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def _require_warehouse(self, tenant_id: UUID, warehouse_id: UUID) -> Warehouse:
        warehouse = await self._warehouses.get(tenant_id, warehouse_id)
        if warehouse is None:
            raise NotFoundError("Warehouse not found.", code="warehouse_not_found")
        return warehouse

    async def _require_location(
        self, tenant_id: UUID, warehouse_id: UUID, location_id: UUID
    ) -> StorageLocation:
        location = await self._locations.get(tenant_id, warehouse_id, location_id)
        if location is None:
            raise NotFoundError("Storage location not found.", code="location_not_found")
        return location
