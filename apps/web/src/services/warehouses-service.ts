import { apiRequest } from "@/services/api-client";
import { tenantBase, toQueryString } from "@/services/catalog-utils";
import type {
  ListParams,
  LocationInput,
  PaginatedLocations,
  PaginatedWarehouses,
  StorageLocation,
  Warehouse,
  WarehouseInput,
} from "@/types/catalog";

export function listWarehouses(
  tenantId: string,
  params: ListParams = {},
): Promise<PaginatedWarehouses> {
  return apiRequest<PaginatedWarehouses>(
    `${tenantBase(tenantId)}/warehouses${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function getWarehouse(tenantId: string, warehouseId: string): Promise<Warehouse> {
  return apiRequest<Warehouse>(`${tenantBase(tenantId)}/warehouses/${warehouseId}`, {
    cache: "no-store",
  });
}

export function createWarehouse(
  tenantId: string,
  input: WarehouseInput,
): Promise<Warehouse> {
  return apiRequest<Warehouse>(`${tenantBase(tenantId)}/warehouses`, {
    method: "POST",
    body: input,
  });
}

export function updateWarehouse(
  tenantId: string,
  warehouseId: string,
  input: Partial<WarehouseInput>,
): Promise<Warehouse> {
  return apiRequest<Warehouse>(`${tenantBase(tenantId)}/warehouses/${warehouseId}`, {
    method: "PATCH",
    body: input,
  });
}

export function deactivateWarehouse(tenantId: string, warehouseId: string): Promise<void> {
  return apiRequest<void>(`${tenantBase(tenantId)}/warehouses/${warehouseId}`, {
    method: "DELETE",
  });
}

export function listLocations(
  tenantId: string,
  warehouseId: string,
  params: ListParams = {},
): Promise<PaginatedLocations> {
  return apiRequest<PaginatedLocations>(
    `${tenantBase(tenantId)}/warehouses/${warehouseId}/locations${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function createLocation(
  tenantId: string,
  warehouseId: string,
  input: LocationInput,
): Promise<StorageLocation> {
  return apiRequest<StorageLocation>(
    `${tenantBase(tenantId)}/warehouses/${warehouseId}/locations`,
    { method: "POST", body: input },
  );
}

export function updateLocation(
  tenantId: string,
  warehouseId: string,
  locationId: string,
  input: Partial<LocationInput>,
): Promise<StorageLocation> {
  return apiRequest<StorageLocation>(
    `${tenantBase(tenantId)}/warehouses/${warehouseId}/locations/${locationId}`,
    { method: "PATCH", body: input },
  );
}

export function deleteLocation(
  tenantId: string,
  warehouseId: string,
  locationId: string,
): Promise<void> {
  return apiRequest<void>(
    `${tenantBase(tenantId)}/warehouses/${warehouseId}/locations/${locationId}`,
    { method: "DELETE" },
  );
}
