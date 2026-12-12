import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import Home from "./page";

vi.mock("@/components/shared/health-indicator", () => ({
  HealthIndicator: () => <span>API status</span>,
}));

describe("Home page", () => {
  it("renders the foundation landing page", () => {
    render(<Home />);

    expect(
      screen.getByRole("heading", {
        level: 1,
        name: /Inventory and orders, designed for every tenant/i,
      }),
    ).toBeInTheDocument();
    expect(screen.getByText("Foundation verification")).toBeInTheDocument();
    expect(screen.getByText("API status")).toBeInTheDocument();
  });
});
