# StockFlow Project Structure

## Overview

StockFlow is a **multi-tenant inventory and order management SaaS monorepo** organized as a single repository with two independently deployable applications:

- **`apps/api/`** — FastAPI backend (Python 3.13)
- **`apps/web/`** — Next.js 16 frontend (React 19, TypeScript, Tailwind CSS 4)

The repository follows a **shared-schema multi-tenant design** with PostgreSQL Row-Level Security (RLS), where every tenant-owned table includes a `tenant_id` column, and isolation is enforced both at the application layer and by PostgreSQL RLS policies.

---

## Repository Layout

```
StockFlow/
├── apps/
│   ├── api/          # FastAPI application
│   └── web/          # Next.js application
├── docs/             # Architecture and operating documentation
├── infra/            # Infrastructure (Postgres init scripts, Dockerfiles)
├── .github/workflows/  # CI pipeline
├── docker-compose.yml   # Local full-stack environment
├── Makefile          # Common development commands
└── package.json      # npm workspace root
```

---

## Backend: `apps/api/`

### Package Structure

```
apps/api/
├── .venv/            # Python virtual environment
├── alembic/          # Database migration environment
│   ├── versions/     # Migration revisions (0001→0002→0003→0004)
│   └── env.py        # Migration environment config
├── docker-compose.yml  # API + PostgreSQL Compose config
├── Makefile          # Development commands
├──Makefile           # Development commands
├── .env.example      # Environment variable examples
├── pyproject.toml    # Poetry/pip configuration
└── app/              # Source code
    ├── core/         # Configuration, logging, error envelope
    ├── db/           # Engine, session factory, naming conventions
    ├── models/       # SQLAlchemy mixins (UUID, timestamps, tenant_id)
    ├── schemas/      # Pydantic request/response contracts
    ├── services/     # Use cases, authorization, transaction boundaries
    ├── repositories/ # SQLAlchemy queries, tenant filters, persistence
    ├── middleware/   # Request correlation, cache control, cross-cutting HTTP
    ├── dependencies/ # FastAPI dependency providers
    ├── utils/        # Small, stateless helpers
    ├── modules/      # **Vertical domain modules** (auth, tenants, products,
    │                 #   warehouses, suppliers, inventory, purchases,
    │   #   orders, analytics)
    ├── api/          # Versioned routes (`/api/v1/...`)
    │   ├── v1/       # Route registration & includes
    │   └── openapi.json  # Generated OpenAPI schema
    └── main.py       # App factory
```

### Key Modules (Phase 1 + Phase 2)

| Module | Status | Description |
|---|---|---|
| `auth` | ✅ Phase 1 | Email/password registration, sessions, invitations, roles, RLS |
| `tenants` | ✅ Phase 1 | Tenant creation, membership, role assignment |
| `products` | ✅ Phase 2 | CRUD for units, categories, products, variants |
| `warehouses` | ✅ Phase 2 | CRUD for warehouses + storage locations |
| `suppliers` | ✅ Phase 2 | CRUD for suppliers + contacts |

### Migration Chain

| Revision | Description |
|---|---|
| `0001` | Initial baseline (internal) |
| `0002` | Identity tables (`app_user`, `tenant`, `membership`, `invitation`, `auth_session`, `account_token`, `auth_rate_limit`, `audit_event`) |
| `0003` | Identity RLS policies + `stockflow_app` runtime role grants |
| `0004` | **Phase 2 catalogue tables** (unit_of_measure, category, product, product_variant, warehouse, storage_location, supplier, supplier_contact) + composite FKs + partial unique indexes + RLS policies + runtime grants |

### Runtime Configuration

- `DATABASE_URL=postgresql+asyncpg://stockflow_app:<password>@<host>:5432/<database>` — least-privilege runtime role
- `DATABASE_MIGRATION_URL=postgresql+asyncpg://stockflow_owner:<password>@<host>:5432/<database>` — migration owner role
- Migrations run under the owner role; API runtime role cannot bypass RLS
- `pgcrypto` and `citext` extensions enabled at initialization

---

## Frontend: `apps/web/`

### Package Structure

```
apps/web/
├── node_modules/       # npm dependencies
├── src/
│   ├── app/            # Next.js App Router routes and layouts
│   │   ├── (auth)/     # Auth screens (login, register, etc.)
│   │   ├── app/        # Protected workspace shell
│   │   │   ├── products/   # Phase 2 product pages
│   │   │   ├── warehouses/ # Phase 2 warehouse pages
│   │   │   └── suppliers/  # Phase 2 supplier pages
│   │   └── page.tsx    # Landing page
│   ├── components/     # UI primitives (shadcn/ui)
│   │   ├── ui/         # Button, Input, Card, Badge, etc.
│   │   └── auth/       # Form feedback, form fields
│   ├── features/       # Domain feature modules
│   │   ├── products/   # Products workspace + components
│   │   │   ├── products-workspace.tsx  # Main product CRUD page
│   │   │   └── products-workspace.test.tsx  # Vitest tests
│   │   ├── warehouses/ # Warehouses workspace + components
│   │   │   └── warehouses-workspace.tsx
│   │   └── suppliers/  # Suppliers workspace + components
│   ├── hooks/          # Reusable client hooks
│   ├── services/       # **Typed API client functions**
│   │   ├── api-client.ts     # fetch wrapper (JSON, credentials, CSRF, timeout)
│   │   ├── products-service.ts   # list/create/update/product, variant, category, unit
│   │   ├── warehouses-service.ts # list/create/update/warehouse, location
│   │   └── suppliers-service.ts# list/create/update/supplier, contact
│   ├── lib/            # Environment, utilities
│   │   ├── csrf.ts     # CSRF cookie read + in-memory token
│   │   ├── env.ts      # Environment variable parsing
│   │   ├── password-policy.ts  # Password validation (min 12 chars)
│   │   └── utils.ts      # General helpers (cn, cnBeta)
│   └── types/          # Shared TypeScript contracts
│       ├── api.ts      # PaginatedResponse<T>, ApiError
│       └── catalog.ts  # Enums (ProductStatus, VariantStatus, etc.) + interfaces
│   ├── features/workspace/   # workspace-shell.tsx, workspace-nav.tsx, use-workspace-session.ts
│   └── app/app/        # Root layout + metadata
├── src/                # (duplicate src from root)
├── vitest.config.*     # Vitest unit test config
├── vitest.setup.ts     # Vitest setup (cleanup, globals)
├── e2e/                # Playwright E2E specs
├── next.config.ts      # Next.js config (Turbopack, experiments)
├── tsconfig.json       # TypeScript config
├── package.json        # npm workspace deps + build scripts
└── tailwind.config.ts  # Tailwind CSS 4 config
```

### Key Frontend Features

| Feature | Description |
|---|---|
| `workspace-shell.tsx` | Protected shell with session, active tenant, role badges, navigation |
| `workspace-nav.tsx` | Top-nav with Products / Warehouses / Suppliers links |
| `use-workspace-session.ts` | Loads session, handles auth redirect, provides `active_tenant` |
| `catalog-page.tsx` | Higher-order page component that resolves tenant + role gating |
| `products-service.ts` | API calls: `listProducts`, `getProduct`, `createProduct`, `updateProduct`, `archiveProduct`, `listVariants`, `createVariant`, `updateVariant`, `archiveVariant`, `listCategories`, `createCategory`, `updateCategory`, `deleteCategory`, `listUnits`, `createUnit`, `updateUnit`, `deleteUnit` |
| `warehouses-service.ts` | API calls: `listWarehouses`, `getWarehouse`, `createWarehouse`, `updateWarehouse`, `deactivateWarehouse`, `listLocations`, `createLocation`, `updateLocation`, `deleteLocation` |
| `suppliers-service.ts` | API calls: `listSuppliers`, `getSupplier`, `createSupplier`, `updateSupplier`, `archiveSupplier`, `listContacts`, `createContact`, `updateContact`, `deleteContact` |
| `catalog-utils.ts` | `toQueryString`, `tenantBase` query-string helpers |
| `permissions.ts` | `canWriteCatalog(role)` — only owner, admin, manager can write |
| `Field.tsx`, `EmptyState.tsx`, `StatusPill.tsx`, `formatMoney.tsx` | Shared UI primitives |

### Test Coverage

| Tool | Tests | Pass Rate |
|---|---|---|
| Vitest | 36 tests (services, permissions, workspace components) | ✅ 36 passed |
| API Client Tests | Pytest-backed unit tests for `api-request` | ✅ Pass |
| E2E | Playwright specs (browser-critical flows) | ⏳ Pending CI |

---

## Module System: `apps/api/app/modules/`

Each vertical domain is a self-contained module under `app/modules/`. This is the **clean architecture layering**:

```
app/modules/
├── auth/           # Identity (registration, login, sessions, passwords, invitations)
├── tenants/        # Tenant membership, roles, transfer ownership
├── products/       # Phase 2: units, categories, products, variants
│   ├── models.py     # SQLAlchemy models + composite FKs
│   ├── schemas.py    # Pydantic contracts (ProductCreate, ProductVariantCreate, etc.)
│   ├── repositories.py  # Tenant-scoped queries, sort maps, uniqueness checks
│   ├── services.py   # Full ProductCatalogService (CRUD + lifecycle rules)
│   └── router.py     # `/api/v1/tenants/{tenant_id}/...` routes
├── warehouses/     # Phase 2: warehouses + storage locations
│   ├── models.py
│   ├── schemas.py
│   ├── repositories.py
│   └── services.py   # WarehouseCatalogService
│   └── router.py     # `/api/v1/tenants/{tenant_id}/warehouses...` routes
├── suppliers/      # Phase 2: suppliers + contacts
│   ├── models.py
│   ├── schemas.py
│   ├── repositories.py
│   └── services.py   # SupplierCatalogService
│   └── router.py     # `/api/v1/tenants/{tenant_id}/suppliers...` routes
└── common/         # Shared helpers (authorization, enums)
```

### Module Composition Pattern

Each module owns:

| Layer | Responsibility |
|---|---|
| `models.py` | SQLAlchemy mappings + mixins (UUID primary keys, `tenant_id` FK) |
| `schemas.py` | Pydantic request/response contracts + validation |
| `repositories.py` | SQLAlchemy queries, tenant filters, sort maps, uniqueness checks |
| `services.py` | Use cases, authorization checks, transaction boundaries, lifecycle rules |
| `router.py` | FastAPI route registration, dependency injection (`TenantAuth`, `UnitOfWorkDep`) |

**No module bypasses shared layers.** All domain logic flows through services → repositories → SQLAlchemy. No raw SQL in routes.

---

## Tenant Scoping & Multi-tenancy

### Design

- **Shared database, shared schema, mandatory `tenant_id`** on every tenant-owned table
- **Application scoping**: repositories always receive `tenant_id` explicitly; no unscoped query helpers
- **PostgreSQL RLS**: `ENABLE` + `FORCE` policies on all eight Phase 2 tables, using `tenant_id = current_setting('app.tenant_id')::uuid`
- **Platform tables without RLS**: `app_user`, `tenant`, `auth_session`, `account_token`, `invitation`, `auth_rate_limit` — these flows precede tenant context

### Permission Matrix (5 roles)

| Role | product:read | product:write | warehouse:read | warehouse:write | supplier:read | supplier:write |
|---|---|---|---|---|---|---|
| owner | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| admin | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| manager | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ |
| operator | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ |
| viewer | ✅ | ❌ | ✅ | ❌ | ✅ | ❌ |

- Writes (create/update/archive) are **limited to owner, admin, manager**
- Reads are available to all five roles
- CSRF + Origin header validation on state-changing requests

### Tenant Isolation Guarantees

- Tenant A cannot read Tenant B rows by ID
- List endpoints never leak rows across tenants
- Unique constraints allow the same SKU/code in different tenants
- Cross-tenant foreign key references fail
- Missing tenant context fails closed
- Background jobs and exports preserve the same guarantees

---

## API: `apps/api/app/api/v1/`

### Route Prefix

All business routes are under `/api/v1/tenants/{tenant_id}/...`, using existing permissions (`product:*`, `warehouse:*`, `supplier:*`).

### Phase 2 Endpoints (catalogue + warehouse + supplier)

| Resource | Methods | Description |
|---|---|---|
| `units-of-measure` | GET/POST | List/create units of measure |
| `categories` | GET/POST | List/create product categories |
| `products` | GET/POST | List/create products with variants |
| `products/{id}/variants` | GET/POST/PATCH/DELETE | Variant CRUD |
| `warehouses` | GET/POST | List/create warehouses |
| `warehouses/{id}/locations` | GET/POST/PATCH/DELETE | Location CRUD |
| `suppliers` | GET/POST | List/create suppliers |
| `suppliers/{id}/contacts` | GET/POST/PATCH/DELETE | Contact CRUD |

### Error Codes (Phase 2)

| Code | Status | Meaning |
|---|---|---|
| `sku_taken`, `barcode_taken` | 409 | Tenant-scoped uniqueness conflict |
| `warehouse_code_taken`, `location_code_taken`, `supplier_code_taken` | 409 | Parent/tenant uniqueness conflict |
| `category_in_use`, `unit_in_use` | 409 | Reference cannot be deleted while in use |
| `product_not_found`, `warehouse_not_found` | 404 | Missing or cross-tenant resource |
| `invalid_category`, `invalid_unit_of_measure` | 404 | Referenced record not in active tenant |

### OpenAPI Documentation

- Generated at `GET /api/v1/openapi.json`
- Full surface documented in `docs/API_DOCUMENTATION.md`
- Phase 2 surfaces added in the recent doc update

---

## Key Files & Their Purpose

### Core Infrastructure

| File | Purpose |
|---|---|
| `apps/api/alembic/env.py` | Imports all model modules for metadata registration; sets `sqlalchemy.url` from Pydantic Settings |
| `apps/api/alembic/versions/0004_catalog_tables.py` | Migration 0004 — creates 8 tables, indexes, RLS policies, runtime grants |
| `apps/api/app/core/config.py` | Pydantic Settings with `.env` fallback; production values from deployment platform or secret manager |
| `apps/api/app/db/base.py` | Naming convention for constraints (`pk_`, `fk_`, `uq_`, `ix_`, `ck_`) |
| `apps/api/app/middleware/no_store.py` | `NoStoreMiddleware` — prevents caching of authenticated responses |
| `apps/api/app/middleware/request_context.py` | Sets `app.tenant_id` and `app.user_id` from AuthContext before tenant-owned queries |

### Authentication

| File | Purpose |
|---|---|
| `apps/api/app/modules/auth/auth_services.py` | Registration, login, password change, session switching, rate limiting |
| `apps/api/app/modules/auth/router.py` | `/api/v1/auth/*` routes |
| `apps/api/app/modules/auth/repositories.py` | User lookup, membership management, rate-limit counters |
| `apps/api/app/modules/auth/enums.py` | Role enum + permission matrix |
| `apps/web/src/lib/csrf.ts` | CSRF cookie read + in-memory token fallback |

### Frontend Entry Points

| File | Purpose |
|---|---|
| `apps/web/src/app/page.tsx` | Root — renders `<WorkspaceDashboard />` |
| `apps/web/src/app/app/workspace-dashboard.tsx` | Main shell with navigation, role badges, tenant switcher |
| `apps/web/src/features/workspace/workspace-shell.tsx` | Layout with header, tenant badge, children rendering |
| `apps/web/src/features/workspace/workspace-nav.tsx` | Top-nav: Products / Warehouses / Suppliers |
| `apps/web/src/features/workspace/use-workspace-session.ts` | Loads session, redirects on auth failure |

### Phase 2 Feature Pages

| File | Resource |
|---|---|
| `apps/web/src/features/products/products-workspace.tsx` | Products CRUD + variants |
| `apps/web/src/features/warehouses/warehouses-workspace.tsx` | Warehouses + storage locations |
| `apps/web/src/features/suppliers/suppliers-workspace.tsx` | Suppliers + contacts |

### Shared UI Primitives

| File | Purpose |
|---|---|
| `apps/web/src/features/catalog/field.tsx` | Labeled form field |
| `apps/web/src/features/catalog/empty-state.tsx` | Empty state with optional action |
| `apps/web/src/features/catalog/status-pill.tsx` | Status badge (active/inactive) |
| `apps/web/src/features/catalog/format-money.tsx` | Currency formatting |
| `apps/web/components/ui/` | shadcn/ui primitives (Button, Input, Card, Badge, etc.) |

### Testing

| File | Scope |
|---|---|
| `apps/api/tests/integration/test_catalog_flow.py` | Catalogue CRUD + tenant isolation + uniqueness |
| `apps/api/tests/modules/catalog/test_schemas.py` | Pydantic schema validation |
| `apps/web/src/services/catalog-services.test.ts` | Frontend service mock tests |
| `apps/web/src/features/products/products-workspace.test.tsx` | Product workspace component tests |
| `apps/web/vitest.setup.ts` | Global setup (cleanup, afterEach) |

---

## Development Workflow

### Local Development (with Docker)

```bash
# 1. Start PostgreSQL
docker compose up -d postgres

# 2. Apply migrations
docker compose run --rm api alembic upgrade head

# 3. Start the API
docker compose up api   # or: .venv/bin/uvicorn app.main:app --reload

# 4. Start the web app
docker compose up web   # http://localhost:3000
```

### Local Development (without Docker — manual PostgreSQL)

```bash
# 1. Set up PostgreSQL 17 with citext/pgcrypto extensions
# 2. Create roles: stockflow_app (runtime), stockflow_owner (migration)
# 3. Apply migrations: alembic upgrade head
# 4. Install deps: pip install -e ".[dev]" (API), npm install (web)
# 5. Run: .venv/bin/uvicorn app.main:app --reload  &  npm run dev

# Tests (needs both DB URLs configured)
export TEST_DATABASE_URL=postgresql+asyncpg://stockflow_app:...@localhost:5432/stockflow
export TEST_OWNER_DATABASE_URL=postgresql+asyncpg://stockflow:...@localhost:5432/stockflow
make test-api   # Pytest: 50 passed, 8 skipped (RLS integration suite)
npx vitest run   # Vitest: 36 passed
```

### Quality Gates

| Gate | Command | Result |
|---|---|---|
| Lint/Format | `make lint` (`.venv/bin/ruff format . && .venv/bin/ruff check .`) | ✅ Clean |
| Type Check | `make typecheck` (`.venv/bin/mypy app` + `npx tsc --noEmit`) | ✅ 68/69 mypy files clean |
| Backend Tests | `make test` (.venv/bin/pytest) | ✅ 50 passed, 8 skipped |
| Frontend Tests | `npm test` (npx vitest run) | ✅ 36 passed |
| Build | `npm run build` (Next.js standalone build) | ✅ All 14 routes prerendered |
| API Docs | `curl http://localhost:8000/api/v1/openapi.json` | ✅ 17+ Phase 2 paths |

---

## What's Implemented (Phase 1 + Phase 2)

### Phase 1 — Identity and Tenancy Foundation ✅

- Email/password registration with Argon2id hashing
- Opaque server-side sessions via `HttpOnly` + `__Host-` cookies
- Double-submit CSRF protection + `Origin` allowlist
- Five roles with static permission matrix
- Active tenant on session, re-validated on every request
- Server-side sessions expire after 12h idle / 7d absolute
- Email verification + password reset tokens
- Append-only audit events
- PostgreSQL RLS for `membership` + `audit_event`
- Platform tables without RLS (login/session/invitation precede tenant context)
- Rate limiting with PostgreSQL-backed fixed windows

### Phase 2 — Catalogue and Warehousing ✅

- **Products** with variants, SKU/barcode uniqueness per tenant, pricing, cost
- **Categories** with per-tenant slugs and parent/child hierarchy
- **Units of measure** with fractional/whole support
- **Warehouses** with per-tenant codes, default selection, and storage locations
- **Storage locations** with zone/aisle/rack/bin
- **Suppliers** with codes, contacts, and one primary contact per supplier
- Tenant-scoped CRUD APIs with filtering, sorting, offset pagination
- Workspace pages at `/app/products`, `/app/warehouses`, `/app/suppliers`
- Forced RLS and composite tenant-aware foreign keys on all 8 tables
- Database-backed catalogue tests for CRUD, uniqueness, and cross-tenant access

### Pending / Future

- Phase 3 — Inventory ledger (stock movements, reservations, adjustments)
- Phase 4 — Purchase orders, receiving, supplier performance
- Phase 5 — Sales orders, fulfillment, returns
- Phase 6 — Analytics read models, summaries, exports
- OIDC/SSO, MFA, enterprise directory sync
- Redis caching when measurements justify it
- Object storage for product images and documents
- Event/outbox pattern for cross-domain consistency
- OpenTelemetry traces and metrics

---

## Philosophy & Design Principles

| Principle | Decision |
|---|---|
| **Separation of concerns** | Web and API are independently deployable; API separates transport, orchestration, persistence |
| **Clean Architecture** | Routes call services; services call repositories; repositories own SQLAlchemy access |
| **SOLID** | Narrow interfaces, dependency injection through FastAPI, isolated domain modules |
| **DRY** | Shared configuration, logging, pagination, model mixins, UI primitives, test utilities |
| **Explicit configuration** | All runtime values from environment variables; secrets never committed |
| **Multi-tenancy by design** | Every future tenant-owned record carries `tenant_id`; isolation via app + RLS |
| **Observable by default** | Structured JSON logs, request correlation IDs, health checks |
| **Testable layers** | Unit and integration tests for API; unit and E2E tests for web app |
| **Liveness does not check database** | Container startup is not coupled to database availability |
| **Shared-schema multi-tenancy** | Cost-efficient SaaS model with RLS-based isolation |
| **Server components by default** | Smaller client bundles and safer data access |
| **Environment-only secrets** | Prevents credential leakage through source control |

---

## License

Proprietary. All rights reserved.

## Contact & Support

- **Documentation**: `docs/` directory (API, Database Design, Roadmap, Security, Phase 1/2 Design)
- **Issues**: Track in the repository issue tracker
- **Development**: Feature phases follow the `DEVELOPMENT_ROADMAP.md` plan