import type { Metadata } from "next";

import { SuppliersPage } from "./suppliers-page";

export const metadata: Metadata = {
  title: "Suppliers",
  description: "Manage suppliers and their contacts.",
};

export default function SuppliersRoute() {
  return <SuppliersPage />;
}
