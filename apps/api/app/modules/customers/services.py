"""Customer use cases: CRUD and order history."""

from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import NotFoundError, ForbiddenError
from app.modules.auth.audit import AuditService
from app.modules.auth.context import AuthContext
from app.modules.common.authorization import require_tenant_permission
from app.modules.customers.enums import CustomerStatus
from app.modules.customers.models import Customer
from app.modules.orders.services import OrderCatalogService
from app.modules.orders.models import SalesOrder


class CustomerCatalogService:
    """Tenant-scoped customer operations."""

    def __init__(self, session: AsyncSession) -> None:
        self._session = session
        self._audit = AuditService()

    async def _get_customer(self, tenant_id: UUID, customer_id: UUID) -> Customer:
        result = await self._session.execute(
            select(Customer).where(
                Customer.tenant_id == tenant_id,
                Customer.id == customer_id,
            )
        )
        customer = result.scalar_one_or_none()
        if customer is None:
            raise NotFoundError("Customer not found.", code="customer_not_found")
        return customer

    async def create_customer(
        self, auth: AuthContext, payload: CustomerCreate, *
        ip_address: str | None, user_agent: str | None,
    ) -> CustomerResponse:
        tenant_id = auth.tenant.id
        
        # Check if email already exists for this tenant
        result = await self._session.execute(
            select(Customer).where(
                Customer.tenant_id == tenant_id,
                Customer.email == payload.email,
            )
        )
        if result.scalar_one_or_none() is not None:
            raise ForbiddenError("Email already exists for your tenant.", code="email_exists")

        customer = Customer(
            tenant_id=tenant_id,
            name=payload.name,
            email=payload.email,
            phone=payload.phone,
            company_name=payload.company_name,
            address_line1=payload.address_line1,
            address_line2=payload.address_line2,
            city=payload.city,
            region=payload.region,
            postal_code=payload.postal_code,
            country_code=payload.country_code,
            notes=payload.notes,
            status=CustomerStatus.ACTIVE,
        )
        self._session.add(customer)
        await self._session.flush()

        await self._audit.record(
            "customer.created",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="customer",
            target_id=customer.id,
            metadata={"email": payload.email},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        
        return await self._get_customer_response(customer)

    async def list_customers(
        self, tenant_id: UUID, page: PageParams, 
        status: CustomerStatus | None = None,
        q: str | None = None,
    ) -> PaginatedCustomers:
        query = select(Customer).where(Customer.tenant_id == tenant_id)
        
        if status is not None:
            query = query.where(Customer.status == status.value)
        
        if q is not None:
            query = query.where(
                (Customer.name.ilike(f"%{q}%")) | (Customer.email.ilike(f"%{q}%"))
            )
        
        query = query.offset(page.offset).limit(page.limit)
        result = await self._session.execute(query)
        items = result.scalars().all()
        
        total_query = select(func.count()).select_from(Customer).where(Customer.tenant_id == tenant_id)
        total_result = await self._session.execute(total_query)
        total = total_result.scalar()
        
        return PaginatedCustomers(
            items=[await self._get_customer_response(customer) for customer in items],
            total=total,
            limit=page.limit,
            offset=page.offset,
        )

    async def get_customer(self, tenant_id: UUID, customer_id: UUID) -> CustomerResponse:
        customer = await self._get_customer(tenant_id, customer_id)
        return await self._get_customer_response(customer)

    async def update_customer(
        self, auth: AuthContext, customer_id: UUID, payload: CustomerUpdate, *
        ip_address: str | None, user_agent: str | None,
    ) -> CustomerResponse:
        tenant_id = auth.tenant.id
        customer = await self._get_customer(tenant_id, customer_id)
        
        update_data = payload.model_dump(exclude_unset=True)
        for key, value in update_data.items():
            setattr(customer, key, value)
        
        customer.status = update_data.get("status", customer.status)
        await self._session.flush()
        
        await self._audit.record(
            "customer.updated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="customer",
            target_id=customer.id,
            metadata={"customer_id": str(customer.id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        
        return await self._get_customer_response(customer)

    async def deactivate_customer(
        self, auth: AuthContext, customer_id: UUID, *
        ip_address: str | None, user_agent: str | None,
    ) -> CustomerResponse:
        tenant_id = auth.tenant.id
        customer = await self._get_customer(tenant_id, customer_id)
        
        if customer.status == CustomerStatus.ARCHIVED:
            raise ForbiddenError("Customer is already archived.", code="customer_archived")
        
        customer.status = CustomerStatus.ARCHIVED
        await self._session.flush()
        
        await self._audit.record(
            "customer.deactivated",
            tenant_id=tenant_id,
            actor_user_id=auth.user.id,
            target_type="customer",
            target_id=customer.id,
            metadata={"customer_id": str(customer.id)},
            ip_address=ip_address,
            user_agent=user_agent,
        )
        
        return await self._get_customer_response(customer)

    async def _get_customer_response(self, customer: Customer) -> CustomerResponse:
        return CustomerResponse(
            id=customer.id,
            name=customer.name,
            email=customer.email,
            phone=customer.phone,
            company_name=customer.company_name,
            address_line1=customer.address_line1,
            address_line2=customer.address_line2,
            city=customer.city,
            region=customer.region,
            postal_code=customer.postal_code,
            country_code=customer.country_code,
            status=CustomerStatus(customer.status),
            is_active=customer.is_active,
            notes=customer.notes,
            created_at=customer.created_at,
            updated_at=customer.updated_at,
        )
