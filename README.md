# StockFlow

**Multi-tenant inventory and order management SaaS — identity and catalogue foundation.**

StockFlow is organized as a production-oriented monorepo with an independently
deployable Next.js frontend, a FastAPI backend, PostgreSQL, Docker-based local
development, and automated quality gates.

> **Current phase:** Phase 2 catalogue and warehousing is implemented in code.
> Browser authentication, workspaces, invitations, roles, server-side sessions,
> audit events, products, variants, categories, units, warehouses, storage
> locations, suppliers, and supplier contacts are available. Real-database
> migration/RLS validation and deployment remain outstanding; do not expose this
> build to production traffic.

## Technology stack

| Layer      | Technology                                                        |
| ---------- | ----------------------------------------------------------------- |
| Frontend   | Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS 4     |
| UI         | shadcn/ui (Radix), Lucide icons, Recharts                         |
| Backend    | Python 3.13, FastAPI, Pydantic 2, SQLAlchemy 2 (async)           |
| Database   | PostgreSQL 17, Alembic, row-level security                        |
| DevOps     | Docker, Docker Compose, GitHub Actions, Google Cloud-ready design |
| Testing    | Pytest, Vitest, Testing Library, Playwright                       |

## Phase 1 capabilities

- Email and password registration with Argon2id password hashing.
- Opaque, server-side sessions delivered through `HttpOnly` cookies.
- Double-submit CSRF protection with an `Origin` allowlist.
- Self-serve workspace creation or email invitations.
- Five tenant roles with a static permission matrix.
- Active workspace selected server-side and re-validated on every request.
- Email verification and password reset tokens.
- Append-only audit events for security-sensitive actions.
- Database-backed rate limits for credential endpoints.
- Row-level security for membership and audit data.

The design and threat model are documented in
[Phase 1 Identity Design](docs/PHASE1_IDENTITY_DESIGN.md).

## Phase 2 capabilities

- Products with variants, SKU/barcode uniqueness per tenant, pricing, and cost.
- Categories with per-tenant slugs and units of measure.
- Warehouses with per-tenant codes, default selection, and storage locations.
- Supplier directory with contacts and one primary contact per supplier.
- Tenant-scoped CRUD APIs with filtering, sorting, and offset pagination.
- Workspace pages for products, warehouses, and suppliers, with empty/error
  states and role-gated write actions.
- Forced RLS and composite tenant-aware foreign keys on all eight catalogue,
  warehouse, and supplier tables.
- Database-backed catalogue tests for CRUD, uniqueness, and cross-tenant access.

The design is documented in [Phase 2 Catalog Design](docs/PHASE2_CATALOG_DESIGN.md).

## Repository structure

```text
StockFlow/
├── apps/
│   ├── api/                  # FastAPI application
│   └── web/                  # Next.js application
├── docs/                     # Architecture and operating documentation
├── infra/postgres/init/      # Extensions and runtime-role bootstrap
├── .github/workflows/        # CI pipeline
├── docker-compose.yml        # Local full-stack environment
├── Makefile                  # Common development commands
└── package.json              # npm workspace root
```

See [System Architecture](docs/SYSTEM_ARCHITECTURE.md) for the complete design.

## Prerequisites

- Node.js **24.15+** and npm 10+
- Python **3.13** (3.12+ supported by the API package)
- PostgreSQL 17, either through Docker Compose or locally
- Docker Desktop or Docker Engine with Compose v2 (recommended)

## Quick start

### 1. Configure environment

```bash
cp .env.example .env
cp apps/api/.env.example apps/api/.env
cp apps/web/.env.example apps/web/.env.local
```

Replace every placeholder. The API uses two database roles:

- the **owner** role applies migrations (`POSTGRES_USER` / `DATABASE_MIGRATION_URL`);
- `stockflow_app` is the least-privilege **runtime** role (`DATABASE_URL`).

They must use different passwords. These files are git-ignored and must never be
committed.

### 2. Install dependencies

```bash
make install
# or
npm ci
python3 -m venv apps/api/.venv
apps/api/.venv/bin/pip install -e "apps/api[dev]"
```

### 3. Start PostgreSQL and apply migrations

With Compose:

```bash
docker compose up -d postgres
docker compose run --rm api alembic upgrade head
```

Or against a local PostgreSQL instance that already has the `stockflow_app` role
and the extensions from `infra/postgres/init`:

```bash
make migrate
```

The init scripts run only when Compose creates a fresh `postgres_data` volume.
If you reuse a volume from before Phase 1, `stockflow_app` will not exist; create
the role with `infra/postgres/init/02-app-role.sh` or recreate the volume
(destructive, local data only).

### 4. Run the applications

Terminal 1 — frontend:

```bash
make dev-web
# http://localhost:3000
```

Terminal 2 — backend:

```bash
make dev-api
# http://localhost:8000
# http://localhost:8000/docs
```

The health endpoint does not touch the database. Registration, login, session,
workspace, and catalogue endpoints need PostgreSQL and the applied migrations.

### 5. Run the full Docker stack

```bash
docker compose up --build
```

| Service  | URL                            |
| -------- | ------------------------------ |
| Web      | http://localhost:3000          |
| API      | http://localhost:8000          |
| API docs | http://localhost:8000/docs     |
| Postgres | localhost:5432                 |

Development email is written to the API console (`EMAIL_PROVIDER=console`).
Verification, reset, and invitation links point to `APP_PUBLIC_URL`.

## Common commands

| Command              | Purpose                                      |
| -------------------- | -------------------------------------------- |
| `make help`          | List all commands                            |
| `make install`       | Install frontend and backend dependencies    |
| `make dev-web`       | Start Next.js in development mode            |
| `make dev-api`       | Start FastAPI with reload                    |
| `make lint`          | ESLint + Ruff lint and format checks         |
| `make typecheck`     | TypeScript + mypy                            |
| `make test`          | Vitest and Pytest                            |
| `make test-e2e`      | Playwright against the web app               |
| `make migrate`       | Apply migrations using the host environment  |
| `make migrate-docker`| Apply migrations inside Compose              |
| `make migration m="message"` | Create an autogenerated migration    |
| `make docker-config` | Validate the Compose file                    |
| `make docker-up`     | Start the Compose stack                      |

## Configuration

Configuration is environment-driven; no credentials are committed.

- Root `.env.example` — Compose orchestration values.
- `apps/api/.env.example` — API runtime, database roles, and identity settings.
- `apps/web/.env.example` — public browser configuration.

`NEXT_PUBLIC_` variables are embedded in the frontend at build time. Never place
a secret in a `NEXT_PUBLIC_` variable.

Production and staging refuse to start unless cookies are secure, the session
cookie uses the `__Host-` prefix, and `APP_PUBLIC_URL` uses HTTPS.

## Database tests

Unit tests run without PostgreSQL. RLS and catalogue integration tests run when
both URLs are set:

```bash
export TEST_DATABASE_URL=postgresql+asyncpg://stockflow_app:...@localhost:5432/stockflow
export TEST_OWNER_DATABASE_URL=postgresql+asyncpg://stockflow:...@localhost:5432/stockflow
make test-api
```

The application connection in `DATABASE_URL` must use the runtime role, not the
owner; the test suite asserts that the connected role cannot bypass RLS.

## Documentation

- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Database Design](docs/DATABASE_DESIGN.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Security](docs/SECURITY.md)
- [Deployment](docs/DEPLOYMENT.md)
- [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md)
- [Phase 1 Identity Design](docs/PHASE1_IDENTITY_DESIGN.md)
- [Phase 2 Catalog Design](docs/PHASE2_CATALOG_DESIGN.md)

## Engineering principles

- Clean Architecture with clear API, service, repository, and persistence boundaries.
- SOLID and DRY, with shared infrastructure and domain-owned behavior.
- Feature-first frontend modules and a layer-first backend with vertical domain modules.
- Shared-schema multi-tenancy with a mandatory tenant discriminator and RLS.
- Explicit, environment-based configuration and least-privilege defaults.
- Tests at unit, integration, and end-to-end levels.
- Deployment and later business domains remain out of scope for the current phase.

## License

Proprietary. All rights reserved.
