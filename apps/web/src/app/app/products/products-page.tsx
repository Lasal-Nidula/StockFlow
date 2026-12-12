"use client";

import { CatalogPage } from "@/features/catalog/catalog-page";
import { ProductsWorkspace } from "@/features/products/products-workspace";

export function ProductsPage() {
  return (
    <CatalogPage
      title="Products"
      description="Manage the catalogue of products and stockable variants for this workspace."
    >
      {({ tenantId, canWrite }) => (
        <ProductsWorkspace tenantId={tenantId} canWrite={canWrite} />
      )}
    </CatalogPage>
  );
}
