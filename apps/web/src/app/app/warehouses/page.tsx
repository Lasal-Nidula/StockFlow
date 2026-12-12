import type { Metadata } from "next";

import { WarehousesPage } from "./warehouses-page";

export const metadata: Metadata = {
  title: "Warehouses",
  description: "Manage warehouses and storage locations.",
};

export default function WarehousesRoute() {
  return <WarehousesPage />;
}
