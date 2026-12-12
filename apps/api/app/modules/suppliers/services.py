"""Supplier directory use cases for suppliers and contacts."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictError, NotFoundError
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.common.authorization import require_tenant_permission
from app.modules.suppliers.enums import SupplierStatus
from app.modules.suppliers.models import Supplier, SupplierContact
from app.modules.suppliers.repositories import (
    SupplierContactRepository,
    SupplierRepository,
)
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


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip()
    return cleaned or None


def _supplier_response(supplier: Supplier, contact_count: int = 0) -> SupplierResponse:
    return SupplierResponse.model_validate(supplier).model_copy(
        update={"contact_count": contact_count}
    )


def _contact_response(contact: SupplierContact) -> SupplierContactResponse:
    return SupplierContactResponse.model_validate(contact)


class SupplierCatalogService:
    """Tenant-scoped supplier and supplier contact operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._suppliers = SupplierRepository(session)
        self._contacts = SupplierContactRepository(session)
        self._audit = AuditService()

    async def list_suppliers(
        self,
        auth: AuthContext,
        *,
        query: str | None,
        status: SupplierStatus | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedSuppliers:
        tenant_id = require_tenant_permission(auth, "supplier:read")
        rows, total = await self._suppliers.list(
            tenant_id,
            query=_clean(query),
            status=status.value if status else None,
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedSuppliers(
            items=[_supplier_response(supplier, count) for supplier, count in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def get_supplier(self, auth: AuthContext, supplier_id: UUID) -> SupplierDetailResponse:
        tenant_id = require_tenant_permission(auth, "supplier:read")
        supplier = await self._require_supplier(tenant_id, supplier_id)
        contacts, total = await self._contacts.list_for_supplier(
            tenant_id,
            supplier.id,
            query=None,
            offset=0,
            limit=500,
            sort="name",
            descending=False,
        )
        return SupplierDetailResponse.model_validate(supplier).model_copy(
            update={
                "contact_count": total,
                "contacts": [_contact_response(contact) for contact in contacts],
            }
        )

    async def create_supplier(
        self,
        auth: AuthContext,
        payload: SupplierCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> SupplierResponse:
        tenant_id = require_tenant_permission(auth, "supplier:write")
        code = payload.code.strip().upper()
        if await self._suppliers.code_exists(tenant_id, code):
            raise ConflictError(
                "A supplier with that code already exists.",
                code="supplier_code_taken",
            )
        supplier = Supplier(
            tenant_id=tenant_id,
            code=code,
            name=payload.name.strip(),
            email=_clean(str(payload.email).lower() if payload.email else None),
            phone=_clean(payload.phone),
            website=_clean(payload.website),
            address_line1=_clean(payload.address_line1),
            address_line2=_clean(payload.address_line2),
            city=_clean(payload.city),
            region=_clean(payload.region),
            postal_code=_clean(payload.postal_code),
            country_code=_clean(payload.country_code.upper() if payload.country_code else None),
            payment_terms=_clean(payload.payment_terms),
            lead_time_days=payload.lead_time_days,
            status=SupplierStatus.ACTIVE.value,
            notes=_clean(payload.notes),
        )
        await self._suppliers.add(supplier)
        await self._audit.record(
            "catalog.supplier_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="supplier",
            target_id=supplier.id,
            metadata={"code": supplier.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _supplier_response(supplier)

    async def update_supplier(
        self,
        auth: AuthContext,
        supplier_id: UUID,
        payload: SupplierUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> SupplierResponse:
        tenant_id = require_tenant_permission(auth, "supplier:write")
        supplier = await self._require_supplier(tenant_id, supplier_id)
        data = payload.model_dump(exclude_unset=True)

        if "code" in data and data["code"] is not None:
            code = str(data["code"]).strip().upper()
            if await self._suppliers.code_exists(tenant_id, code, exclude_id=supplier.id):
                raise ConflictError(
                    "A supplier with that code already exists.",
                    code="supplier_code_taken",
                )
            supplier.code = code
        if "name" in data and data["name"] is not None:
            supplier.name = str(data["name"]).strip()
        if "email" in data:
            email = _clean(str(data["email"]).lower() if data["email"] else None)
            supplier.email = email
        for field in (
            "phone",
            "website",
            "address_line1",
            "address_line2",
            "city",
            "region",
            "postal_code",
            "payment_terms",
            "notes",
        ):
            if field in data:
                setattr(supplier, field, _clean(data[field]))
        if "country_code" in data:
            country = _clean(data["country_code"])
            supplier.country_code = country.upper() if country else None
        if "lead_time_days" in data and data["lead_time_days"] is not None:
            supplier.lead_time_days = int(data["lead_time_days"])
        if "status" in data and data["status"] is not None:
            supplier.status = SupplierStatus(data["status"]).value

        await self._session.flush()
        await self._audit.record(
            "catalog.supplier_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="supplier",
            target_id=supplier.id,
            metadata={"code": supplier.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _supplier_response(supplier)

    async def archive_supplier(
        self,
        auth: AuthContext,
        supplier_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "supplier:write")
        supplier = await self._require_supplier(tenant_id, supplier_id)
        supplier.status = SupplierStatus.ARCHIVED.value
        await self._session.flush()
        await self._audit.record(
            "catalog.supplier_archived",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="supplier",
            target_id=supplier.id,
            metadata={"code": supplier.code},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def list_contacts(
        self,
        auth: AuthContext,
        supplier_id: UUID,
        *,
        query: str | None,
        offset: int,
        limit: int,
        sort: str,
        descending: bool,
    ) -> PaginatedSupplierContacts:
        tenant_id = require_tenant_permission(auth, "supplier:read")
        await self._require_supplier(tenant_id, supplier_id)
        rows, total = await self._contacts.list_for_supplier(
            tenant_id,
            supplier_id,
            query=_clean(query),
            offset=offset,
            limit=limit,
            sort=sort,
            descending=descending,
        )
        return PaginatedSupplierContacts(
            items=[_contact_response(contact) for contact in rows],
            total=total,
            limit=limit,
            offset=offset,
        )

    async def create_contact(
        self,
        auth: AuthContext,
        supplier_id: UUID,
        payload: SupplierContactCreate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> SupplierContactResponse:
        tenant_id = require_tenant_permission(auth, "supplier:write")
        await self._require_supplier(tenant_id, supplier_id)
        make_primary = payload.is_primary or (
            await self._contacts.get_primary(tenant_id, supplier_id) is None
        )
        if make_primary:
            await self._contacts.clear_primary(supplier_id)
        contact = SupplierContact(
            tenant_id=tenant_id,
            supplier_id=supplier_id,
            name=payload.name.strip(),
            email=_clean(str(payload.email).lower() if payload.email else None),
            phone=_clean(payload.phone),
            title=_clean(payload.title),
            is_primary=make_primary,
        )
        await self._contacts.add(contact)
        await self._audit.record(
            "catalog.supplier_contact_created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="supplier_contact",
            target_id=contact.id,
            metadata={"supplier_id": str(supplier_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _contact_response(contact)

    async def update_contact(
        self,
        auth: AuthContext,
        supplier_id: UUID,
        contact_id: UUID,
        payload: SupplierContactUpdate,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> SupplierContactResponse:
        tenant_id = require_tenant_permission(auth, "supplier:write")
        await self._require_supplier(tenant_id, supplier_id)
        contact = await self._require_contact(tenant_id, supplier_id, contact_id)
        data = payload.model_dump(exclude_unset=True)

        if "name" in data and data["name"] is not None:
            contact.name = str(data["name"]).strip()
        if "email" in data:
            contact.email = _clean(str(data["email"]).lower() if data["email"] else None)
        for field in ("phone", "title"):
            if field in data:
                setattr(contact, field, _clean(data[field]))
        if "is_primary" in data and data["is_primary"] is not None:
            if data["is_primary"]:
                await self._contacts.clear_primary(supplier_id, except_id=contact.id)
            contact.is_primary = bool(data["is_primary"])

        await self._session.flush()
        await self._audit.record(
            "catalog.supplier_contact_updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="supplier_contact",
            target_id=contact.id,
            metadata={"supplier_id": str(supplier_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        return _contact_response(contact)

    async def delete_contact(
        self,
        auth: AuthContext,
        supplier_id: UUID,
        contact_id: UUID,
        *,
        ip_address: str | None,
        user_agent: str | None,
    ) -> None:
        tenant_id = require_tenant_permission(auth, "supplier:write")
        await self._require_supplier(tenant_id, supplier_id)
        contact = await self._require_contact(tenant_id, supplier_id, contact_id)
        await self._contacts.delete(contact)
        await self._audit.record(
            "catalog.supplier_contact_deleted",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="supplier_contact",
            target_id=contact_id,
            metadata={"supplier_id": str(supplier_id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )

    async def _require_supplier(self, tenant_id: UUID, supplier_id: UUID) -> Supplier:
        supplier = await self._suppliers.get(tenant_id, supplier_id)
        if supplier is None:
            raise NotFoundError("Supplier not found.", code="supplier_not_found")
        return supplier

    async def _require_contact(
        self, tenant_id: UUID, supplier_id: UUID, contact_id: UUID
    ) -> SupplierContact:
        contact = await self._contacts.get(tenant_id, supplier_id, contact_id)
        if contact is None:
            raise NotFoundError("Supplier contact not found.", code="supplier_contact_not_found")
        return contact
