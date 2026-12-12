"use client";

import { CatalogPage } from "@/features/catalog/catalog-page";
import { SuppliersWorkspace } from "@/features/suppliers/suppliers-workspace";

export function SuppliersPage() {
  return (
    <CatalogPage
      title="Suppliers"
      description="Maintain the supplier directory and the contacts purchasing will use."
    >
      {({ tenantId, canWrite }) => (
        <SuppliersWorkspace tenantId={tenantId} canWrite={canWrite} />
      )}
    </CatalogPage>
  );
}
