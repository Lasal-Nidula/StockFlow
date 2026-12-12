import { beforeEach, describe, expect, it, vi } from "vitest";

import { toQueryString } from "@/services/catalog-utils";
import {
  createProduct,
  listProducts,
  updateVariant,
} from "@/services/products-service";
import {
  createContact,
  listContacts,
} from "@/services/suppliers-service";
import {
  createWarehouse,
  listLocations,
  listWarehouses,
} from "@/services/warehouses-service";
import { apiRequest } from "@/services/api-client";

vi.mock("@/services/api-client", () => ({
  apiRequest: vi.fn().mockResolvedValue({ items: [], total: 0, limit: 50, offset: 0 }),
}));

const request = vi.mocked(apiRequest);

beforeEach(() => {
  request.mockClear();
});

describe("toQueryString", () => {
  it("omits empty values and encodes the rest", () => {
    expect(
      toQueryString({ q: "orange juice", status: "", limit: 25, offset: 0 }),
    ).toBe("?q=orange+juice&limit=25&offset=0");
  });

  it("returns an empty string when there are no parameters", () => {
    expect(toQueryString({ q: undefined, status: null })).toBe("");
  });
});

describe("products service", () => {
  it("lists tenant-scoped products with filters", async () => {
    await listProducts("tenant-1", {
      q: "juice",
      status: "active",
      sort: "name",
      order: "asc",
      limit: 100,
    });

    expect(request).toHaveBeenCalledWith(
      "/api/v1/tenants/tenant-1/products?q=juice&status=active&sort=name&order=asc&limit=100",
      { cache: "no-store" },
    );
  });

  it("creates products with a JSON body", async () => {
    await createProduct("tenant-1", { name: "Orange Juice" });

    expect(request).toHaveBeenCalledWith("/api/v1/tenants/tenant-1/products", {
      method: "POST",
      body: { name: "Orange Juice" },
    });
  });

  it("updates variants through the nested route", async () => {
    await updateVariant("tenant-1", "product-1", "variant-1", { price_minor: 500 });

    expect(request).toHaveBeenCalledWith(
      "/api/v1/tenants/tenant-1/products/product-1/variants/variant-1",
      { method: "PATCH", body: { price_minor: 500 } },
    );
  });
});

describe("warehouses service", () => {
  it("lists warehouses and nested storage locations", async () => {
    await listWarehouses("tenant-1", { status: "active" });
    await listLocations("tenant-1", "warehouse-1", { sort: "code" });

    expect(request).toHaveBeenNthCalledWith(
      1,
      "/api/v1/tenants/tenant-1/warehouses?status=active",
      { cache: "no-store" },
    );
    expect(request).toHaveBeenNthCalledWith(
      2,
      "/api/v1/tenants/tenant-1/warehouses/warehouse-1/locations?sort=code",
      { cache: "no-store" },
    );
  });

  it("creates warehouses with a JSON body", async () => {
    await createWarehouse("tenant-1", { code: "MAIN", name: "Main" });

    expect(request).toHaveBeenCalledWith("/api/v1/tenants/tenant-1/warehouses", {
      method: "POST",
      body: { code: "MAIN", name: "Main" },
    });
  });
});

describe("suppliers service", () => {
  it("creates contacts through the nested route", async () => {
    await createContact("tenant-1", "supplier-1", { name: "Casey" });

    expect(request).toHaveBeenCalledWith(
      "/api/v1/tenants/tenant-1/suppliers/supplier-1/contacts",
      { method: "POST", body: { name: "Casey" } },
    );
  });

  it("lists supplier contacts", async () => {
    await listContacts("tenant-1", "supplier-1");

    expect(request).toHaveBeenCalledWith(
      "/api/v1/tenants/tenant-1/suppliers/supplier-1/contacts",
      { cache: "no-store" },
    );
  });
});
