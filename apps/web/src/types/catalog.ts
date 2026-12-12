import type { PaginatedResponse } from "@/types/api";

export type ProductStatus = "active" | "archived";
export type VariantStatus = "active" | "archived";
export type CategoryStatus = "active" | "archived";
export type WarehouseStatus = "active" | "inactive";
export type StorageLocationStatus = "active" | "inactive";
export type SupplierStatus = "active" | "inactive" | "archived";

export interface UnitOfMeasure {
  id: string;
  code: string;
  name: string;
  allows_fraction: boolean;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Category {
  id: string;
  parent_id: string | null;
  name: string;
  slug: string;
  description: string | null;
  status: CategoryStatus;
  sort_order: number;
  created_at: string;
  updated_at: string;
}

export interface ProductVariant {
  id: string;
  product_id: string;
  sku: string;
  name: string;
  barcode: string | null;
  price_minor: number;
  cost_minor: number;
  currency: string;
  attributes: Record<string, unknown>;
  is_default: boolean;
  status: VariantStatus;
  created_at: string;
  updated_at: string;
}

export interface Product {
  id: string;
  category_id: string | null;
  unit_of_measure_id: string | null;
  name: string;
  description: string | null;
  status: ProductStatus;
  variant_count: number;
  created_at: string;
  updated_at: string;
}

export interface ProductDetail extends Product {
  variants: ProductVariant[];
}

export interface Warehouse {
  id: string;
  code: string;
  name: string;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  region: string | null;
  postal_code: string | null;
  country_code: string | null;
  timezone: string;
  status: WarehouseStatus;
  is_default: boolean;
  location_count: number;
  created_at: string;
  updated_at: string;
}

export interface StorageLocation {
  id: string;
  warehouse_id: string;
  code: string;
  name: string;
  zone: string | null;
  aisle: string | null;
  rack: string | null;
  bin: string | null;
  status: StorageLocationStatus;
  created_at: string;
  updated_at: string;
}

export interface SupplierContact {
  id: string;
  supplier_id: string;
  name: string;
  email: string | null;
  phone: string | null;
  title: string | null;
  is_primary: boolean;
  created_at: string;
  updated_at: string;
}

export interface Supplier {
  id: string;
  code: string;
  name: string;
  email: string | null;
  phone: string | null;
  website: string | null;
  address_line1: string | null;
  address_line2: string | null;
  city: string | null;
  region: string | null;
  postal_code: string | null;
  country_code: string | null;
  payment_terms: string | null;
  lead_time_days: number;
  status: SupplierStatus;
  notes: string | null;
  contact_count: number;
  created_at: string;
  updated_at: string;
}

export interface SupplierDetail extends Supplier {
  contacts: SupplierContact[];
}

export interface ListParams {
  q?: string;
  status?: string;
  sort?: string;
  order?: "asc" | "desc";
  limit?: number;
  offset?: number;
}

export type PaginatedProducts = PaginatedResponse<Product>;
export type PaginatedCategories = PaginatedResponse<Category>;
export type PaginatedUnits = PaginatedResponse<UnitOfMeasure>;
export type PaginatedVariants = PaginatedResponse<ProductVariant>;
export type PaginatedWarehouses = PaginatedResponse<Warehouse>;
export type PaginatedLocations = PaginatedResponse<StorageLocation>;
export type PaginatedSuppliers = PaginatedResponse<Supplier>;
export type PaginatedContacts = PaginatedResponse<SupplierContact>;

export interface UnitInput {
  code: string;
  name: string;
  allows_fraction?: boolean;
  is_active?: boolean;
}

export interface CategoryInput {
  name: string;
  slug?: string;
  description?: string;
  parent_id?: string | null;
  sort_order?: number;
  status?: CategoryStatus;
}

export interface ProductInput {
  name: string;
  description?: string;
  category_id?: string | null;
  unit_of_measure_id?: string | null;
  status?: ProductStatus;
}

export interface VariantInput {
  sku: string;
  name: string;
  barcode?: string | null;
  price_minor?: number;
  cost_minor?: number;
  currency?: string;
  attributes?: Record<string, unknown>;
  is_default?: boolean;
  status?: VariantStatus;
}

export interface WarehouseInput {
  code: string;
  name: string;
  address_line1?: string | null;
  address_line2?: string | null;
  city?: string | null;
  region?: string | null;
  postal_code?: string | null;
  country_code?: string | null;
  timezone?: string;
  status?: WarehouseStatus;
  is_default?: boolean;
}

export interface LocationInput {
  code: string;
  name: string;
  zone?: string | null;
  aisle?: string | null;
  rack?: string | null;
  bin?: string | null;
  status?: StorageLocationStatus;
}

export interface SupplierInput {
  code: string;
  name: string;
  email?: string | null;
  phone?: string | null;
  website?: string | null;
  address_line1?: string | null;
  address_line2?: string | null;
  city?: string | null;
  region?: string | null;
  postal_code?: string | null;
  country_code?: string | null;
  payment_terms?: string | null;
  lead_time_days?: number;
  status?: SupplierStatus;
  notes?: string | null;
}

export interface ContactInput {
  name: string;
  email?: string | null;
  phone?: string | null;
  title?: string | null;
  is_primary?: boolean;
}
