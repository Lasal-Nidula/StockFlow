# StockFlow API

FastAPI backend for StockFlow with Phase 1 identity and Phase 2 catalogue
endpoints.

- Health: `/api/v1/health`
- Auth: `/api/v1/auth/*` (registration, login, sessions, passwords, invitations)
- Tenants: `/api/v1/tenants/{tenant_id}/*` (members, roles, audit, settings)
- Catalogue: `/api/v1/tenants/{tenant_id}/*` (units, categories, products,
  variants, warehouses, locations, suppliers, contacts)

Run locally:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

`DATABASE_URL` must use the least-privilege `stockflow_app` role.
`DATABASE_MIGRATION_URL` uses the owner role. See the repository root `README.md`,
`docs/PHASE1_IDENTITY_DESIGN.md`, and `docs/PHASE2_CATALOG_DESIGN.md` for the full
workflow.
