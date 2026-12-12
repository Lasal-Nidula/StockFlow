import { apiRequest } from "@/services/api-client";
import { tenantBase, toQueryString } from "@/services/catalog-utils";
import type {
  ContactInput,
  ListParams,
  PaginatedContacts,
  PaginatedSuppliers,
  Supplier,
  SupplierContact,
  SupplierDetail,
  SupplierInput,
} from "@/types/catalog";

export function listSuppliers(
  tenantId: string,
  params: ListParams = {},
): Promise<PaginatedSuppliers> {
  return apiRequest<PaginatedSuppliers>(
    `${tenantBase(tenantId)}/suppliers${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function getSupplier(tenantId: string, supplierId: string): Promise<SupplierDetail> {
  return apiRequest<SupplierDetail>(`${tenantBase(tenantId)}/suppliers/${supplierId}`, {
    cache: "no-store",
  });
}

export function createSupplier(
  tenantId: string,
  input: SupplierInput,
): Promise<Supplier> {
  return apiRequest<Supplier>(`${tenantBase(tenantId)}/suppliers`, {
    method: "POST",
    body: input,
  });
}

export function updateSupplier(
  tenantId: string,
  supplierId: string,
  input: Partial<SupplierInput>,
): Promise<Supplier> {
  return apiRequest<Supplier>(`${tenantBase(tenantId)}/suppliers/${supplierId}`, {
    method: "PATCH",
    body: input,
  });
}

export function archiveSupplier(tenantId: string, supplierId: string): Promise<void> {
  return apiRequest<void>(`${tenantBase(tenantId)}/suppliers/${supplierId}`, {
    method: "DELETE",
  });
}

export function listContacts(
  tenantId: string,
  supplierId: string,
  params: ListParams = {},
): Promise<PaginatedContacts> {
  return apiRequest<PaginatedContacts>(
    `${tenantBase(tenantId)}/suppliers/${supplierId}/contacts${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function createContact(
  tenantId: string,
  supplierId: string,
  input: ContactInput,
): Promise<SupplierContact> {
  return apiRequest<SupplierContact>(
    `${tenantBase(tenantId)}/suppliers/${supplierId}/contacts`,
    { method: "POST", body: input },
  );
}

export function updateContact(
  tenantId: string,
  supplierId: string,
  contactId: string,
  input: Partial<ContactInput>,
): Promise<SupplierContact> {
  return apiRequest<SupplierContact>(
    `${tenantBase(tenantId)}/suppliers/${supplierId}/contacts/${contactId}`,
    { method: "PATCH", body: input },
  );
}

export function deleteContact(
  tenantId: string,
  supplierId: string,
  contactId: string,
): Promise<void> {
  return apiRequest<void>(
    `${tenantBase(tenantId)}/suppliers/${supplierId}/contacts/${contactId}`,
    { method: "DELETE" },
  );
}
