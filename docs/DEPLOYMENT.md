# Deployment

## 1. Status

Nothing is deployed. This document defines the local workflow and the target
Google Cloud topology for future phases.

The repository produces two container images:

- `apps/api/Dockerfile` — FastAPI runtime on Python 3.13, non-root.
- `apps/web/Dockerfile` — Next.js standalone output on Node.js 24, non-root.

## 2. Environment model

| Environment | Purpose | Data |
| --- | --- | --- |
| Local | Development and automated tests | Disposable local PostgreSQL |
| Staging | Pre-production verification | Non-production, anonymized or synthetic data |
| Production | Customer traffic | Live tenant data, restricted access |

Configuration is environment-specific. The same images are promoted; only
configuration and secrets change.

Never reuse production credentials or data in staging.

## 3. Local Docker Compose

### 3.1 Prepare

```bash
cp .env.example .env
```

Replace `POSTGRES_PASSWORD`, `POSTGRES_APP_PASSWORD`, and any other
placeholders. Compose fails fast when either database password is missing. The
PostgreSQL init scripts create the `stockflow_app` runtime role; the owner role
applies migrations. Init scripts run only on a fresh database volume. If the
volume predates Phase 1, create the role manually or recreate the volume
(destructive, local data only).

### 3.2 Start

```bash
docker compose up --build
```

Services:

| Service | Container | Port |
| --- | --- | --- |
| PostgreSQL 17 | `stockflow-postgres` | 5432 |
| FastAPI | `stockflow-api` | 8000 |
| Next.js (development target) | `stockflow-web` | 3000 |

The API waits for PostgreSQL to become healthy. Web waits for the API health
check. The web development target bind-mounts source and keeps a named
`node_modules` volume.

### 3.3 Migrations

```bash
docker compose run --rm api alembic upgrade head
```

Migrations connect with `DATABASE_MIGRATION_URL` (owner role). The API itself
connects with `DATABASE_URL` (`stockflow_app`), which cannot bypass RLS. Applying
migrations as the runtime role is unsupported.

### 3.4 Validate configuration

```bash
docker compose config
```

### 3.5 Stop

```bash
docker compose down
# Add --volumes only when you intentionally want to delete local data.
```

## 4. Host-based development

```bash
npm ci
python3 -m venv apps/api/.venv
apps/api/.venv/bin/pip install -e "apps/api[dev]"

cp apps/api/.env.example apps/api/.env
cp apps/web/.env.example apps/web/.env.local
```

Run the API and web app in separate terminals:

```bash
make dev-api
make dev-web
```

The API health endpoint does not require PostgreSQL. Registration, login,
sessions, and tenant endpoints require a migrated database and the runtime role.

## 5. Production image builds

### API

```bash
docker build --tag stockflow-api:local apps/api
docker run --rm --env-file .env --publish 8000:8000 stockflow-api:local
```

### Web

`NEXT_PUBLIC_API_URL` is embedded at build time. Build once per environment:

```bash
docker build \
  --tag stockflow-web:local \
  --build-arg NEXT_PUBLIC_API_URL=https://api.example.com \
  --file apps/web/Dockerfile \
  --target runner \
  .
```

Run the standalone server:

```bash
docker run --rm --publish 3000:3000 stockflow-web:local
```

Do not change `NEXT_PUBLIC_API_URL` at runtime and expect the browser bundle to
update; rebuild the image.

## 6. Target Google Cloud architecture

```mermaid
flowchart LR
    U[Users] --> LB[Global HTTPS Load Balancer]
    LB --> CDN[Cloud CDN / Cloud Storage]
    LB --> WEB[Cloud Run - web]
    LB --> API[Cloud Run - api]
    API --> SQL[(Cloud SQL PostgreSQL)]
    API --> SM[Secret Manager]
    WEB --> SM
    API --> LOG[Cloud Logging]
    API --> MON[Cloud Monitoring]
    CI[GitHub Actions] -->|Workload Identity Federation| AR[Artifact Registry]
    AR --> WEB
    AR --> API
    SQL --> BK[Automated backups / PITR]
```

### Recommended services

| Concern | Service |
| --- | --- |
| Web and API runtime | Cloud Run |
| PostgreSQL | Cloud SQL for PostgreSQL, private IP |
| Container registry | Artifact Registry |
| Secrets | Secret Manager |
| Ingress and TLS | Global external Application Load Balancer |
| Static assets | Cloud CDN with Cloud Storage |
| Network | Serverless VPC Access connector |
| Observability | Cloud Logging, Monitoring, Error Reporting, Trace |
| CI identity | Workload Identity Federation |
| Migrations | Cloud Run job using a dedicated migration identity |

### Networking

- Cloud SQL has no public IP; Cloud Run reaches it through the VPC connector.
- The API service account has `cloudsql.client` and read access only to the
  secrets it needs.
- The web service does not connect to the database.
- Restrict egress where practical and use private service controls as the
  platform matures.

## 7. CI/CD pipeline

Current CI (`.github/workflows/ci.yml`) performs:

1. Frontend lint, type check, unit tests, production build, and Playwright.
2. Backend lint, format check, type check, PostgreSQL-backed migrations, and
   Pytest including RLS integration tests as the runtime role.
3. Compose validation and production image builds.

Planned delivery flow:

1. Pull request: all checks plus preview review.
2. Merge to `main`: build immutable images tagged with the commit SHA.
3. Push to Artifact Registry with vulnerability scanning.
4. Apply migrations as a controlled job.
5. Deploy the API revision, verify readiness, then deploy the web revision.
6. Run smoke tests against the deployed health endpoint and landing page.
7. Roll back automatically or manually if smoke tests fail.

GitHub Actions authenticates to Google Cloud through Workload Identity
Federation. Long-lived service-account JSON keys are prohibited.

## 8. Configuration and secrets in production

Use Secret Manager references for:

- `DATABASE_URL` (runtime role)
- `DATABASE_MIGRATION_URL` (migration owner, injected only into the migration job)
- Future `SECRET_KEY`
- Any third-party API credentials

Runtime settings such as `ENVIRONMENT=production`, `LOG_LEVEL=INFO`,
`APP_PUBLIC_URL=https://app.example.com`, and
`CORS_ORIGINS=https://app.example.com` are non-secret configuration.

Production requirements:

- `DOCUMENTS_ENABLED=false` unless access is explicitly controlled.
- TLS only, `COOKIE_SECURE=true`, `SESSION_COOKIE_NAME=__Host-stockflow_session`,
  and an HTTPS `APP_PUBLIC_URL`. Startup fails otherwise.
- Explicit CORS origins; no wildcards with credentials.
- A reviewed email provider; the default console transport is development-only.
  No production transport is implemented yet, so deployment must add one first.
- Least-privilege Cloud Run service accounts.
- Separate database roles for migrations and runtime.
- Structured logs exported to Cloud Logging.
- Alerts for 5xx rate, latency, database saturation, and failed migrations.

## 9. Database releases

- Alembic is the only schema change mechanism.
- Migrations are reviewed, deterministic, and committed.
- Run migrations before deploying application code that requires them.
- Use expand/contract for zero-downtime changes:
  1. Add nullable columns or new tables.
  2. Backfill in batches.
  3. Deploy code that reads both shapes.
  4. Add constraints and remove old paths later.
- Never run migrations from multiple replicas at application startup.
- Verify a restore from a recent backup before high-risk changes.

## 10. Health, scaling, and availability

Current probes:

- API liveness: `GET /api/v1/health` (no database dependency).
- Container health checks are defined in both Dockerfiles.
- Compose uses PostgreSQL `pg_isready` and API health gating.

Before production, add:

- A readiness probe that verifies database connectivity and required migrations.
- A startup probe or sufficient startup grace for Cloud Run.
- Horizontal scaling limits per service.
- Cloud SQL connection limits sized for Cloud Run concurrency.
- Database pooling strategy (for example PgBouncer or managed pooling) if needed.
- Graceful shutdown and request draining verification.
- Multi-zone Cloud SQL availability and tested failover.

## 11. Backups and disaster recovery

- Enable Cloud SQL automated backups and point-in-time recovery.
- Define RPO and RTO with the product owner.
- Test restore into an isolated project or environment.
- Back up configuration and secret metadata references, not secret values.
- Document tenant-level export and deletion for offboarding.
- Retain migration history with each release record.

## 12. Rollback

- Deploy immutable image digests.
- Keep the previous Cloud Run revision available for instant traffic rollback.
- Prefer backward-compatible schema changes so application rollback is safe.
- Do not roll back a migration blindly; use a forward fix or a reviewed down
  migration when data loss is acceptable and understood.
- Record the incident, affected request IDs, and remediation.

## 13. Cost and operational notes

- Cloud Run scales to zero but cold starts affect latency; set minimum instances
  for the API once traffic requires it.
- Cloud SQL is a fixed cost; right-size before production.
- Analytics queries should not run against the transactional database at scale.
- Add budget alerts and environment labels to all resources before launch.

## 14. Deployment checklist

- [ ] Approved security review.
- [ ] Authentication, authorization, and tenant RLS verified.
- [ ] Secrets stored in Secret Manager.
- [ ] Private Cloud SQL with backups and PITR.
- [ ] Migration job tested against a production-like snapshot.
- [ ] CORS, TLS, CSP, HSTS, and rate limits configured.
- [ ] Health, readiness, logging, and alerts verified.
- [ ] Load test completed at expected concurrency.
- [ ] Rollback and restore rehearsed.
- [ ] On-call ownership and escalation documented.
