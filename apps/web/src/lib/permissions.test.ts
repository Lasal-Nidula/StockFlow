import { describe, expect, it } from "vitest";

import { canWriteCatalog } from "./permissions";

describe("canWriteCatalog", () => {
  it("allows owners, admins, and managers", () => {
    expect(canWriteCatalog("owner")).toBe(true);
    expect(canWriteCatalog("admin")).toBe(true);
    expect(canWriteCatalog("manager")).toBe(true);
  });

  it("denies operators, viewers, and missing roles", () => {
    expect(canWriteCatalog("operator")).toBe(false);
    expect(canWriteCatalog("viewer")).toBe(false);
    expect(canWriteCatalog(undefined)).toBe(false);
  });
});
