# Development Roadmap

## 1. Delivery approach

StockFlow will be built in reviewable phases. Each phase has an explicit scope,
exit criteria, and security gate. No phase starts until the previous phase is
approved and its tests pass.

Business features arrive phase by phase. Phase 1 identity and tenancy and Phase 2
catalogue, warehousing, and suppliers are implemented in code; database-level
verification of the newest migration remains part of the Phase 2 gate.

## 2. Guiding constraints

- Multi-tenancy and authorization are designed before domain data is exposed.
- Every tenant-owned data path is tested for cross-tenant access.
- Schema changes are Alembic migrations, never manual production DDL.
- APIs are documented through OpenAPI and the API documentation.
- Quality gates: lint, format, type check, unit/integration tests, build, and
  container validation.
- New dependencies require justification.
- No production launch until the security pre-production gate is met.

## 3. Phase 0 — Foundation (complete)

### Scope

- Monorepo structure and workspace tooling.
- Next.js app shell, Tailwind, shadcn/ui, Recharts, typed HTTP client.
- FastAPI app factory, configuration, logging, error envelope, health endpoint.
- PostgreSQL, async SQLAlchemy, Alembic baseline, model mixins.
- Docker Compose, Dockerfiles, environment examples.
- CI, testing foundations, and documentation.

### Exit criteria

- Frontend lint, type check, unit tests, and production build pass.
- Backend lint, format, type check, and tests pass.
- Both development servers start.
- Compose configuration is valid.
- Documentation reflects the actual repository.

### Explicit non-goals

Authentication, tenant CRUD, business models, business endpoints, dashboards,
deployment, and production data.

## 4. Phase 1 — Identity and tenant foundation (implemented; verification pending)

### Scope

- Authentication provider decision and threat model.
- `tenant`, `app_user`, `membership`, `invitation`, and permission storage.
- Registration, sign-in, sign-out, server-side sessions, and revocation.
- Tenant switching with server-verified membership.
- Tenant context resolution dependency and request unit of work.
- PostgreSQL RLS policies for tenant-owned identity data.
- Audit events for security-sensitive actions.
- Rate limiting for authentication endpoints.
- First tenant-scoped authorization matrix and tests.
- Login, registration, invitation, verification, and reset web screens.
- Protected authenticated workspace shell.

### Exit criteria

- Unauthenticated, wrong-tenant, and insufficient-role tests pass.
- No endpoint trusts `X-Tenant-ID` without a verified membership.
- RLS is enabled and tested with a runtime database role.
- Secret management is documented and validated outside local development.
- Session and token lifetimes, rotation, and revocation are documented.

## 5. Phase 2 — Catalog and warehousing (implemented; verification pending)

### Scope

- Products, variants, categories, units of measure.
- Warehouses and storage locations.
- Supplier directory.
- CRUD APIs with tenant-scoped repositories and permission checks.
- Frontend feature modules for products, warehouses, and suppliers.
- List filtering, sorting, pagination, and empty/error states.
- Recharts introduced only for meaningful catalog or utilization summaries.

### Delivered

- Migration `0004` creates the eight tenant-owned tables, composite foreign
  keys, partial unique indexes, RLS policies, and runtime grants.
- `/api/v1/tenants/{tenant_id}/...` routes for units, categories, products,
  variants, warehouses, locations, suppliers, and contacts.
- Service enforcement of tenant-scoped uniqueness, default-selection rules, and
  archive/deactivate lifecycle rules.
- Workspace pages at `/app/products`, `/app/warehouses`, and `/app/suppliers`
  with search, status filters, sorting, empty states, and role-gated write
  actions.
- Schema, service-layer URL, and role-gating tests; database-backed catalogue
  and cross-tenant tests run when PostgreSQL URLs are configured.
- The design is recorded in [Phase 2 Catalog Design](PHASE2_CATALOG_DESIGN.md).

No Recharts summary shipped in this phase because no catalogue metric was
meaningful enough to chart; dashboards remain a Phase 6 concern.

### Exit criteria

- Tenant-scoped uniqueness (SKU, warehouse code, supplier code) verified.
- All list/read/write endpoints pass cross-tenant tests.
- Migration up/down verified on a production-like database.
- API and UI documentation updated.

### Verification outstanding

- Run `alembic upgrade head` and `alembic downgrade 0003` against PostgreSQL 17
  with the owner role, then upgrade again.
- Run the catalogue integration suite with `TEST_DATABASE_URL` and
  `TEST_OWNER_DATABASE_URL` so the RLS-backed flows execute in CI.
- Confirm the container build job after the new module imports and pages.

## 6. Phase 3 — Inventory ledger

### Scope

- Inventory levels and append-only stock movements.
- Receipts, issues, adjustments, transfers, and reservations.
- Concurrency control for reservations and adjustments.
- Negative-stock policy per tenant.
- Movement history and audit trail.
- Inventory UI with server-validated filters.
- Integration tests under concurrent updates.

### Exit criteria

- Inventory projections reconcile with movement history.
- Reservation expiry and release are idempotent.
- No mutation rewrites historical movements.
- Concurrency tests demonstrate no lost updates.
- Cross-tenant isolation verified for every query path.

## 7. Phase 4 — Purchasing

### Scope

- Purchase orders, lines, approvals, and receiving.
- Supplier terms and lead times.
- Partial and over/under receipt policies.
- Receiving creates inventory movements atomically.
- Purchase UI and status workflows.
- Idempotency for receiving and retried writes.

### Exit criteria

- Receiving cannot double-count stock under retries.
- Order state transitions are validated and audited.
- Financial snapshots and currency handling are tested.
- Tenant isolation and permission tests pass.

## 8. Phase 5 — Sales orders and fulfillment

### Scope

- Sales orders, lines, pricing snapshots, and statuses.
- Reservations, fulfillment, cancellation, and returns.
- Backorder and partial fulfillment policies.
- Customer-facing status history.
- Orders UI and operational dashboards.
- Idempotent write operations.

### Exit criteria

- Reservation, fulfillment, and return flows preserve ledger integrity.
- Retries and concurrent transitions cannot duplicate effects.
- Every state transition is authorized and audited.
- End-to-end Playwright coverage for the primary order flow.

## 9. Phase 6 — Analytics and reporting

### Scope

- Tenant-scoped read models and daily summaries.
- Inventory valuation, stock aging, reorder signals.
- Purchasing and sales performance.
- Export jobs with tenant-safe access.
- Recharts dashboards and accessible data tables.
- Caching only where measurements justify it.

### Exit criteria

- Projections are rebuildable from source records.
- Dashboard queries do not degrade transactional performance.
- Exports enforce tenant scope and rate limits.
- Metric definitions are documented and tested.

## 10. Phase 7 — Production readiness

### Scope

- Readiness checks including database and migration state.
- Observability: traces, metrics, alerts, and dashboards.
- Backup/restore and disaster recovery rehearsal.
- Load and soak testing.
- CSP, HSTS, rate limiting, and request size limits.
- Dependency, secret, SAST, and image scanning.
- Google Cloud deployment pipeline with Workload Identity Federation.
- Runbooks, incident response, and on-call ownership.

### Exit criteria

- Security pre-production gate in `docs/SECURITY.md` is satisfied.
- Restore and rollback are rehearsed.
- Load tests meet agreed latency and error budgets.
- On-call and escalation are documented.
- Deployment checklist is complete.

## 11. Cross-phase definition of done

A feature is done only when:

- [ ] Domain behavior and edge cases are documented.
- [ ] Service and repository boundaries are respected.
- [ ] Tenant isolation and authorization tests pass.
- [ ] Unit and integration tests cover success and failure paths.
- [ ] API contracts and OpenAPI are updated.
- [ ] Frontend loading, empty, error, and permission states exist.
- [ ] Accessibility basics are verified.
- [ ] Migrations are reversible or have a documented forward-fix plan.
- [ ] Logs contain request IDs and no sensitive data.
- [ ] CI is green.
- [ ] Documentation and runbooks are updated.

## 12. Risks and dependencies

| Risk | Mitigation |
| --- | --- |
| Tenant isolation defect | RLS, repository scoping, mandatory cross-tenant tests. |
| Inventory drift | Append-only ledger, reconciliation jobs, concurrency tests. |
| Scope growth in early phases | Enforce phase exit criteria and explicit non-goals. |
| Auth provider lock-in | Keep identity behind a service boundary and testable interface. |
| Analytics performance | Read models, delayed projections, query budgets. |
| Migration downtime | Expand/contract migrations and staged rollouts. |
| Secret leakage | Secret Manager, CI scanning, environment-only configuration. |
| Cloud cost surprises | Budget alerts, right-sizing, and measured scaling. |

## 13. Immediate next step

Phase 2 is implemented; approval is required after the verifications below.

1. Run `alembic upgrade head`, `alembic downgrade 0003`, and `alembic upgrade
   head` against PostgreSQL 17.
2. Run the backend RLS and catalogue integration suites with the
   least-privilege runtime role, and confirm the CI database and container jobs
   are green.
3. Review the Phase 2 catalogue design against the delivered routes, constraints,
   and lifecycle rules.
4. Approve Phase 2 before inventory-ledger work begins.
