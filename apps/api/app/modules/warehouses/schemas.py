"""Request and response contracts for warehouses and storage locations."""

from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field

from app.modules.warehouses.enums import StorageLocationStatus, WarehouseStatus

CODE_PATTERN = r"^[A-Za-z0-9._-]+$"
COUNTRY_PATTERN = r"^[A-Za-z]{2}$"


class WarehouseCreate(BaseModel):
    """Create a warehouse."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=32, pattern=CODE_PATTERN)
    name: str = Field(min_length=1, max_length=160)
    address_line1: str | None = Field(default=None, max_length=200)
    capacity: int | None = Field(default=None, ge=0, le=1000000)  # Max square feet
    address_line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    country_code: str | None = Field(default=None, pattern=COUNTRY_PATTERN)
    timezone: str = Field(default="UTC", min_length=1, max_length=64)
    is_default: bool = False


class WarehouseUpdate(BaseModel):
    """Patch a warehouse."""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=1, max_length=32, pattern=CODE_PATTERN)
    name: str | None = Field(default=None, min_length=1, max_length=160)
    capacity: int | None = Field(default=None, ge=0, le=1000000)
    address_line1: str | None = Field(default=None, max_length=200)
    address_line2: str | None = Field(default=None, max_length=200)
    city: str | None = Field(default=None, max_length=120)
    region: str | None = Field(default=None, max_length=120)
    postal_code: str | None = Field(default=None, max_length=32)
    country_code: str | None = Field(default=None, pattern=COUNTRY_PATTERN)
    timezone: str | None = Field(default=None, min_length=1, max_length=64)
    status: WarehouseStatus | None = None
    is_default: bool | None = None


class WarehouseResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    code: str
    name: str
    address_line1: str | None
    address_line2: str | None
    city: str | None
    region: str | None
    postal_code: str | None
    country_code: str | None
    timezone: str
    status: WarehouseStatus
    is_default: bool
    capacity: int | None
    location_count: int = 0
    created_at: datetime
    updated_at: datetime


class StorageLocationCreate(BaseModel):
    """Create a storage location inside a warehouse."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1, max_length=32, pattern=CODE_PATTERN)
    name: str = Field(min_length=1, max_length=120)
    zone: str | None = Field(default=None, max_length=64)
    aisle: str | None = Field(default=None, max_length=64)
    rack: str | None = Field(default=None, max_length=64)
    bin: str | None = Field(default=None, max_length=64)
    status: StorageLocationStatus = StorageLocationStatus.ACTIVE


class StorageLocationUpdate(BaseModel):
    """Patch a storage location."""

    model_config = ConfigDict(extra="forbid")

    code: str | None = Field(default=None, min_length=1, max_length=32, pattern=CODE_PATTERN)
    name: str | None = Field(default=None, min_length=1, max_length=120)
    zone: str | None = Field(default=None, max_length=64)
    aisle: str | None = Field(default=None, max_length=64)
    rack: str | None = Field(default=None, max_length=64)
    bin: str | None = Field(default=None, max_length=64)
    status: StorageLocationStatus | None = None


class StorageLocationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    warehouse_id: UUID
    code: str
    name: str
    zone: str | None
    aisle: str | None
    rack: str | None
    bin: str | None
    status: StorageLocationStatus
    created_at: datetime
    updated_at: datetime


class PaginatedWarehouses(BaseModel):
    items: list[WarehouseResponse]
    total: int
    limit: int
    offset: int


class PaginatedStorageLocations(BaseModel):
    items: list[StorageLocationResponse]
    total: int
    limit: int
    offset: int
