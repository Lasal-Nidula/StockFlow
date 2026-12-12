# System Architecture

## 1. Purpose and current scope

StockFlow is a multi-tenant inventory and order management SaaS. This document
describes the target architecture and the foundations already present in the
repository.

The current implementation includes the identity and tenancy foundation plus the
Phase 2 catalogue, warehousing, and supplier modules:

- A Next.js web application with a landing page, auth screens, a protected
  workspace shell, and catalogue pages for products, warehouses, and suppliers.
- A FastAPI service with health, authentication, session, tenant, catalogue,
  warehouse, and supplier endpoints.
- PostgreSQL identity and catalogue tables, row-level security, async SQLAlchemy,
  and Alembic migrations.
- Docker Compose, CI, testing, and documentation.
- No inventory, purchasing, order, or analytics tables or APIs.

## 2. Architecture principles

| Principle | Application |
| --- | --- |
| Separation of concerns | Web and API are independently deployable; the API separates transport, orchestration, and persistence. |
| Clean Architecture | Routes call services; services call repositories; repositories own SQLAlchemy access. |
| SOLID | Narrow interfaces, dependency injection through FastAPI, and isolated domain modules. |
| DRY | Shared configuration, logging, pagination, model mixins, UI primitives, and test utilities. |
| Explicit configuration | All runtime values come from environment variables; secrets are never committed. |
| Multi-tenancy by design | Every future tenant-owned record carries `tenant_id`; isolation will be enforced in the application and by PostgreSQL RLS. |
| Observable by default | Structured JSON logs, request correlation IDs, and health checks. |
| Testable layers | Unit and integration tests for the API; unit and E2E tests for the web app. |

## 3. System context

```mermaid
flowchart LR
    User[Operations user] -->|HTTPS| Web[Next.js web app]
    Web -->|JSON / HTTPS| API[FastAPI API]
    API -->|SQLAlchemy async| DB[(PostgreSQL)]
    API -->|future| Queue[(Job queue)]
    API -->|future| Storage[(Object storage)]
    Web -->|future| Analytics[Analytics read models]
    CI[GitHub Actions] -->|test / build| Web
    CI -->|test / build| API
```

Current implementations include the web shell, identity and tenancy endpoints,
PostgreSQL-backed sessions, and configuration. Queue, object storage, and
analytics are planned extensions.

## 4. Monorepo layout

```text
StockFlow/
├── apps/
│   ├── web/                     # Next.js 16 application
│   │   ├── src/app/             # App Router routes and layouts
│   │   ├── src/components/      # ui, layout, shared
│   │   ├── src/features/        # Domain feature modules
│   │   ├── src/hooks/           # Reusable client hooks
│   │   ├── src/services/        # API client and service functions
│   │   ├── src/lib/             # Environment, utilities
│   │   ├── src/types/           # Shared TypeScript contracts
│   │   ├── e2e/                 # Playwright specs
│   │   └── Dockerfile
│   └── api/                     # FastAPI application
│       ├── app/api/v1/          # Versioned routes
│       ├── app/core/            # Config, logging, errors, tenancy
│       ├── app/db/              # Engine, sessions, metadata
│       ├── app/models/          # Shared mixins; no domain business logic yet
│       ├── app/schemas/         # Pydantic contracts
│       ├── app/services/        # Business orchestration
│       ├── app/repositories/    # Persistence abstractions
│       ├── app/middleware/      # Request context and cache-control middleware
│       ├── app/dependencies/    # FastAPI dependency providers
│       ├── app/utils/           # Shared utilities
│       ├── app/modules/         # Vertical domain modules (auth implemented)
│       ├── alembic/             # Migration environment and revisions
│       ├── tests/               # Pytest suites
│       └── Dockerfile
├── docs/
├── infra/postgres/init/
├── .github/workflows/ci.yml
├── docker-compose.yml
├── Makefile
└── package.json                 # npm workspace root
```

The npm workspace contains only the web application today. Additional shared
TypeScript packages can be added under `packages/` without restructuring.

## 5. Frontend architecture

### 5.1 Responsibilities

- Render the product experience with React Server Components by default.
- Keep client components limited to interactivity and browser APIs.
- Isolate API communication in typed service modules.
- Own domain composition inside feature modules.

### 5.2 Layer map

| Path | Responsibility |
| --- | --- |
| `src/app` | Routing, layouts, metadata, route-level composition. |
| `src/components/ui` | shadcn/ui primitives only. |
| `src/components/layout` | Application shell components. |
| `src/components/shared` | Cross-domain composite components. |
| `src/features/*` | Domain components, hooks, services, and types. |
| `src/hooks` | Cross-domain client hooks. |
| `src/services` | HTTP client and cross-domain service functions. |
| `src/lib` | Environment parsing and framework-agnostic helpers. |
| `src/types` | Shared contracts such as API errors and pagination. |

### 5.3 Data flow

```mermaid
sequenceDiagram
    participant C as Client component
    participant H as Hook
    participant S as Service
    participant A as apiRequest
    participant F as FastAPI
    C->>H: render
    H->>S: getHealth()
    S->>A: GET /api/v1/health
    A->>F: fetch with timeout and request ID
    F-->>A: 200 JSON
    A-->>H: typed HealthResponse
    H-->>C: online state
```

Server components should call services directly when rendering server data.
Client components use hooks and services. Do not fetch inside UI primitives.

### 5.4 Server and client boundaries

- `"use client"` is limited to the health indicator, the auth forms, the
  protected workspace shell, and the catalogue workspaces.
- The landing page is a synchronous server component and remains statically
  prerenderable.
- Catalogue routes under `/app/products`, `/app/warehouses`, and `/app/suppliers`
  resolve the session on the client, then render list, filter, and form states
  inside the shared workspace shell.
- The health call fails soft: an unavailable API renders an offline state rather
  than breaking the page.

### 5.5 UI and charts

- shadcn/ui is configured for Radix with CSS variables in
  `src/app/globals.css`.
- Recharts is installed and reserved for analytics features. Charts must consume
  typed, tenant-scoped read models; they must not query the database directly.

## 6. Backend architecture

### 6.1 Request lifecycle

```mermaid
sequenceDiagram
    participant Client
    participant MW as RequestContextMiddleware
    participant Router as API router
    participant Service
    participant Repo as Repository
    participant DB as PostgreSQL
    Client->>MW: HTTP request
    MW->>MW: validate / generate request ID
    MW->>Router: dispatch
    Router->>Router: validate with Pydantic
    Router->>Service: call use case
    Service->>Repo: persistence intent
    Repo->>DB: async SQLAlchemy query
    DB-->>Repo: rows
    Repo-->>Service: entities
    Service-->>Router: domain result
    Router-->>MW: response schema
    MW->>MW: access log + request ID header
    MW-->>Client: JSON response
```

The health endpoint bypasses the repository and database because liveness must
not depend on external systems.

### 6.2 Layer responsibilities

| Layer | Owns | Must not |
| --- | --- | --- |
| `api/v1` | HTTP shape, status codes, dependencies, Pydantic validation. | Contain SQL or business rules. |
| `core` | Configuration, logging, error handling, tenancy context. | Import domain services. |
| `db` | Engine, session factory, declarative base, naming conventions. | Contain business queries. |
| `models` | SQLAlchemy mappings and shared mixins. | Contain HTTP or validation logic. |
| `schemas` | Request/response contracts. | Access persistence. |
| `services` | Use cases, authorization checks, transaction boundaries. | Build HTTP responses. |
| `repositories` | SQLAlchemy queries, tenant filters, persistence. | Implement business policy. |
| `middleware` | Request correlation, cache control, and cross-cutting HTTP behavior. | Enforce domain authorization. |
| `dependencies` | Reusable FastAPI dependency aliases. | Hold business logic. |
| `utils` | Small, stateless helpers. | Become a miscellaneous dumping ground. |

### 6.3 Domain modules

`app/modules/<domain>/` holds the vertical domains. `auth` and the Phase 2
`products`, `warehouses`, and `suppliers` modules are implemented; inventory,
purchases, orders, and analytics remain reserved. Each domain composes the shared
layers with its own router, schemas, services, repositories, enums, and models
rather than bypassing them.

### 6.4 Transaction policy

- The request-scoped session is created by `get_db_session`.
- A function-scoped unit of work commits after the endpoint returns and before
  the response is sent, and rolls back on exceptions.
- Services and repositories `flush` but never commit.
- Audit events and rate-limit counters use their own short transactions so they
  survive a rolled-back request.
- RLS context is applied with transaction-local settings before tenant-owned
  queries.

### 6.5 Configuration

`app/core/config.py` uses Pydantic Settings with a local `.env` fallback. Settings
are cached per process. Production values must come from the deployment platform
or a secret manager.

### 6.6 Error handling

`AppError` represents expected client-facing failures. Registered handlers return
a consistent envelope for application errors, validation failures, HTTP errors,
and unexpected exceptions. Internal exception details are logged but never
returned to clients.

### 6.7 Observability

- One structured JSON access log per request with duration and status.
- `X-Request-ID` validated, generated when absent, propagated to clients, and
  included in error envelopes.
- Request IDs are stored in a `ContextVar` so service and repository logs can
  correlate without threading the value through every function.
- `/api/v1/health` is a liveness probe and intentionally does not query the
  database.

## 7. Multi-tenancy strategy

### 7.1 Chosen model

Shared database, shared schema, tenant discriminator:

- Every tenant-owned table has a non-null `tenant_id`.
- Queries are tenant-scoped by repositories.
- Tenant context is populated only after trusted authentication and membership
  resolution.
- PostgreSQL Row-Level Security provides defense in depth for tenant-owned
  identity and catalogue data.

### 7.2 Rules

1. Never derive tenant identity from an unverified header.
2. Never accept `tenant_id` from a client request body.
3. Include `tenant_id` in composite indexes and unique constraints.
4. Scope foreign keys so cross-tenant references are impossible where practical.
5. Test every repository and endpoint for cross-tenant access attempts.
6. Use background jobs with explicit, verified tenant context.
7. Treat analytics and exports as tenant-scoped data paths.

### 7.3 Current foundation

- `AuthContext` carries the verified user, active tenant, membership, and CSRF
  token.
- The active tenant is stored on the server-side session and re-validated on
  every request.
- The request unit of work applies `app.tenant_id` and `app.user_id` before
  tenant-owned queries and commits before the response is sent.
- `membership` and `audit_event` have RLS policies.
- The eight Phase 2 tables have forced RLS policies and explicit repository
  tenant filters; required parents use composite foreign keys that include
  `tenant_id`.
- Platform tables needed before tenant context (`app_user`, `tenant`,
  `auth_session`, `account_token`, `invitation`, `auth_rate_limit`) are protected
  by grants, repository shape, and service checks.

## 8. Testing strategy

| Level | Tool | Scope |
| --- | --- | --- |
| Backend unit | Pytest | Settings, context, pure services. |
| Backend integration | Pytest + TestClient + PostgreSQL | Routing, middleware, errors, RLS, cross-tenant isolation. |
| Frontend unit | Vitest + Testing Library | Components, hooks, services, utilities, role gating. |
| End-to-end | Playwright | Browser-critical flows against a running app. |
| CI | GitHub Actions | Lint, types, tests, migrations, build, Compose and images. |

Database-backed integration tests run in CI as the `stockflow_app` runtime role
and are skipped locally when the test database URLs are not configured. The
catalogue suite covers CRUD, tenant-scoped uniqueness, cross-tenant reads, and
viewer write denial.

## 9. Key architectural decisions

| Decision | Rationale |
| --- | --- |
| Monorepo with independent apps | Shared change history while preserving deployability and runtime isolation. |
| Layer-first API with domain modules | Clear cross-cutting boundaries and a predictable home for vertical features. |
| Async SQLAlchemy | Efficient I/O under FastAPI without blocking worker threads. |
| UUID primary keys | Safe distributed identifiers and easier future data movement. |
| Shared-schema tenancy | Cost-efficient SaaS model with RLS-based isolation. |
| Server components by default | Smaller client bundles and safer data access. |
| Environment-only secrets | Prevents credential leakage through source control. |
| Liveness does not check the database | Container startup is not coupled to database availability. |

## 10. Planned extensions

- OIDC/SSO, MFA, and enterprise directory sync.
- Repository-level tenant filters and RLS policies for remaining business domains.
- Background jobs for reservations, purchase receiving, and analytics projections.
- Redis for caching and rate limiting when measurements justify it.
- Object storage for product images and documents.
- Event/outbox pattern for cross-domain consistency.
- OpenTelemetry traces and metrics.
- Read-model tables for dashboards and exports.

Each extension requires an explicit design review and must preserve tenant
isolation, observability, and reversibility.
