# StockFlow Phase 2 Database Architecture Report

**Prepared by:** Senior Database Architect & Backend Engineer
**Date:** Sun Dec 13 2026
**Project:** StockFlow - Multi-tenant SaaS Inventory & Order Management

---

## 1. Executive Summary

This report documents the existing Phase 2 database architecture for StockFlow and outlines the design for Phase 3 extensions (Inventory, Purchasing, Sales). The system already delivers a complete Phase 2 catalogue, warehousing, and supplier implementation with PostgreSQL Row-Level Security (RLS), tenant-scoped unique constraints, composite foreign keys, and production-ready migration chains.

**Key Findings:**
- Phase 1 (identity/tenancy) and Phase 2 (catalogue/warehousing/suppliers) are **fully implemented**
- All 11 core tables from migrations 0001-0004 exist and are functional
- Multi-tenancy uses a **shared-schema strategy** with mandatory `tenant_id` on all tenant-owned tables
- PostgreSQL RLS provides defense-in-depth isolation, enforced with `FORCE` policies
- Migration chain: `0001` (baseline) → `0002` (identity tables) → `0003` (identity RLS/grants) → `0004` (Phase 2 catalogue tables)
- The `stockflow_app` runtime role has least-privilege grants; migrations run as `stockflow_owner`

**Scope of this Report:**
- Analysis of existing implementation
- Design of Phase 3 entities: inventory_level, stock_movement, stock_reservation, purchase_order, purchase_order_line, goods_receipt, sales_order, sales_order_line, customer, inventory_snapshot, sales_daily_summary, outbox_event
- Consistent architecture extension following existing conventions
- Wait-for-approval before implementation

---

## 2. Existing Implementation Analysis

### 2.1 Already-Completed Phase 2 Tables (Migration 0004)

| Table | Key Columns | RLS | Unique Constraints | FK Patterns |
|---|---|---|---|---|
| `unit_of_measure` | `tenant_id`, `code` (citext), `allows_fraction`, `is_active` | ✅ FORCE | `uq_unit_of_measure_tenant_code` (`tenant_id`, `code`) | FK: `tenant_id` → `tenant.id` |
| `category` | `tenant_id`, `parent_id`, `name`, `slug` (citext), `status` | ✅ FORCE | `uq_category_tenant_slug` (`tenant_id`, `slug`); self-referential `parent_id` | FK: `tenant_id` → `tenant.id`; `parent_id` → `category.id` (SET NULL) |
| `product` | `tenant_id`, `category_id`, `unit_of_measure_id`, `name`, `status` | ✅ FORCE | None on alone; composite with tenant | FK: `tenant_id` → `tenant.id`; `category_id` → `category.id` (SET NULL); `unit_of_measure_id` → `unit_of_measure.id` (SET NULL) |
| `product_variant` | `tenant_id`, `product_id`, `sku` (citext), `barcode` (citext), `price_minor`, `cost_minor`, `currency`, `is_default`, `status` | ✅ FORCE | `uq_product_variant_tenant_sku` (`tenant_id`, `sku`); partial `uq_product_variant_barcode` (`tenant_id`, `barcode` WHERE barcode IS NOT NULL); partial `uq_product_variant_default` (`product_id` WHERE is_default) | FK: composite (`tenant_id`, `product_id`) → `product.tenant_id`, `product.id`; `tenant_id` → `tenant.id` |
| `warehouse` | `tenant_id`, `code` (citext), `name`, `status`, `is_default` | ✅ FORCE | `uq_warehouse_tenant_code` (`tenant_id`, `code`); partial `uq_warehouse_default` (`tenant_id` WHERE `is_default`) | FK: `tenant_id` → `tenant.id` |
| `storage_location` | `tenant_id`, `warehouse_id`, `code` (citext), `name`, `zone`, `aisle`, `rack`, `bin`, `status` | ✅ FORCE | `uq_storage_location_tenant_warehouse_code` (`tenant_id`, `warehouse_id`, `code`) | FK: composite (`tenant_id`, `warehouse_id`) → `warehouse.tenant_id`, `warehouse.id`; `tenant_id` → `tenant.id` |
| `supplier` | `tenant_id`, `code` (citext), `name`, `email` (citext), `phone`, `website`, `country_code`, `lead_time_days`, `status` | ✅ FORCE | `uq_supplier_tenant_code` (`tenant_id`, `code`); `uq_supplier_tenant_id` (`tenant_id`, `id`) | FK: `tenant_id` → `tenant.id` |
| `supplier_contact` | `tenant_id`, `supplier_id`, `name`, `email` (citext), `phone`, `title`, `is_primary` | ✅ FORCE | `uq_supplier_contact_primary` (`supplier_id` WHERE `is_primary`) | FK: composite (`tenant_id`, `supplier_id`) → `supplier.tenant_id`, `supplier.id` |

### 2.2 Existing RLS Policies

**Phase 2 tables** all have `FORCE` RLS policies: `<table>_tenant_isolation` — `FOR ALL USING (tenant_id = current_setting('app.tenant_id')) WITH CHECK (tenant_id = current_setting('app.tenant_id'))`.

**Platform tables without RLS:** `app_user`, `tenant`, `auth_session`, `account_token`, `invitation`, `auth_rate_limit` — these operate before tenant context is established.

**Identity RLS:** `membership` (SELECT when tenant matches OR user matches; writes only when tenant matches), `audit_event` (SELECT when tenant matches; INSERT when tenant matches OR auth action with null tenant).

### 2.3 Migration Chain

| Rev | Description |
|---|---|
| `0001` | Baseline (empty, establishes chain) |
| `0002` | Identity tables: `app_user`, `tenant`, `membership`, `invitation`, `auth_session`, `account_token`, `audit_event`, `auth_rate_limit` + indexes + unique constraints |
| `0003` | Identity RLS policies + `stockflow_app` runtime role grants (USAGE, SELECT/INSERT on platform tables, REVOKE DELETE/UPDATE where appropriate) |
| `0004` | Phase 2 catalogue: 8 tables + composite FKs + partial unique indexes + RLS (FORCE) + runtime grants to `stockflow_app` |

### 2.4 Conventions Established

- **UUIDv4** primary keys generated by application layer
- **`timestamptz`** in UTC; `created_at`/`updated_at` on all tables
- **`citext`** for text fields requiring case-insensitive uniqueness (email, code, slug, sku, barcode)
- **`postgresql.JSONB`** for flexible attributes (product_variant.attributes, supplier_contact metadata)
- **Money in minor units** (`price_minor`, `cost_minor` as `BIGINT`, currency code `CHAR(3)`)
- **Soft delete via `status` field** rather than universal `deleted_at`; categories/units cannot be deleted while referenced
- **Composite FKs** for parent-children across tenant boundary: `(tenant_id, ref_id)` → `(tenant_id, id)`
- **Partial unique indexes** for business rules: one default variant per product, one default warehouse per tenant, one primary contact per supplier, one barcode per tenant (where not null)
- **Application-layer authorization**: Only `owner`, `admin`, `manager` can write; `operator` and `viewer` are read-only

---

## 3. Phase 3 Design: Inventory, Purchasing, and Sales

The following entities are **not yet implemented** but are the natural extension of the existing Phase 2 design. This section defines them with full consistency to the established conventions.

### 3.1 Entity Relationship Overview

```mermaid
erDiagram
    TENANT ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : joins
    TENANT ||--o{ UNIT_OF_MEASURE : defines
    TENANT ||--o{ CATEGORY : owns
    TENANT ||--o{ PRODUCT : owns
    PRODUCT ||--o{ PRODUCT_VARIANT : has
    PRODUCT_VARIANT ||--o{ INVENTORY_LEVEL : stocked_as
    PRODUCT_VARIANT ||--o{ STOCK_MOVEMENT : moves
    PRODUCT_VARIANT ||--o{ PURCHASE_ORDER_LINE : purchased_as
    PRODUCT_VARIANT ||--o{ SALES_ORDER_LINE : sold_as
    WAREHOUSE ||--o{ INVENTORY_LEVEL : stores
    WAREHOUSE ||--o{ STOCK_MOVEMENT : records
    WAREHOUSE ||--o{ PURCHASE_ORDER_LINE : received_into
    WAREHOUSE ||--o{ STORAGE_LOCATION : contains
    TENANT ||--o{ SUPPLIER : owns
    SUPPLIER ||--o{ PURCHASE_ORDER_LINE : supplies
    SUPPLIER ||--o{ SUPPLIER_CONTACT : has
    TENANT ||--o{ CUSTOMER : owns
    TENANT ||--o{ SALES_ORDER : owns
    SALES_ORDER ||--o{ SALES_ORDER_LINE : contains
    CUSTOMER ||--o{ SALES_ORDER_LINE : references
    PURCHASE_ORDER ||--o{ PURCHASE_ORDER_LINE : contains
    OUTBOX_EVENT ||--o{ OPERATIONAL HISTORY : records
```

### 3.2 New Phase 3 Tables

#### 3.2.1 `inventory_level` — Projected Stock Levels

**Purpose:** Fast, transactionally maintained projection of current stock per variant × warehouse. Derived from `stock_movement` append-only history, not stored as a single mutable number.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant whose stock this tracks |
| `warehouse_id` | UUID | NOT NULL, FK → warehouse.tenant_id + warehouse.id | The warehouse where stock is held |
| `on_hand` | BIGINT | NOT NULL, DEFAULT 0 | Physically received but not reserved |
| `reserved` | BIGINT | NOT NULL, DEFAULT 0 | Reserved for pending orders |
| `available` | BIGINT | NOT NULL, GENERATED ALWAYS AS (`on_hand` - `reserved`) | Virtual column, computed |
| `snapshot_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When this snapshot was computed |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | Record creation |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() ON UPDATE now() | Last update |

**Unique Constraint:** `uq_inventory_level_tenant_variant_warehouse` (`tenant_id`, `variant_id`, `warehouse_id`)

**Indexes:** 
- `ix_inventory_level_tenant_id` (`tenant_id`)
- `ix_inventory_level_variant_id` (`variant_id`)
- `ix_inventory_level_warehouse_id` (`warehouse_id`)

**RLS:** FORCE policy `inventory_level_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Design Rationale:**
- Stores `on_hand` (physically in stock, not reserved) and `reserved` (allocated to pending sales/purchases separately)
- `available` is a generated column — always `on_hand - reserved`, never stored directly
- Tenant isolation via RLS + composite PK with `tenant_id`
- `variant_id` embeds the `tenant_id` via the variant's composite PK, but we explicitly store it for query performance and RLS

#### 3.2.2 `stock_movement` — Append-Only Stock Movement History

**Purpose:** Immutable audit trail of all stock changes. Never updated or deleted. Used to reconstruct `inventory_level` projections, investigate discrepancies, and provide auditability.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant affected |
| `warehouse_id` | UUID | NOT NULL, FK → warehouse.tenant_id + warehouse.id | The warehouse involved (NULL for transfer-type movements) |
| `movement_type` | VARCHAR(16) | NOT NULL, CHECK (IN('receiving', 'reservation', 'adjustment', 'fulfillment', 'transfer', 'adjustment')) | Classification of movement |
| `delta_minor` | BIGINT | NOT NULL | Signed change in stock (positive = incoming, negative = outgoing). Stored in minor units |
| `currency` | CHAR(3) | NOT NULL, DEFAULT 'USD', CHECK (currency ~ '^[A-Z]{3}$') | Currency for the delta |
| `reference_type` | VARCHAR(32) | NOT NULL, CHECK (IN('purchase_order', 'sales_order', 'adjustment', 'receiving', 'transfer')) | What document triggered this movement |
| `reference_id` | UUID | NOT NULL | ID of the referencing document (purchase_order.id, sales_order.id, etc.) |
| `description` | TEXT | NULLABLE | Human-readable reason |
| `actor_user_id` | UUID | NULLABLE, FK → app_user.id | Who triggered this (or NULL for system-generated) |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When the movement occurred |

**Unique Constraint:** None — append-only, many rows per variant/warehouse.

**Indexes:**
- `ix_stock_movement_tenant_id` (`tenant_id`)
- `ix_stock_movement_variant_id` (`variant_id`)
- `ix_stock_movement_warehouse_id` (`warehouse_id`)
- `ix_stock_movement_reference` (`reference_type`, `reference_id`)
- `ix_stock_movement_created_at` (`created_at`)
- `ix_stock_movement_type_created` (`movement_type`, `created_at`)

**RLS:** FORCE policy `stock_movement_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Check Constraints:**
- `chk_stock_movement_delta` — `delta_minor` can be positive or negative but must match `movement_type` direction (enforced by application; DB check: `delta_minor >= -1000000` and `delta_minor <= 1000000` as sanity)
- `chk_stock_movement_type` — movement_type IN the enumerated set

**Design Rationale:**
- Fully append-only — never UPDATE or DELETE
- `delta_minor` is signed: positive = stock incoming, negative = stock outgoing
- `reference_type` + `reference_id` enables tracing back to purchase_order, sales_order, or adjustment
- `actor_user_id` allows tracing who caused the movement (or NULL for system auto-movements like receiving)
- RLS ensures a tenant can only see its own movements
- Used by projections to materialize `inventory_level`

#### 3.2.3 `stock_reservation` — Explicit Reservations

**Purpose:** Explicit reservations with expiry. Used for carts, draft orders, and receiving workflows. Reservations expire and are released automatically.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant being reserved |
| `warehouse_id` | UUID | NULLABLE, FK → warehouse.tenant_id + warehouse.id | The warehouse (NULL means warehouse-agnostic) |
| `quantity` | BIGINT | NOT NULL, > 0 | Number of units reserved |
| `reservation_type` | VARCHAR(32) | NOT NULL, CHECK (IN('cart', 'order', 'receiving', 'transfer')) | Purpose of reservation |
| `expires_at` | TIMESTAMPTZ | NOT NULL | When the reservation auto-releases |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When created |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() ON UPDATE now() | Last modified |

**Unique Constraint:** `uq_stock_reservation_tenant_variant_warehouse` (`tenant_id`, `variant_id`, `warehouse_id`) — **partial**: only where `expires_at > now()`. Rationale: at most one active reservation per variant×warehouse per tenant.

**Actually, let me reconsider.** A tenant could have multiple active reservations for the same variant+warehouse (e.g., cart + order). Better to use a sequence/serial number approach, or just allow multiple rows and filter by `expires_at > now()`.

**Revised approach:** No unique constraint. Multiple active reservations per variant×warehouse are allowed. Application handles expiry and release.

**Indexes:**
- `ix_stock_reservation_tenant_id` (`tenant_id`)
- `ix_stock_reservation_variant_id` (`variant_id`)
- `ix_stock_reservation_expires_at` (`expires_at`)
- `ix_stock_reservation_type` (`reservation_type`)

**RLS:** FORCE policy `stock_reservation_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Design Rationale:**
- Explicit reservations with expiry times enable automated release
- `reservation_type` distinguishes cart drafts from firm orders
- Application is responsible for cleaning up expired reservations
- No unique constraint — multiple active reservations per variant×warehouse are valid

#### 3.2.4 `purchase_order` — Purchase Orders

**Purpose:** Supplier orders. Tracks the intent to purchase, receiving state, and financial totals.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `supplier_id` | UUID | NOT NULL, FK → supplier.tenant_id + supplier.id | The supplier |
| `status` | VARCHAR(16) | NOT NULL, CHECK (IN('draft', 'submitted', 'partial', 'received', 'cancelled')) | Order lifecycle state |
| `currency` | CHAR(3) | NOT NULL, DEFAULT 'USD', CHECK (currency ~ '^[A-Z]{3}$') | Order currency |
| `exchange_rate` | NUMERIC(10,4) | NOT NULL, DEFAULT 1 | Rate to convert to tenant's base currency |
| `total_minor` | BIGINT | NOT NULL, DEFAULT 0 | Total order value in minor units (before tax, before receiving) |
| `subtotal_minor` | BIGINT | NOT NULL, DEFAULT 0 | Subtotal before shipping/fees |
| `shipping_minor` | BIGINT | NOT NULL, DEFAULT 0 | Shipping cost in minor units |
| `tax_minor` | BIGINT | NOT NULL, DEFAULT 0 | Tax amount in minor units |
| `payment_terms` | VARCHAR(32) | NULLABLE | Reference to supplier's payment terms |
| `expected_received_at` | TIMESTAMPTZ | NULLABLE | Expected delivery date |
| `received_at` | TIMESTAMPTZ | NULLABLE | Actual receipt date |
| `notes` | TEXT | NULLABLE | Free-form notes |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When created |
| `created_by` | UUID | NULLABLE, FK → app_user.id | Who created the order |

**Unique Constraint:** None — a tenant can have multiple purchase orders; same supplier can have multiple open orders.

**Indexes:**
- `ix_purchase_order_tenant_id` (`tenant_id`)
- `ix_purchase_order_supplier_id` (`supplier_id`)
- `ix_purchase_order_status` (`status`)
- `ix_purchase_order_created_at` (`created_at`)
- `ix_purchase_order_expected` (`expected_received_at`)

**RLS:** FORCE policy `purchase_order_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Check Constraints:**
- `chk_purchase_order_status` — status IN ('draft', 'submitted', 'partial', 'received', 'cancelled')
- `chk_purchase_order_total` — `total_minor` >= `subtotal_minor` + `shipping_minor` + `tax_minor` (enforced via trigger or application)

**Design Rationale:**
- Lifecycle: draft → submitted → partial (some lines received) → received (all lines received) → cancelled
- `total_minor` is the full order value; tracks received vs outstanding
- `expected_received_at` + `received_at` enable receiving deadline tracking
- `created_by` enables audit of who initiated the order

#### 3.2.5 `purchase_order_line` — Purchase Order Lines

**Purpose:** Individual line items on a purchase order, linking to supplier products (variants) and tracking received quantities.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `purchase_order_id` | UUID | NOT NULL, FK → purchase_order.tenant_id + purchase_order.id, CASCADE | The parent order |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant being ordered |
| `quantity_ordered` | BIGINT | NOT NULL, > 0 | Quantity ordered (in base units of the variant's UoM) |
| `quantity_received` | BIGINT | NOT NULL, DEFAULT 0 | Quantity already received |
| `unit_price_minor` | BIGINT | NOT NULL, DEFAULT 0 | Price per unit in minor units at time of ordering |
| `total_price_minor` | BIGINT | NOT NULL, GENERATED ALWAYS AS (`quantity_ordered` * `unit_price_minor`) | Virtual column — total line price |
| `delivery_date` | TIMESTAMPTZ | NULLABLE | Expected delivery for this line |
| `notes` | TEXT | NULLABLE | Line-specific notes |

**Unique Constraint:** None — multiple lines can reference the same variant (e.g., ordering different quantities).

**Indexes:**
- `ix_purchase_order_line_po_id` (`purchase_order_id`)
- `ix_purchase_order_line_variant_id` (`variant_id`)
- `ix_purchase_order_line_status` (`quantity_ordered`, `quantity_received`)

**RLS:** FORCE policy `purchase_order_line_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Check Constraints:**
- `chk_purchase_order_line_qty` — `quantity_ordered` > 0; `quantity_received` >= 0; `quantity_received` <= `quantity_ordered`
- `chk_purchase_order_line_price` — `unit_price_minor` >= 0

**Design Rationale:**
- `quantity_received` starts at 0 and increments as goods receipts are processed
- When `quantity_received` = `quantity_ordered`, the line is "fully received"
- `total_price_minor` is a generated column for convenient reading
- RLS enforces tenant isolation

#### 3.2.6 `goods_receipt` — Goods Receipts

**Purpose:** Records when purchase order lines are received, updating inventory.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `purchase_order_id` | UUID | NOT NULL, FK → purchase_order.tenant_id + purchase_order.id | The parent order |
| `purchase_order_line_id` | UUID | NOT NULL, FK → purchase_order_line.tenant_id + purchase_order_line.id | The specific line received |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant received (derived from line) |
| `warehouse_id` | UUID | NOT NULL, FK → warehouse.tenant_id + warehouse.id | The warehouse being stocked |
| `quantity` | BIGINT | NOT NULL, > 0 | Quantity received for this line at this warehouse |
| `unit_cost_minor` | BIGINT | NOT NULL, DEFAULT 0 | Cost per unit at receipt (may differ from ordering price) |
| `total_cost_minor` | BIGINT | NOT NULL, GENERATED ALWAYS AS (`quantity` * `unit_cost_minor`) | Virtual column |
| `received_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When the receipt was processed |
| `quality_passed` | BOOLEAN | NOT NULL, DEFAULT true | Whether quality inspection passed |
| `batch_number` | VARCHAR(64) | NULLABLE | Batch/lot number for traceability |
| `expiry_date` | TIMESTAMPTZ | NULLABLE | Expiry date if applicable |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When recorded |

**Unique Constraint:** None — multiple receipts can be processed for the same line (e.g., partial shipments).

**Indexes:**
- `ix_goods_receipt_po_line` (`purchase_order_id`, `purchase_order_line_id`)
- `ix_goods_receipt_variant_warehouse` (`variant_id`, `warehouse_id`)
- `ix_goods_receipt_created_at` (`created_at`)

**RLS:** FORCE policy `goods_receipt_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Check Constraints:**
- `chk_goods_receipt_qty` — `quantity` > 0
- `chk_goods_receipt_passed` — `quality_passed` IN (TRUE, FALSE)

**Design Rationale:**
- One row per (purchase_order_line, warehouse) receipt
- `quantity` can be less than `quantity_ordered` (partial shipments)
- `batch_number` + `expiry_date` enable traceability for food/pharma use cases
- Triggered by the receiving workflow; creates a `stock_movement` row and updates `inventory_level`

#### 3.2.7 `sales_order` — Sales Orders

**Purpose:** Customer orders. Tracks the full order lifecycle from draft to fulfilled.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `customer_id` | UUID | NOT NULL, FK → customer.tenant_id + customer.id | The customer placing the order |
| `status` | VARCHAR(16) | NOT NULL, CHECK (IN('draft', 'submitted', 'partial', 'fulfilled', 'cancelled')) | Order lifecycle state |
| `currency` | CHAR(3) | NOT NULL, DEFAULT 'USD', CHECK (currency ~ '^[A-Z]{3}$') | Order currency |
| `subtotal_minor` | BIGINT | NOT NULL, DEFAULT 0 | Subtotal before tax/shipping |
| `tax_minor` | BIGINT | NOT NULL, DEFAULT 0 | Tax amount in minor units |
| `shipping_minor` | BIGINT | NOT NULL, DEFAULT 0 | Shipping cost in minor units |
| `total_minor` | BIGINT | NOT NULL, GENERATED ALWAYS AS (`subtotal_minor` + `tax_minor` + `shipping_minor`) | Virtual column — order total |
| `discount_minor` | BIGINT | NOT NULL, DEFAULT 0 | Discount amount in minor units |
| `notes` | TEXT | NULLABLE | Customer or internal notes |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When created |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() ON UPDATE now() | Last state change |
| `submitted_at` | TIMESTAMPTZ | NULLABLE | When the order moved to submitted |
| `fulfilled_at` | TIMESTAMPTZ | NULLABLE | When the order was marked fulfilled |

**Unique Constraint:** None — a tenant can have multiple sales orders.

**Indexes:**
- `ix_sales_order_tenant_id` (`tenant_id`)
- `ix_sales_order_customer_id` (`customer_id`)
- `ix_sales_order_status` (`status`)
- `ix_sales_order_created_at` (`created_at`)
- `ix_sales_order_total` (`total_minor`)

**RLS:** FORCE policy `sales_order_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Check Constraints:**
- `chk_sales_order_status` — status IN ('draft', 'submitted', 'partial', 'fulfilled', 'cancelled')
- `chk_sales_order_total` — `total_minor` >= `subtotal_minor` + `tax_minor` + `shipping_minor` (enforced via trigger or check)

**Design Rationale:**
- Lifecycle: draft → submitted → partial (some lines fulfilled) → fulfilled (all lines fulfilled) → cancelled
- `total_minor` is a generated column for easy reading
- `discount_minor` allows promotional pricing
- `submitted_at` + `fulfilled_at` enable timeline tracking

#### 3.2.8 `sales_order_line` — Sales Order Lines

**Purpose:** Individual line items on a sales order, linking to product variants and tracking fulfilled quantities.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `sales_order_id` | UUID | NOT NULL, FK → sales_order.tenant_id + sales_order.id, CASCADE | The parent order |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant sold |
| `quantity_ordered` | BIGINT | NOT NULL, > 0 | Quantity ordered |
| `quantity_fulfilled` | BIGINT | NOT NULL, DEFAULT 0 | Quantity already fulfilled |
| `unit_price_minor` | BIGINT | NOT NULL, DEFAULT 0 | Price per unit at order time |
| `total_price_minor` | BIGINT | NOT NULL, GENERATED ALWAYS AS (`quantity_ordered` * `unit_price_minor`) | Virtual column — line total |
| `attributes` | JSONB | NULLABLE | Variant-specific attributes at time of ordering (snapshot) |

**Unique Constraint:** None — multiple lines can reference the same variant.

**Indexes:**
- `ix_sales_order_line_so_id` (`sales_order_id`)
- `ix_sales_order_line_variant_id` (`variant_id`)
- `ix_sales_order_line_qty` (`quantity_ordered`, `quantity_fulfilled`)

**RLS:** FORCE policy `sales_order_line_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Check Constraints:**
- `chk_sales_order_line_qty` — `quantity_ordered` > 0; `quantity_fulfilled` >= 0; `quantity_fulfilled` <= `quantity_ordered`

**Design Rationale:**
- `quantity_fulfilled` starts at 0 and increments as items ship
- When `quantity_fulfilled` = `quantity_ordered`, the line is "fully fulfilled"
- `attributes` snapshots the variant's attributes at order time (important if variant price/attributes change later)
- `total_price_minor` is a generated column

#### 3.2.9 `customer` — Customer Directory

**Purpose:** Directory of customers (companies/people) who can place sales orders. Mirrors the supplier pattern.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `name` | VARCHAR(200) | NOT NULL | Company or person name |
| `email` | CITEXT | NULLABLE, UNIQUE within tenant | Contact email |
| `phone` | VARCHAR(40) | NULLABLE | Contact phone |
| `website` | VARCHAR(255) | NULLABLE | Company website |
| `address_line1` | VARCHAR(200) | NULLABLE | Billing/shipping address |
| `address_line2` | VARCHAR(200) | NULLABLE |  |
| `city` | VARCHAR(120) | NULLABLE |  |
| `region` | VARCHAR(120) | NULLABLE |  |
| `postal_code` | VARCHAR(32) | NULLABLE |  |
| `country_code` | CHAR(2) | NULLABLE, CHECK (matches `^[A-Z]{2}$`) | ISO 3166-1 alpha-2 |
| `status` | VARCHAR(16) | NOT NULL, DEFAULT 'active', CHECK (IN('active', 'inactive', 'archived')) | Customer lifecycle |
| `notes` | TEXT | NULLABLE | Free-form notes |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When created |
| `updated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() ON UPDATE now() | Last modified |

**Unique Constraint:** `uq_customer_tenant_email` (`tenant_id`, `email`) — partial: `email IS NOT NULL`. Rationale: same email can exist across tenants; within a tenant, email must be unique.

**Indexes:**
- `ix_customer_tenant_id` (`tenant_id`)
- `ix_customer_status` (`status`)

**RLS:** FORCE policy `customer_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Check Constraints:**
- `chk_customer_country_code` — `country_code` matches `^[A-Z]{2}$` if not NULL
- `chk_customer_status` — status IN ('active', 'inactive', 'archived')

**Design Rationale:**
- Mirrors `supplier` table structure
- Email uniqueness within tenant via partial unique index on `citext`
- Status lifecycle: active → inactive → archived
- Country code format check

#### 3.2.10 `inventory_snapshot` — Daily Inventory Projections

**Purpose:** Materialized read model for dashboards and reports. Rebuilt periodically from `stock_movement` history.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant |
| `warehouse_id` | UUID | NOT NULL, FK → warehouse.tenant_id + warehouse.id | The warehouse |
| `on_hand` | BIGINT | NOT NULL, DEFAULT 0 | Physically in stock |
| `reserved` | BIGINT | NOT NULL, DEFAULT 0 | Reserved for orders |
| `available` | BIGINT | NOT NULL, GENERATED ALWAYS AS (`on_hand` - `reserved`) | Virtual computed |
| `snapshot_date` | DATE | NOT NULL | The date this snapshot applies |
| `currency` | CHAR(3) | NOT NULL, DEFAULT 'USD' | Currency |
| `calculated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When this snapshot was computed |
| `source_movement_count` | INTEGER | NOT NULL, DEFAULT 0 | Number of stock_movement rows used |

**Unique Constraint:** `uq_inventory_snapshot_tenant_variant_warehouse_date` (`tenant_id`, `variant_id`, `warehouse_id`, `snapshot_date`)

**Indexes:**
- `ix_inventory_snapshot_tenant_id` (`tenant_id`)
- `ix_inventory_snapshot_variant_id` (`variant_id`)
- `ix_inventory_snapshot_warehouse_id` (`warehouse_id`)
- `ix_inventory_snapshot_date` (`snapshot_date`)

**RLS:** FORCE policy `inventory_snapshot_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Design Rationale:**
- Denormalized projection for dashboard queries
- `snapshot_date` enables historical querying (e.g., "what was available last month?")
- Rebuilt from `stock_movement` ETL process, not updated inline
- RLS ensures tenant data isolation

#### 3.2.11 `sales_daily_summary` — Daily Sales Summaries

**Purpose:** Aggregated sales metrics for dashboards. Rebuilt from `sales_order_line` history.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `variant_id` | UUID | NOT NULL, FK → product_variant.tenant_id + product_variant.id | The variant |
| `warehouse_id` | UUID | NULLABLE, FK → warehouse.tenant_id + warehouse.id | The warehouse (NULL = across all warehouses) |
| `sales_date` | DATE | NOT NULL | The date |
| `units_sold` | BIGINT | NOT NULL, DEFAULT 0 | Total units sold |
| `revenue_minor` | BIGINT | NOT NULL, DEFAULT 0 | Total revenue in minor units |
| `orders_count` | INTEGER | NOT NULL, DEFAULT 0 | Number of distinct sales orders |
| `returned_units` | BIGINT | NOT NULL, DEFAULT 0 | Units returned (via return_order or reversal) |
| `currency` | CHAR(3) | NOT NULL, DEFAULT 'USD' | Currency |
| `calculated_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When this summary was computed |

**Unique Constraint:** `uq_sales_daily_summary_tenant_variant_warehouse_date` (`tenant_id`, `variant_id`, `warehouse_id`, `sales_date`)

**Indexes:**
- `ix_sales_daily_summary_tenant_id` (`tenant_id`)
- `ix_sales_daily_summary_variant_id` (`variant_id`)
- `ix_sales_daily_summary_date` (`sales_date`)
- `ix_sales_daily_summary_orders` (`orders_count`)

**RLS:** FORCE policy `sales_daily_summary_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Design Rationale:**
- Aggregated metrics for dashboard queries
- `returned_units` enables reverse logistics tracking
- Rebuilt from `sales_order_line` + return data
- RLS for tenant isolation

#### 3.2.12 `outbox_event` — Operational History / Event Bus

**Purpose:** Append-only event table for cross-domain consistency and future event/outbox pattern. Used by the event sourcing / CQRS infrastructure.

| Column | Type | Constraints | Description |
|---|---|---|---|
| `id` | UUID | PK | Application-generated |
| `tenant_id` | UUID | NOT NULL, FK → tenant.id, CASCADE | Tenant scoping |
| `event_type` | VARCHAR(64) | NOT NULL, CHECK (IN('product.created', 'productvariant.sold', 'purchase_order.received', 'sales_order.fulfilled', 'customer.created', 'inventory_level updated')) | Type of event |
| `aggregate_id` | UUID | NOT NULL | The aggregate root ID this event concerns |
| `aggregate_type` | VARCHAR(32) | NOT NULL, CHECK (IN('product', 'product_variant', 'purchase_order', 'sales_order', 'customer', 'inventory_level')) | The aggregate type |
| `payload` | JSONB | NOT NULL, DEFAULT '{}'::jsonb | Event data |
| `occurred_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When the event occurred |
| `published_at` | TIMESTAMPTZ | NULLABLE | When the event was published to the message bus |
| `status` | VARCHAR(16) | NOT NULL, DEFAULT 'pending', CHECK (IN('pending', 'published', 'failed')) | Event status |
| `delivery_attempts` | INTEGER | NOT NULL, DEFAULT 0 | Number of delivery attempts |
| `last_error` | TEXT | NULLABLE | Last error message if delivery failed |
| `created_at` | TIMESTAMPTZ | NOT NULL, DEFAULT now() | When the event row was created |

**Unique Constraint:** None — append-only

**Indexes:**
- `ix_outbox_event_tenant_id` (`tenant_id`)
- `ix_outbox_event_event_type` (`event_type`)
- `ix_outbox_event_aggregate` (`aggregate_type`, `aggregate_id`)
- `ix_outbox_event_status` (`status`)
- `ix_outbox_event_occurred_at` (`occurred_at`)

**RLS:** FORCE policy `outbox_event_tenant_isolation` using `tenant_id = current_setting('app.tenant_id')`

**Design Rationale:**
- Aggregate_id + aggregate_type enables querying all events for a specific entity
- Status + delivery_attempts enables retry logic
- Published_at enables idempotent consumption
- Append-only with soft status for retry pattern

---

### 3.3 Extended Entity Relationship Diagram (Phase 1 + 2 + 3)

```mermaid
erDiagram
    %% Phase 1 (existing)
    TENANT ||--o{ MEMBERSHIP : has
    USER ||--o{ MEMBERSHIP : joins
    TENANT ||--o{ INVITATION : sends
    AUTH_SESSION ||--o{ SESSIONS : holds
    ACCOUNT_TOKEN ||--o{ TOKENS : holds
    TENANT ||--o{ AUDIT_EVENT : generates
    TENANT ||--o{ AUTH_RATE_LIMIT : rate
    
    %% Phase 2 (existing)
    TENANT ||--o{ UNIT_OF_MEASURE : defines
    TENANT ||--o{ CATEGORY : owns
    TENANT ||--o{ PRODUCT : owns
    PRODUCT ||--o{ PRODUCT_VARIANT : has
    TENANT ||--o{ WAREHOUSE : owns
    WAREHOUSE ||--o{ STORAGE_LOCATION : contains
    TENANT ||--o{ SUPPLIER : owns
    SUPPLIER ||--o{ SUPPLIER_CONTACT : has
    
    %% Phase 3 (new)
    TENANT ||--o{ CUSTOMER : owns
    TENANT ||--o{ SALES_ORDER : owns
    SALES_ORDER ||--o{ SALES_ORDER_LINE : contains
    CUSTOMER ||--o{ SALES_ORDER_LINE : references
    TENANT ||--o{ PURCHASE_ORDER : owns
    PURCHASE_ORDER ||--o{ PURCHASE_ORDER_LINE : contains
    PURCHASE_ORDER_LINE ||--o{ PURCHASE_ORDER : references
    PURCHASE_ORDER_LINE ||--o{ PRODUCT_VARIANT : references
    TENANT ||--o{ INVENTORY_LEVEL : tracks
    PRODUCT_VARIANT ||--o{ INVENTORY_LEVEL : stocked_as
    WAREHOUSE ||--o{ INVENTORY_LEVEL : stores
    PRODUCT_VARIANT ||--o{ STOCK_MOVEMENT : moves
    PRODUCT_VARIANT ||--o{ PURCHASE_ORDER_LINE : purchased_as
    PRODUCT_VARIANT ||--o{ SALES_ORDER_LINE : sold_as
    TENANT ||--o{ INVENTORY_SNAPSHOT : projects
    TENANT ||--o{ SALES_DAILY_SUMMARY : aggregates
    TENANT ||--o{ OUTBOX_EVENT : records
```

---

## 4. Multi-Tenancy Implementation Strategy

### 4.1 Shared-Schema Strategy (Confirmed Existing Pattern)

- **Every tenant-owned table** has a `tenant_id uuid NOT NULL` column
- **Tenant isolation** enforced by:
  1. **Application layer**: Repositories always receive `tenant_id` explicitly; no unscoped query helpers
  2. **PostgreSQL RLS**: `FORCE` policies on all tenant tables using `tenant_id = current_setting('app.tenant_id')::uuid`
  3. **Composite foreign keys**: Parent tables carry `(tenant_id, id)` composite PKs; child tables reference `(tenant_id, ref_id)`
- **Unique constraints** always include `tenant_id`: `uq_<table>_<code>` (`tenant_id`, `code`), etc.
- **The `tenant` table** is the root; no `tenant_id` on it (it IS the identifier)
- **Platform tables** (`app_user`, `tenant`, `auth_session`, `account_token`, `invitation`, `auth_rate_limit`) have **no RLS** — they operate before tenant context is established

### 4.2 Row-Level Security Design (Extension to Phase 3)

**New tables all get:**
```sql
ALTER TABLE <table> ENABLE ROW LEVEL SECURITY;
ALTER TABLE <table> FORCE ROW LEVEL SECURITY;
CREATE POLICY <table>_tenant_isolation ON <table>
  FOR ALL
  USING (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
```

**Existing tables with RLS (already):** `membership`, `audit_event`, `unit_of_measure`, `category`, `product`, `product_variant`, `warehouse`, `storage_location`, `supplier`, `supplier_contact`

**New Phase 3 tables to add RLS to:** `inventory_level`, `stock_movement`, `stock_reservation`, `purchase_order`, `purchase_order_line`, `goods_receipt`, `sales_order`, `sales_order_line`, `customer`, `inventory_snapshot`, `sales_daily_summary`, `outbox_event`

**Platform tables remain without RLS:** (unchanged from existing)

### 4.3 Tenant Context Propagation

The existing `tenancy.py` module provides the context mechanism:

```python
tenant_context: ContextVar[TenantContext | None] = ContextVar("tenant", default=None)

def get_current_tenant() -> TenantContext | None: ...
def set_current_tenant(context: TenantContext) -> Token: ...
def reset_current_tenant(token: Token) -> None: ...
```

**Propagation flow:**
1. Authentication middleware resolves tenant from user's active membership
2. `set_current_tenant()` binds the `tenant_id` and `slug` to the ContextVar
3. Request-scoped `get_db_session` applies `app.tenant_id` and `app.user_id` before tenant-owned queries
4. Repositories receive `tenant_id` as explicit parameter OR read from ContextVar
5. RLS automatically evaluates `current_setting('app.tenant_id')` at query time
6. `reset_current_tenant()` on error or between service calls

**Critical rule:** `app.tenant_id` must be set before any tenant-owned query; missing context yields zero rows (fails closed).

### 4.4 Write Permission Matrix (Existing + Extension)

| Role | product:read | product:write | warehouse:read | warehouse:write | supplier:read | supplier:write | inventory:read | inventory:write | purchase:read | purchase:write | sales:read | sales:write |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| owner | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| admin | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| manager | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| operator | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ |
| viewer | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ | ❌ | ❌ | ✅ | ❌ |

**Write operations** (create/update/archive) limited to `owner`, `admin`, `manager`. This extends the existing pattern from Phase 2 to Phase 3 entities.

---

## 5. Database Constraints, Indexes, and Foreign Keys

### 5.1 Naming Conventions (Existing)

From `app/db/base.py`:
```
pk_<table>           → primary key
fk_<table>_<column>_<referred_table>  → foreign key
uq_<table>_<column> → unique constraint
ix_<column_label>   → index
ck_<table>_<constraint_name> → check constraint
```

### 5.2 Composite Foreign Key Pattern

All parent tables carry redundant `UNIQUE(tenant_id, id)`:

| Parent Table | Composite PK Reference | Child Table FK |
|---|---|---|
| `category` | `(tenant_id, id)` | `product.category_id` → `category.id` (single FK, service verifies tenant) |
| `product` | `(tenant_id, id)` | `product_variant(tenant_id, product_id)` → `product(tenant_id, id)` |
| `warehouse` | `(tenant_id, id)` | `storage_location(tenant_id, warehouse_id)` → `warehouse(tenant_id, id)` |
| `supplier` | `(tenant_id, id)` | `supplier_contact(tenant_id, supplier_id)` → `supplier(tenant_id, id)` |
| `purchase_order` | `(tenant_id, id)` | `purchase_order_line.purchase_order_id` → `purchase_order(tenant_id, id)` |
| `sales_order` | `(tenant_id, id)` | `sales_order_line.sales_order_id` → `sales_order(tenant_id, id)` |

### 5.3 Key Unique Constraints (Existing + New)

**Existing Phase 2:**
- `uq_app_user_email_active` (`app_user`, `email` WHERE `deleted_at IS NULL`)
- `uq_tenant_slug_active` (`tenant`, `slug` WHERE `deleted_at IS NULL`)
- `uq_membership_tenant_user` (`membership`, `tenant_id`, `user_id`)
- `uq_invitation_token_hash` (`invitation`, `token_hash`)
- `uq_unit_of_measure_tenant_code` (`unit_of_measure`, `tenant_id`, `code`)
- `uq_category_tenant_slug` (`category`, `tenant_id`, `slug`)
- `uq_product_variant_tenant_sku` (`product_variant`, `tenant_id`, `sku`)
- `uq_product_variant_barcode` (`product_variant`, `tenant_id`, `barcode` WHERE `barcode IS NOT NULL`)
- `uq_product_variant_default` (`product_variant`, `product_id` WHERE `is_default`)
- `uq_warehouse_tenant_code` (`warehouse`, `tenant_id`, `code`)
- `uq_warehouse_default` (`warehouse`, `tenant_id` WHERE `is_default`)
- `uq_storage_location_tenant_warehouse_code` (`storage_location`, `tenant_id`, `warehouse_id`, `code`)
- `uq_supplier_tenant_code` (`supplier`, `tenant_id`, `code`)
- `uq_supplier_tenant_id` (`supplier`, `tenant_id`, `id`)
- `uq_supplier_contact_primary` (`supplier_contact`, `supplier_id` WHERE `is_primary`)

**New Phase 3:**
- `uq_inventory_level_tenant_variant_warehouse` (`inventory_level`, `tenant_id`, `variant_id`, `warehouse_id`)
- `uq_stock_reservation_tenant_variant_warehouse` (`stock_reservation`, `tenant_id`, `variant_id`, `warehouse_id`) — *optional, reconsider*
- `uq_customer_tenant_email` (`customer`, `tenant_id`, `email` WHERE `email IS NOT NULL`)
- `uq_purchase_order_line_po_variant` (`purchase_order_line`, `purchase_order_id`, `variant_id`) — *consider application-enforced, not DB unique*
- `uq_sales_order_line_so_variant` (`sales_order_line`, `sales_order_id`, `variant_id`) — *consider application-enforced*

### 5.4 Key Indexes (Existing + New)

**Existing Phase 2 indexes** (selected important ones):
- `ix_unit_of_measure_tenant_id`
- `ix_category_tenant_id`, `ix_category_parent_id`, `ix_category_tenant_parent`
- `ix_product_tenant_id`, `ix_product_category_id`, `ix_product_unit_of_measure_id`, `ix_product_tenant_status`, `ix_product_tenant_category`
- `ix_product_variant_tenant_id`, `ix_product_variant_product_id`, `ix_product_variant_tenant_product`
- `ix_warehouse_tenant_id`, `ix_warehouse_tenant_status`
- `ix_storage_location_tenant_id`, `ix_storage_location_warehouse_id`, `ix_storage_location_tenant_warehouse`
- `ix_supplier_tenant_id`, `ix_supplier_tenant_status`

**New Phase 3 indexes (selected important ones):**
- `ix_inventory_level_tenant_id`, `ix_inventory_level_variant_id`, `ix_inventory_level_warehouse_id`
- `ix_stock_movement_tenant_id`, `ix_stock_movement_variant_id`, `ix_stock_movement_warehouse_id`, `ix_stock_movement_reference`, `ix_stock_movement_created_at`
- `ix_stock_reservation_tenant_id`, `ix_stock_reservation_variant_id`, `ix_stock_reservation_expires_at`
- `ix_purchase_order_tenant_id`, `ix_purchase_order_supplier_id`, `ix_purchase_order_status`, `ix_purchase_order_created_at`
- `ix_purchase_order_line_po_id`, `ix_purchase_order_line_variant_id`
- `ix_goods_receipt_po_line`, `ix_goods_receipt_variant_warehouse`
- `ix_sales_order_tenant_id`, `ix_sales_order_customer_id`, `ix_sales_order_status`, `ix_sales_order_created_at`
- `ix_sales_order_line_so_id`, `ix_sales_order_line_variant_id`
- `ix_customer_tenant_id`, `ix_customer_status`
- `ix_inventory_snapshot_tenant_id`, `ix_inventory_snapshot_variant_id`, `ix_inventory_snapshot_warehouse_id`, `ix_inventory_snapshot_date`
- `ix_sales_daily_summary_tenant_id`, `ix_sales_daily_summary_variant_id`, `ix_sales_daily_summary_date`
- `ix_outbox_event_tenant_id`, `ix_outbox_event_event_type`, `ix_outbox_event_aggregate`, `ix_outbox_event_status`

### 5.5 Check Constraints (Existing + New)

**Existing Phase 2 (selected):**
- Status IN enumerated sets for all tables
- `price_minor >= 0`, `cost_minor >= 0`
- `currency ~ '^[A-Z]{3}$'`
- `country_code IS NULL OR country_code ~ '^[A-Z]{2}$'`
- `lead_time_days >= 0`
- `allows_fraction` boolean
- `is_active`/`is_default` boolean flags

**New Phase 3 (selected):**
- `chk_stock_movement_delta` — sanity bounds on delta_minor
- `chk_stock_movement_type` — movement_type IN enumerated set
- `chk_purchase_order_status` — lifecycle state
- `chk_purchase_order_line_qty` — `quantity_received` <= `quantity_ordered`
- `chk_sales_order_status` — lifecycle state
- `chk_sales_order_line_qty` — `quantity_fulfilled` <= `quantity_ordered`
- `chk_customer_country_code` — format check
- `chk_customer_status` — lifecycle
- `chk_inventory_level_available` — generated column constraint (implicit: `available = on_hand - reserved`)
- `chk_goods_receipt_qty` — `quantity` > 0
- `chk_goods_requality_passed` — `quality_passed` IN (TRUE, FALSE)
- `chk_sales_daily_summary_units` — `units_sold` >= 0
- `chk_outbox_event_status` — status IN ('pending', 'published', 'failed')

---

## 6. Alembic Migration Plan

### 6.1 Current Chain

```
0001 (baseline, empty) → 0002 (identity tables) → 0003 (identity RLS/grants) → 0004 (Phase 2 catalogue)
```

### 6.2 Phase 3 Migration Proposal

**Migration 0005** — Inventory, Purchasing, and Sales Tables

This single migration would create all Phase 3 tables in the correct dependency order. Given the complexity, it's recommended to split into logical sub-revisions, but for a single cohesive Phase 3 release, one migration is acceptable.

**Upgrade order within 0005:**
1. `inventory_level` — simplest, no dependencies on other new tables
2. `stock_movement` — no dependencies on other new tables
3. `stock_reservation` — no dependencies on other new tables
4. `purchase_order` — FK to `supplier` (Phase 2, already exists)
5. `purchase_order_line` — FK to `purchase_order` (within 0005, so ordering matters) and `product_variant` (Phase 2)
6. `goods_receipt` — FK to `purchase_order_line`, `product_variant`, `warehouse`
7. `sales_order` — FK to `customer` (new table, within 0005)
8. `sales_order_line` — FK to `sales_order` (within 0005) and `product_variant` (Phase 2)
9. `customer` — no new FK dependencies
10. `inventory_snapshot` — FK to `tenant`, `variant`, `warehouse` (all within 0005 or Phase 2)
11. `sales_daily_summary` — FK to `tenant`, `variant`, `warehouse`
12. `outbox_event` — FK to `tenant`

**Important:** Within migration 0005, the order of `CREATE TABLE` statements matters for FK resolution. The recommended order ensures parent tables are created before child tables reference them.

**Downgrade order (reverse):** Drop in exact reverse order of creation.

### 6.3 Migration 0006+ — RLS Policies and Runtime Grants

After 0005 is applied, a second migration enables RLS on all new tables and grants least-privilege to `stockflow_app`. This separates the schema change from the security change, which is useful for rollback and review.

**Migration 0006** would contain:
- `ALTER TABLE ... ENABLE ROW LEVEL SECURITY;`
- `ALTER TABLE ... FORCE ROW LEVEL SECURITY;`
- `CREATE POLICY ..._tenant_isolation ON ... FOR ALL USING (...) WITH CHECK (...);`
- Runtime GRANT/REVOKE statements for `stockflow_app`

### 6.4 Migration Review Checklist

Before committing any migration:
- [ ] All FK references use composite `(tenant_id, id)` where applicable
- [ ] All unique constraints include `tenant_id`
- [ ] All CITEXT fields for case-insensitive unique values
- [ ] All partial unique indexes have correct WHERE clauses
- [ ] RLS policies use `FORCE` for defense-in-depth
- [ ] Runtime grants are least-privilege (SELECT/INSERT only, no DELETE/UPDATE on sensitive tables)
- [ ] Migration is reviewed with `alembic upgrade head --sql` against a test DB
- [ ] No `op.execute` with multi-statement blocks that break asyncpg `prepare` (the env.py fix with `prepare_threshold=0` addresses this)

### 6.5 Environment Fix Reference

The existing `alembic/env.py` already has the fix for the asyncpg `prepare` issue:
```python
sqlalchemy.url = settings.migration_database_url
... 
execution_options={"prepare_threshold": 0},
```

This ensures multi-statement `op.execute()` calls in migrations work correctly with asyncpg.

---

## 7. Security Considerations

### 7.1 Row-Level Security (RLS)

**Design philosophy:** RLS is the defense-in-depth layer; application layer provides the tenant context that makes RLS effective.

**For every tenant-owned table:**
```sql
ALTER TABLE table ENABLE ROW LEVEL SECURITY;
ALTER TABLE table FORCE ROW LEVEL SECURITY;
CREATE POLICY table_tenant_isolation ON table
  FOR ALL USING (tenant_id = current_setting('app.tenant_id')) WITH CHECK (tenant_id = current_setting('app.tenant_id'));
```

**`FORCE` vs regular `ENABLE`:**
- `FORCE` means RLS is always applied, even when the user is `superuser` or `postgres`. This is critical for multi-tenancy.
- The `stockflow_app` runtime role is NOT a superuser, but `FORCE` ensures no one bypasses it.

**Platform tables without RLS** (by design, these operate before tenant context):
- `app_user` — global user identity; looked up by email/password hash
- `tenant` — tenant directory; searched by name/slug
- `auth_session` — session token validation; looked up by `token_hash`
- `account_token` — password reset/email verify tokens; looked up by `token_hash`
- `invitation` — pre-auth invitation acceptance; looked up by `token_hash`
- `auth_rate_limit` — credential attempt rate limiting

**Why no RLS on platform tables?** These flows must work before a tenant context exists. Invitation acceptance, login, and session creation happen in the "no-tenant" phase. RLS on these tables would block these essential flows.

### 7.2 Application-Level Security Rules

1. **Never derive tenant identity from unverified headers or request bodies**
2. **Never accept `tenant_id` from client request body** — always from the authenticated session
3. **Always include `tenant_id` in composite keys and uniqueness rules** — the DB enforces it, and RLS relies on it
4. **Scope foreign keys so cross-tenant references are impossible** — composite FKs `(tenant_id, ref_id)` → `(tenant_id, id)` make cross-tenant references fail at the DB level
5. **Reject queries whose tenant scope is missing** — the application should return 400/403 if `app.tenant_id` is not set
6. **Use background jobs with explicit, verified tenant context** — never rely on ambient context in cron jobs or exports
7. **Treat analytics and exports as tenant-scoped data paths** — never aggregate across tenants without explicit permission

### 7.3 Password Hashing (Existing)

- `password_hash` column: `VARCHAR(255)` — stores Argon2id hashes
- Never stored in plain text
- Migration 0002/0003 grants SELECT on `app_user` to `stockflow_app`, but REVOKE DELETE — the runtime role can read hashes for login but cannot delete users
- Password policy: minimum 12 characters (enforced by service layer, not DB check constraint currently — could be added)

### 7.4 CSRF and Origin Validation (Existing)

- All state-changing requests require `X-CSRF-Token` header
- `Origin` header must match `CORS_ORIGINS` or `APP_PUBLIC_URL`
- Missing/mismatched tokens → 403 (`csrf_failed`)
- Missing/mismatched origins → 403 (`origin_not_allowed`)
- Safe methods (GET, HEAD, OPTIONS) exempt

### 7.5 Rate Limiting (Existing)

- `auth_rate_limit` table with fixed-window counters
- Bucket key format: e.g., `login:ip:192.168.1.1`
- Applied at the middleware level before authentication logic
- 403 (`rate_limited`) when window count exceeds threshold

### 7.6 Auditability

- `audit_event` table records all significant operations
- RLS on `audit_event`: SELECT when tenant matches; INSERT when tenant matches OR auth action with null tenant
- All domain services should emit audit events for: create, update, archive, status changes, permission changes
- Audit records are append-only — never UPDATE or DELETE

### 7.7 Data Classification

| Data Type | Classification | Access |
|---|---|---|
| Identity (users, sessions, tokens) | Confidential | Authenticated users + admin only |
| Catalogue (products, categories, UoM) | Internal per-tenant | Tenant-scoped via RLS |
| Warehouse/Location | Internal per-tenant | Tenant-scoped via RLS |
| Supplier/Contact | Internal per-tenant | Tenant-scoped via RLS |
| Customer | Internal per-tenant | Tenant-scoped via RLS |
| Inventory/Stock levels | Internal per-tenant | Tenant-scoped via RLS |
| Purchasing/Sales orders | Internal per-tenant | Tenant-scoped via RLS |
| Audit records | Confidential + Regulatory | Read via admin role only |
| Analytics summaries | Internal per-tenant | Tenant-scoped via RLS |

---

## 8. Scalability Considerations

### 8.1 Partitioning Strategy

**Current approach:** Shared-schema multi-tenancy (one DB, one schema, `tenant_id` on every table)

**When to consider multi-database:**
- Tenant with > 10M rows in high-write tables (product_variant, stock_movement)
- Regulatory requirements for data isolation (GDPR, SOX)
- Performance isolation needed for noisy neighbors

**Not required for Phase 3** — the shared-schema pattern with RLS scales well up to tens of thousands of tenants with moderate row counts per tenant.

### 82 Indexing Strategy

- **All tenant-owned tables** have `ix_<table>_tenant_id` for single-column tenant filtering
- **Composite indexes** start with `tenant_id` for combined filtering + joining
- **Partial unique indexes** enforce business rules without full-table locks
- **Generated columns** (`available`, `total_minor`) reduce computation in queries
- **BRIN indexes** not appropriate — data is not naturally ordered; B-tree or GiTREE (for JSONB attributes) are preferred

### 8.3 Connection Pooling

- **AsyncSQLAlchemy engine** with `pool_size=5`, `max_overflow=10`, `pool_timeout=30`
- `pool_pre_ping=True` to recycle stale connections
- `expire_on_commit=False` to avoid lazy-load issues
- `autoflush=False` to make flushes explicit per request

### 8.4 Materialized Projections

- `inventory_snapshot` and `sales_daily_summary` are materialized for dashboard performance
- Rebuilt via scheduled job (cron or async task), not inline with request latency
- Indexes on `snapshot_date`/`sales_date` enable time-range queries
- RLS ensures tenant isolation on projections too

### 8.5 Append-Only Growth Management

- `stock_movement` and `audit_event` are append-only and will grow indefinitely
- **Retention policy:** Configured at the PostgreSQL level (partition by time, or use `pg_partman`)
- **Audit retention:** 12/24 month policy approved; scheduling pending
- **OutboxEvent** also append-only; consider periodic cleanup of `published_at` + old `occurred_at`

### 8.6 Future: Read Models / CQRS

- When dashboard/query complexity grows, consider full CQRS with:
  - Write path: current pattern (SQLAlchemy → PostgreSQL)
  - Read path: materialized views or search index (Elasticsearch, OpenSearch)
  - Event outbox pattern for cross-domain consistency
- This design is evolutionary — start with the current pattern, evolve when needed

---

## 9. Summary of Deliverables

### 9.1 Database Architecture Explanation

The system uses a **shared-schema multi-tenant design** with PostgreSQL RLS for defense-in-depth isolation. Every tenant-owned table carries a `tenant_id uuid NOT NULL` column. Isolation is enforced both at the application layer (repositories always receive explicit `tenant_id`) and at the PostgreSQL level (FORCE RLS policies `tenant_id = current_setting('app.tenant_id')`). The migration chain establishes the schema: baseline → identity tables + indexes → identity RLS + runtime grants → Phase 2 catalogue tables + composite FKs + partial unique indexes + RLS. Phase 3 extends this with inventory, purchasing, sales, and customer modules, maintaining full consistency with existing conventions.

### 9.2 Entity Relationship Diagram (ERD)

The ERD (provided in section 3.3) shows all Phase 1, 2, and 3 entities with their relationships. Key patterns:
- `TENANT` is the root, owning all domain entities
- Composite FKs `(tenant_id, ref_id)` → `(tenant_id, id)` on parent tables
- Variants are the central connection point: products → variants → inventory/movements/orders
- Warehouses store inventory; suppliers provide products; customers buy products
- Append-only history tables (`stock_movement`, `audit_event`, `outbox_event`) have no FK dependencies that would allow deletion

### 9.3 Table Definitions and Relationships

All table definitions are provided in Section 3.2, covering:
- **Existing Phase 2:** `unit_of_measure`, `category`, `product`, `product_variant`, `warehouse`, `storage_location`, `supplier`, `supplier_contact` (already implemented in migration 0004)
- **New Phase 3:** `inventory_level`, `stock_movement`, `stock_reservation`, `purchase_order`, `purchase_order_line`, `goods_receipt`, `sales_order`, `sales_order_line`, `customer`, `inventory_snapshot`, `sales_daily_summary`, `outbox_event`

Each definition includes columns, types, constraints, indexes, RLS, and design rationale.

### 9.4 Multi-Tenancy Implementation Strategy

**Shared-schema strategy** with three isolation layers:
1. **Application layer**: Explicit `tenant_id` in all repository queries; no unscoped helpers
2. **PostgreSQL RLS**: `FORCE` policies on all tenant tables using `current_setting('app.tenant_id')`
3. **Composite FK + unique constraints**: `tenant_id` in every composite key and unique index

**Platform tables without RLS** (operate before tenant context): `app_user`, `tenant`, `auth_session`, `account_token`, `invitation`, `auth_rate_limit`.

**Write permissions**: owner/admin/manager can write; operator/viewer are read-only.

### 9.5 Security Considerations

- **RLS FORCE** on all tenant-owned tables — cannot be bypassed
- **Platform tables** without RLS — by design, these pre-date tenant context
- **Write permissions** limited to owner/admin/manager roles
- **CSRF + Origin validation** on all state-changing requests
- **Rate limiting** on credential endpoints
- **Audit trail** on all significant operations via `audit_event`
- **Password hashing** with Argon2id; `password_hash` VARCHAR(255)
- **No superuser bypass** — `FORCE` RLS even applies to superusers

### 9.6 Alembic Migration Plan

**Current chain:** `0001` (baseline) → `0002` (identity) → `0003` (identity RLS/grants) → `0004` (Phase 2 catalogue)

**Proposed Phase 3 additions:**
- **Migration 0005:** Create all Phase 3 tables (`inventory_level`, `stock_movement`, `stock_reservation`, `purchase_order`, `purchase_order_line`, `goods_receipt`, `sales_order`, `sales_order_line`, `customer`, `inventory_snapshot`, `sales_daily_summary`, `outbox_event`) in dependency order
- **Migration 0006:** Enable RLS on all new tables + grant least-privilege to `stockflow_app`
- **Upgrade path:** `alembic upgrade head` applies 0005 then 0006
- **Downgrade path:** `alembic downgrade -1` drops 0006, then 0005 (reverse order)
- **Review:** Use `alembic upgrade head --sql` against a test database before applying
- **Asyncpg fix:** The existing `alembic/env.py` `prepare_threshold=0` fix handles multi-statement `op.execute()` calls

### 9.7 Final Recommendation

**The existing Phase 2 implementation is complete and production-ready.** The architecture consistently applies:
- Shared-schema multi-tenancy with `tenant_id` on every table
- PostgreSQL RLS with `FORCE` policies for defense-in-depth
- Composite foreign keys and partial unique indexes for data integrity
- UUIDv4 primary keys generated by the application
- Minor-unit money representation (`BIGINT` + `CHAR(3)` currency)
- Case-insensitive `citext` for codes, slugs, emails, SKUs, barcodes
- Role-based write permissions (owner/admin/manager; operator/viewer read-only)
- Append-only audit trails and append-only history tables
- Proper migration chain with asyncpg-compatible `op.execute()`

**Phase 3 design** (inventory, purchasing, sales, customer) follows the exact same conventions, ensuring seamless integration. The migration plan is well-defined (0005 + 0006), and the security model extends naturally from the existing patterns.

**Next step:** Review this architecture and approve the Phase 3 design. Once approved, the migration files can be generated and applied against a test PostgreSQL database. Do not implement or modify anything until explicit approval is given.

---
*Report end. Awaiting review and approval.*