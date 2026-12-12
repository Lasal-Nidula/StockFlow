# Phase 2 — Catalog and Warehousing Design

## 1. Status

Implemented in this phase. Phase 1 identity and tenancy are the prerequisites.
Phase 2 adds tenant-scoped catalog, warehouse, and supplier records. Inventory
quantities, purchasing, and sales remain out of scope.

## 2. Goals

- Maintain products, variants, categories, and units of measure per tenant.
- Maintain warehouses and storage locations per tenant.
- Maintain a supplier directory and supplier contacts per tenant.
- Enforce tenant isolation with RLS and explicit repository filters.
- Enforce the Phase 1 permission matrix on every endpoint.
- Provide list filtering, sorting, pagination, and predictable empty/error
  states in the web application.
- Audit catalogue mutations with tenant context.

## 3. Non-goals

- Stock levels, movements, reservations, and valuation (Phase 3).
- Purchase orders and receiving (Phase 4).
- Sales orders and fulfilment (Phase 5).
- Image uploads, barcode scanning hardware, and import/export jobs.
- Soft-delete restoration UI. Archived records remain queryable by status.

## 4. Data model

All tables have `tenant_id`, `created_at`, and `updated_at`. The tenant table
owns the relationship and uses `ON DELETE CASCADE`. The API role cannot bypass
RLS.

### 4.1 Products

**`unit_of_measure`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `code` | citext | Unique per tenant, upper-cased by the service |
| `name` | varchar(80) | Display name |
| `allows_fraction` | boolean | Quantity precision hint |
| `is_active` | boolean | Defaults to true |

**`category`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `parent_id` | uuid | Optional same-tenant parent |
| `name` | varchar(120) | Display name |
| `slug` | citext | Unique per tenant |
| `description` | text | Optional |
| `status` | text | `active` or `archived` |
| `sort_order` | integer | Defaults to 0 |

**`product`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `category_id` | uuid | Optional same-tenant category |
| `unit_of_measure_id` | uuid | Optional same-tenant unit |
| `name` | varchar(200) | Display name |
| `description` | text | Optional |
| `status` | text | `active` or `archived` |

**`product_variant`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `product_id` | uuid | Composite FK to the same tenant's product |
| `sku` | citext | Unique per tenant |
| `name` | varchar(200) | Display name |
| `barcode` | citext | Optional, unique per tenant when present |
| `price_minor` | bigint | Non-negative minor units |
| `cost_minor` | bigint | Non-negative minor units |
| `currency` | char(3) | ISO 4217, upper-case |
| `attributes` | jsonb | Variant-specific attributes |
| `is_default` | boolean | At most one default per product |
| `status` | text | `active` or `archived` |

### 4.2 Warehouses

**`warehouse`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `code` | citext | Unique per tenant |
| `name` | varchar(160) | Display name |
| `address_line1`, `address_line2` | varchar | Optional address |
| `city`, `region`, `postal_code` | varchar | Optional address |
| `country_code` | char(2) | ISO 3166-1 alpha-2 |
| `timezone` | varchar(64) | IANA timezone name |
| `status` | text | `active` or `inactive` |
| `is_default` | boolean | At most one default per tenant |

**`storage_location`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `warehouse_id` | uuid | Composite FK to the same tenant's warehouse |
| `code` | citext | Unique per warehouse |
| `name` | varchar(120) | Display name |
| `zone`, `aisle`, `rack`, `bin` | varchar | Optional address components |
| `status` | text | `active` or `inactive` |

### 4.3 Suppliers

**`supplier`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `code` | citext | Unique per tenant |
| `name` | varchar(200) | Display name |
| `email` | citext | Optional general mailbox |
| `phone` | varchar(40) | Optional |
| `website` | varchar(255) | Optional |
| `address_line1`, `address_line2` | varchar | Optional address |
| `city`, `region`, `postal_code` | varchar | Optional address |
| `country_code` | char(2) | ISO 3166-1 alpha-2 |
| `payment_terms` | varchar(120) | Optional human-readable terms |
| `lead_time_days` | integer | Non-negative |
| `status` | text | `active`, `inactive`, or `archived` |
| `notes` | text | Optional |

**`supplier_contact`**

| Column | Type | Notes |
| --- | --- | --- |
| `id` | uuid | Primary key |
| `tenant_id` | uuid | Tenant discriminator |
| `supplier_id` | uuid | Composite FK to the same tenant's supplier |
| `name` | varchar(120) | Contact name |
| `email` | citext | Optional |
| `phone` | varchar(40) | Optional |
| `title` | varchar(120) | Optional |
| `is_primary` | boolean | At most one primary per supplier |

## 5. Tenant isolation

Every catalogue table is protected with:

```sql
ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <table> FORCE ROW LEVEL SECURITY;
CREATE POLICY <table>_tenant_isolation ON <table>
  FOR ALL
  USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
```

Repositories also filter `tenant_id` explicitly. Required parent relationships
use composite foreign keys `(tenant_id, parent_id)` so a cross-tenant reference
cannot be written even if an application check is bypassed. Optional references
(category, unit of measure) are validated by the service before assignment.

The runtime role receives `SELECT, INSERT, UPDATE, DELETE` on catalogue tables.
It never owns them and cannot bypass RLS.

## 6. Uniqueness rules

- Unit code, category slug, warehouse code, and supplier code are unique per
  tenant.
- Variant SKU is unique per tenant.
- Variant barcode is unique per tenant when present.
- Storage location code is unique per warehouse.
- At most one default variant per product, one default warehouse per tenant, and
  one primary contact per supplier.
- The same code or SKU may be reused by a different tenant.

## 7. API surface

All routes are under `/api/v1/tenants/{tenant_id}` and require an authenticated
session whose active tenant matches the path tenant. Read endpoints require the
corresponding `:read` permission; mutations require `:write` and a valid CSRF
token.

### 7.1 Products

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/categories` | List categories (`q`, `status`, `parent_id`) |
| `POST` | `/categories` | Create a category |
| `GET` | `/categories/{category_id}` | Read a category |
| `PATCH` | `/categories/{category_id}` | Update a category |
| `DELETE` | `/categories/{category_id}` | Delete an unused category |
| `GET` | `/units-of-measure` | List units (`q`, `is_active`) |
| `POST` | `/units-of-measure` | Create a unit |
| `PATCH` | `/units-of-measure/{unit_id}` | Update a unit |
| `DELETE` | `/units-of-measure/{unit_id}` | Delete an unused unit |
| `GET` | `/products` | List products (`q`, `status`, `category_id`) |
| `POST` | `/products` | Create a product |
| `GET` | `/products/{product_id}` | Read a product with variants |
| `PATCH` | `/products/{product_id}` | Update a product |
| `DELETE` | `/products/{product_id}` | Archive a product and its variants |
| `GET` | `/products/{product_id}/variants` | List variants |
| `POST` | `/products/{product_id}/variants` | Create a variant |
| `PATCH` | `/products/{product_id}/variants/{variant_id}` | Update a variant |
| `DELETE` | `/products/{product_id}/variants/{variant_id}` | Archive a variant |

### 7.2 Warehouses

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/warehouses` | List warehouses (`q`, `status`) |
| `POST` | `/warehouses` | Create a warehouse |
| `GET` | `/warehouses/{warehouse_id}` | Read a warehouse |
| `PATCH` | `/warehouses/{warehouse_id}` | Update a warehouse |
| `DELETE` | `/warehouses/{warehouse_id}` | Deactivate a warehouse |
| `GET` | `/warehouses/{warehouse_id}/locations` | List locations |
| `POST` | `/warehouses/{warehouse_id}/locations` | Create a location |
| `PATCH` | `/warehouses/{warehouse_id}/locations/{location_id}` | Update a location |
| `DELETE` | `/warehouses/{warehouse_id}/locations/{location_id}` | Delete a location |

### 7.3 Suppliers

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/suppliers` | List suppliers (`q`, `status`) |
| `POST` | `/suppliers` | Create a supplier |
| `GET` | `/suppliers/{supplier_id}` | Read a supplier with contacts |
| `PATCH` | `/suppliers/{supplier_id}` | Update a supplier |
| `DELETE` | `/suppliers/{supplier_id}` | Archive a supplier |
| `GET` | `/suppliers/{supplier_id}/contacts` | List contacts |
| `POST` | `/suppliers/{supplier_id}/contacts` | Create a contact |
| `PATCH` | `/suppliers/{supplier_id}/contacts/{contact_id}` | Update a contact |
| `DELETE` | `/suppliers/{supplier_id}/contacts/{contact_id}` | Delete a contact |

List endpoints accept `limit` (1–100, default 20), `offset` (default 0),
`sort`, and `order` (`asc`/`desc`). Sort fields are whitelisted per resource.

## 8. Permissions

The existing matrix is reused without changes:

- `product:read` / `product:write`: categories, units, products, variants.
- `warehouse:read` / `warehouse:write`: warehouses and storage locations.
- `supplier:read` / `supplier:write`: suppliers and contacts.

Owners, admins, and managers can write catalog data. Operators and viewers can
read it. Other roles are unchanged.

## 9. Validation and lifecycle

- Codes, slugs, and SKUs are trimmed; codes are upper-cased, slugs lower-cased.
- Money is stored in minor units and returned as integers with a currency code.
- Currency must be a three-letter upper-case ISO code.
- `price_minor` and `cost_minor` must be non-negative.
- A first variant becomes the default automatically.
- Archiving a default variant promotes another active variant when one exists.
- A default warehouse is unique; setting a new one clears the previous default.
- Deleting a category or unit that is referenced returns `409 Conflict`.
- Deleting a location or contact removes the row; deleting a product, variant,
  warehouse, or supplier archives or deactivates it.

## 10. Audit events

Catalogue mutations write tenant-scoped audit events such as
`catalog.product_created`, `catalog.variant_updated`, and
`catalog.supplier_archived`. The event includes the actor, target, and a small
metadata payload. Audit writes use their own transaction so they survive a
rolled-back request.

## 11. Testing

- Schema and normalisation unit tests.
- Authentication and permission guard tests.
- PostgreSQL integration tests for tenant visibility, duplicate codes, and
  cross-tenant lookups.
- Frontend service tests and catalogue page rendering/error-state tests.
- CI runs the integration tests against PostgreSQL with the runtime role.

## 12. Exit criteria

- Tenant-scoped uniqueness is verified for SKU, warehouse code, and supplier
  code.
- Every list/read/write endpoint rejects cross-tenant access.
- Migration `0004` applies and rolls back cleanly on PostgreSQL.
- API documentation and the web catalogue screens are updated.
- Backend and frontend quality gates pass.
