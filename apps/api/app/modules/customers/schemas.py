"""Request and response contracts for customers."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, EmailStr

from app.modules.customers.enums import CustomerStatus


class CustomerCreate(BaseModel):
    """Create a customer."""
    model_config = ConfigDict(extra="forbid")

    name: str = Field(..., min_length=1, max_length=200, description="Customer name")
    email: EmailStr = Field(..., ..., description="Customer email")
    phone: str | None = Field(default=None, max_length=40, description="Customer phone")
    company_name: str | None = Field(default=None, max_length=200, description="Company name")
    address_line1: str | None = Field(default=None, max_length=200, description="Address line 1")
    address_line2: str | None = Field(default=None, max_length=200, description="Address line 2")
    city: str | None = Field(default=None, max_length=120, description="City")
    region: str | None = Field(default=None, max_length=120, description="Region/State")
    postal_code: str | None = Field(default=None, max_length=32, description="Postal code")
    country_code: str | None = Field(default=None, max_length=2, description="Country code (2 chars)")
    notes: str | None = Field(default=None, max_length=500, description="Notes")


class CustomerUpdate(BaseModel):
    """Update a customer."""
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=200)
    phone: str | None = Field(default=None, max_length=40)
    company_name: str | None = Field(default=None, max_length=200)
    address_line1: str | None = Field(default=None, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    country_code: str | None = Field(default=None, max_length=2)
    notes: str | None = Field(default=None, max_length=500)
    status: CustomerStatus | None = None


class CustomerResponse(BaseModel):
    """Customer response."""
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    email: str
    phone: str | None
    company_name: str | None
    address_line1: str | None
    address_line2: str | None
    city: str | None
    region: str | None
    postal_code: str | None
    country_code: str | None
    status: CustomerStatus
    is_active: bool
    notes: str | None
    created_at: datetime
    updated_at: datetime


class PaginatedCustomers(BaseModel):
    """Paginated customers."""
    items: list[CustomerResponse]
    total: int
    limit: int
    offset: int
