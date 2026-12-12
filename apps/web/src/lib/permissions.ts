import type { Role } from "@/types/auth";

const CATALOG_WRITE_ROLES = new Set<Role>(["owner", "admin", "manager"]);

/** Catalogue writes are limited to owners, admins, and managers. */
export function canWriteCatalog(role: Role | undefined): boolean {
  return role !== undefined && CATALOG_WRITE_ROLES.has(role);
}
