import type { Metadata } from "next";

import { ProductsPage } from "./products-page";

export const metadata: Metadata = {
  title: "Products",
  description: "Manage products, variants, categories, and units.",
};

export default function ProductsRoute() {
  return <ProductsPage />;
}
