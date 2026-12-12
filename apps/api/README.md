# StockFlow API

FastAPI backend for StockFlow with Phase 1 identity and tenancy endpoints.

- Health: `/api/v1/health`
- Auth: `/api/v1/auth/*` (registration, login, sessions, passwords, invitations)
- Tenants: `/api/v1/tenants/{tenant_id}/*` (members, roles, audit, settings)

Run locally:

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --reload
```

`DATABASE_URL` must use the least-privilege `stockflow_app` role.
`DATABASE_MIGRATION_URL` uses the owner role. See the repository root `README.md`
and `docs/PHASE1_IDENTITY_DESIGN.md` for the full workflow.
