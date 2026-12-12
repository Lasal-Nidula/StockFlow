import { apiRequest } from "@/services/api-client";
import { tenantBase, toQueryString } from "@/services/catalog-utils";
import type {
  Category,
  CategoryInput,
  ListParams,
  PaginatedCategories,
  PaginatedProducts,
  PaginatedUnits,
  PaginatedVariants,
  Product,
  ProductDetail,
  ProductInput,
  ProductVariant,
  UnitInput,
  UnitOfMeasure,
  VariantInput,
} from "@/types/catalog";

export function listProducts(
  tenantId: string,
  params: ListParams & { category_id?: string } = {},
): Promise<PaginatedProducts> {
  return apiRequest<PaginatedProducts>(
    `${tenantBase(tenantId)}/products${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function getProduct(tenantId: string, productId: string): Promise<ProductDetail> {
  return apiRequest<ProductDetail>(
    `${tenantBase(tenantId)}/products/${productId}`,
    { cache: "no-store" },
  );
}

export function createProduct(tenantId: string, input: ProductInput): Promise<Product> {
  return apiRequest<Product>(`${tenantBase(tenantId)}/products`, {
    method: "POST",
    body: input,
  });
}

export function updateProduct(
  tenantId: string,
  productId: string,
  input: Partial<ProductInput>,
): Promise<Product> {
  return apiRequest<Product>(`${tenantBase(tenantId)}/products/${productId}`, {
    method: "PATCH",
    body: input,
  });
}

export function archiveProduct(tenantId: string, productId: string): Promise<void> {
  return apiRequest<void>(`${tenantBase(tenantId)}/products/${productId}`, {
    method: "DELETE",
  });
}

export function listVariants(
  tenantId: string,
  productId: string,
  params: ListParams = {},
): Promise<PaginatedVariants> {
  return apiRequest<PaginatedVariants>(
    `${tenantBase(tenantId)}/products/${productId}/variants${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function createVariant(
  tenantId: string,
  productId: string,
  input: VariantInput,
): Promise<ProductVariant> {
  return apiRequest<ProductVariant>(
    `${tenantBase(tenantId)}/products/${productId}/variants`,
    { method: "POST", body: input },
  );
}

export function updateVariant(
  tenantId: string,
  productId: string,
  variantId: string,
  input: Partial<VariantInput>,
): Promise<ProductVariant> {
  return apiRequest<ProductVariant>(
    `${tenantBase(tenantId)}/products/${productId}/variants/${variantId}`,
    { method: "PATCH", body: input },
  );
}

export function archiveVariant(
  tenantId: string,
  productId: string,
  variantId: string,
): Promise<void> {
  return apiRequest<void>(
    `${tenantBase(tenantId)}/products/${productId}/variants/${variantId}`,
    { method: "DELETE" },
  );
}

export function listCategories(
  tenantId: string,
  params: ListParams & { parent_id?: string } = {},
): Promise<PaginatedCategories> {
  return apiRequest<PaginatedCategories>(
    `${tenantBase(tenantId)}/categories${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function createCategory(tenantId: string, input: CategoryInput): Promise<Category> {
  return apiRequest<Category>(`${tenantBase(tenantId)}/categories`, {
    method: "POST",
    body: input,
  });
}

export function updateCategory(
  tenantId: string,
  categoryId: string,
  input: Partial<CategoryInput>,
): Promise<Category> {
  return apiRequest<Category>(`${tenantBase(tenantId)}/categories/${categoryId}`, {
    method: "PATCH",
    body: input,
  });
}

export function deleteCategory(tenantId: string, categoryId: string): Promise<void> {
  return apiRequest<void>(`${tenantBase(tenantId)}/categories/${categoryId}`, {
    method: "DELETE",
  });
}

export function listUnits(
  tenantId: string,
  params: ListParams & { is_active?: boolean } = {},
): Promise<PaginatedUnits> {
  return apiRequest<PaginatedUnits>(
    `${tenantBase(tenantId)}/units-of-measure${toQueryString({ ...params })}`,
    { cache: "no-store" },
  );
}

export function createUnit(tenantId: string, input: UnitInput): Promise<UnitOfMeasure> {
  return apiRequest<UnitOfMeasure>(`${tenantBase(tenantId)}/units-of-measure`, {
    method: "POST",
    body: input,
  });
}

export function updateUnit(
  tenantId: string,
  unitId: string,
  input: Partial<UnitInput>,
): Promise<UnitOfMeasure> {
  return apiRequest<UnitOfMeasure>(`${tenantBase(tenantId)}/units-of-measure/${unitId}`, {
    method: "PATCH",
    body: input,
  });
}

export function deleteUnit(tenantId: string, unitId: string): Promise<void> {
  return apiRequest<void>(`${tenantBase(tenantId)}/units-of-measure/${unitId}`, {
    method: "DELETE",
  });
}
