"""Request and response contracts for suppliers and contacts."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.modules.suppliers.enums import SupplierStatus

CODE_PATTERN = r"^[A-Za-z0-9._-]+$"
COUNTRY_PATTERN = r"^[A-Za-z]{2}$"


class SupplierCreate(BaseModel):
    """Create a supplier."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=32, pattern=CODE_PATTERN)
    name: str = Field(min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=255)
    address_line1: str | None = Field(default=None, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    country_code: str | None = Field(default=None, pattern=COUNTRY_PATTERN)
    payment_terms: str | None = Field(default=None, max_length=120)
    lead_time_days: int = Field(default=0, ge=0, le=3650)
    notes: str | None = Field(default=None, max_length=8000)


class SupplierUpdate(BaseModel):
    """Patch a supplier."""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=1, max_length=32, pattern=CODE_PATTERN)
    name: str | None = Field(default=None, min_length=1, max_length=200)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    website: str | None = Field(default=None, max_length=255)
    address_line1: str | None = Field(default=None, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    country_code: str | None = Field(default=None, pattern=COUNTRY_PATTERN)
    payment_terms: str | None = Field(default=None, max_length=120)
    lead_time_days: int | None = Field(default=None, ge=0, le=3650)
    status: SupplierStatus | None = None
    notes: str | None = Field(default=None, max_length=8000)


class SupplierResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    email: str | None
    phone: str | None
    website: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    region: str | None
    postal_code: str | None
    country_code: str | None
    payment_terms: str | None
    lead_time_days: int
    status: SupplierStatus
    notes: str | None
    contact_count: int = 0
    created_at: datetime
    updated_at: datetime


class SupplierContactCreate(BaseModel):
    """Create a supplier contact."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    title: str | None = Field(default=None, max_length=120)
    is_primary: bool = False


class SupplierContactUpdate(BaseModel):
    """Patch a supplier contact."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=40)
    title: str | None = Field(default=None, max_length=120)
    is_primary: bool | None = None


class SupplierContactResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    supplier_id: UUID
    name: str
    email: str | None
    phone: str | None
    title: str | None
    is_primary: bool
    created_at: datetime
    updated_at: datetime


class SupplierDetailResponse(SupplierResponse):
    contacts: list[SupplierContactResponse] = Field(default_factory=list)


class PaginatedSuppliers(BaseModel):
    items: list[SupplierResponse]
    total: int
    limit: int
    offset: int


class PaginatedSupplierContacts(BaseModel):
    items: list[SupplierContactResponse]
    total: int
    limit: int
    offset: int
