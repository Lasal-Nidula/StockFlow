import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

import { ProductsWorkspace } from "@/features/products/products-workspace";

const services = vi.hoisted(() => ({
  listProducts: vi.fn(),
  getProduct: vi.fn(),
  createProduct: vi.fn(),
  updateProduct: vi.fn(),
  archiveProduct: vi.fn(),
  listVariants: vi.fn(),
  createVariant: vi.fn(),
  updateVariant: vi.fn(),
  archiveVariant: vi.fn(),
  listCategories: vi.fn(),
  createCategory: vi.fn(),
  updateCategory: vi.fn(),
  deleteCategory: vi.fn(),
  listUnits: vi.fn(),
  createUnit: vi.fn(),
  updateUnit: vi.fn(),
  deleteUnit: vi.fn(),
}));

vi.mock("@/services/products-service", () => services);

const emptyPage = { items: [], total: 0, limit: 100, offset: 0 };

beforeEach(() => {
  services.listProducts.mockResolvedValue(emptyPage);
  services.listCategories.mockResolvedValue(emptyPage);
  services.listUnits.mockResolvedValue(emptyPage);
});

describe("ProductsWorkspace", () => {
  it("shows an empty state once the catalogue loads", async () => {
    render(<ProductsWorkspace tenantId="tenant-1" canWrite={false} />);

    expect(await screen.findByText("No products yet")).toBeInTheDocument();
    expect(services.listProducts).toHaveBeenCalledWith(
      "tenant-1",
      expect.objectContaining({ limit: 100, order: "asc" }),
    );
  });

  it("hides write actions for read-only roles", async () => {
    render(<ProductsWorkspace tenantId="tenant-1" canWrite={false} />);

    await screen.findByText("No products yet");

    expect(
      screen.queryByRole("button", { name: /new product/i }),
    ).not.toBeInTheDocument();
  });

  it("shows the create action for writable roles", async () => {
    render(<ProductsWorkspace tenantId="tenant-1" canWrite />);

    await screen.findByText("No products yet");

    expect(
      screen.getByRole("button", { name: /new product/i }),
    ).toBeInTheDocument();
  });
});
