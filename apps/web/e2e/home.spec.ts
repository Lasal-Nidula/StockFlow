import { expect, test } from "@playwright/test";

test("renders the StockFlow foundation page", async ({ page }) => {
  await page.goto("/");

  await expect(
    page.getByRole("heading", {
      level: 1,
      name: /Inventory and orders, designed for every tenant/i,
    }),
  ).toBeVisible();
  await expect(
    page.getByRole("heading", { name: "Foundation verification" }),
  ).toBeVisible();
});
