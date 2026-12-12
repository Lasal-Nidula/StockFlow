"use client";

import { CatalogPage } from "@/features/catalog/catalog-page";
import { WarehousesWorkspace } from "@/features/warehouses/warehouses-workspace";

export function WarehousesPage() {
  return (
    <CatalogPage
      title="Warehouses"
      description="Track physical warehouses and the storage locations inside them."
    >
      {({ tenantId, canWrite }) => (
        <WarehousesWorkspace tenantId={tenantId} canWrite={canWrite} />
      )}
    </CatalogPage>
  );
}
