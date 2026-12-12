# Security

## 1. Current security posture

This phase establishes secure defaults, not a complete security program.

| Control | Status |
| --- | --- |
| Secrets excluded from source control | Implemented via `.gitignore` and environment-only configuration. |
| Environment separation | Implemented through `ENVIRONMENT` and deployment-specific config. |
| Request correlation | Implemented with validated `X-Request-ID`. |
| Consistent, non-leaky error responses | Implemented. |
| CORS allowlist | Implemented through `CORS_ORIGINS`. |
| Frontend security headers | Implemented for content type, framing, referrer, and permissions. |
| Non-root containers | Implemented in both images. |
| Dependency and container CI checks | Quality gates implemented; vulnerability scanning is planned. |
| Authentication | Implemented: Argon2id, opaque server-side sessions, secure cookies. |
| Authorization and tenant resolution | Implemented in the service layer with a static permission matrix. |
| CSRF protection | Implemented with double-submit tokens and `Origin` validation. |
| Rate limiting | Implemented with PostgreSQL fixed-window counters. |
| Database RLS enforcement | Implemented for membership, audit, and all eight Phase 2 tenant tables; platform tables are grant-scoped. |
| Catalogue authorization | Implemented with `product:*`, `warehouse:*`, and `supplier:*` permissions enforced in services. |
| Production encryption and key management | Planned for deployment. |

Do not expose this phase to untrusted production traffic until a real-database
security review and deployment review are complete.

## 2. Security principles

1. **Least privilege** for users, services, database roles, and CI identities.
2. **Defense in depth**: application tenant scoping plus database RLS.
3. **No secrets in code, images, logs, or public environment variables.**
4. **Fail closed** when tenant or authorization context is missing.
5. **Validate at the boundary**, then enforce domain rules in services.
6. **Do not trust client input**, including tenant identifiers and request IDs.
7. **Log enough to investigate, never enough to leak credentials or PII.**
8. **Every security-sensitive change requires tests and review.**

## 3. Secrets and configuration

### Rules

- Commit only `.env.example` files with placeholders.
- Store real values in a local `.env` or the platform secret manager.
- Never use a `NEXT_PUBLIC_` variable for a secret; those values are embedded in
  browser bundles.
- Generate secrets with a cryptographically secure random source:

  ```bash
  python -c "import secrets; print(secrets.token_urlsafe(48))"
  ```

- Rotate credentials after suspected exposure and remove them from history.
- Use different credentials for local, staging, and production.
- Do not log configuration objects containing secrets.

### Repository protection

- Root and per-app `.env` files are git-ignored.
- Service-account JSON files, private keys, and `.gcloud` are ignored.
- Docker build contexts exclude environment files.
- Browser sessions use opaque, hashed tokens; `SECRET_KEY` is reserved for future
  signing use and is not required by Phase 1.

## 4. Authentication and authorization

### Implemented model

- First-party email/password identity with Argon2id (64 MiB, 3 iterations,
  parallelism 1 by default) and per-password random salts.
- Opaque 256-bit session tokens; only SHA-256 hashes are stored.
- `HttpOnly`, `SameSite=Lax` session cookies; `Secure` and the `__Host-` prefix
  are required in staging and production.
- Idle expiry defaults to 12 hours and absolute expiry to 7 days.
- A readable CSRF cookie plus an `X-CSRF-Token` header protects state-changing
  requests. `Origin` is checked against the configured allowlist.
- Login, reset, and invitation requests are rate limited with PostgreSQL-backed
  fixed windows shared by all API instances.
- Email verification and password reset use hashed, single-use, expiring tokens.
- Password changes and resets revoke other active sessions.
- Login failures use timing equalization to reduce account enumeration.
- Registration can be disabled with `REGISTRATION_MODE=invite_only`.

### Authorization model

- Roles are assigned through tenant memberships, not global user flags.
- Five fixed roles — owner, admin, manager, operator, viewer — map to a static
  permission matrix.
- Permissions are checked in services, not only in UI or route guards.
- The active tenant is stored on the session and re-validated on every request.
- Tenant path parameters must match the session's active tenant.
- Owner transfer is explicit; owners cannot be demoted or removed directly.
- Unit tests cover the permission matrix; database-backed cross-tenant tests
  are part of the Phase 1 and Phase 2 verification gates.
- Catalogue writes are limited to owner, admin, and manager; operators and
  viewers retain read access.

### Deferred

- MFA, SSO/OIDC, SCIM, breach-list password checks, device management, and
  administrative session dashboards.

## 5. Multi-tenant isolation

The shared-schema strategy requires strict discipline:

- Every tenant-owned row has `tenant_id NOT NULL`.
- Tenant identity comes from verified membership, never a raw header or body.
- Repositories require tenant scope; no unscoped query helpers.
- Composite indexes and unique constraints include `tenant_id`.
- Required Phase 2 parents use composite foreign keys containing `tenant_id`, so
  a row cannot reference a parent owned by another tenant.
- Optional category and unit references are validated by services before write.
- PostgreSQL RLS uses transaction-local `app.tenant_id` and `app.user_id`
  settings.
- The runtime database role (`stockflow_app`) does not own tables and cannot
  bypass RLS.
- Migrations use a separate owner role (`DATABASE_MIGRATION_URL`).
- Cross-tenant access tests are mandatory for each domain.
- Analytics, exports, background jobs, and support tooling are in scope.

Platform exception: `app_user`, `tenant`, `auth_session`, `account_token`,
`invitation`, and `auth_rate_limit` are not RLS-protected because login, session
lookup, and invitation acceptance run before tenant context exists. Access is
limited by database grants and repository query shape. `invitation` lookups by
token use a high-entropy hash; every other invitation query filters `tenant_id`.

An isolation defect is a critical severity incident.

## 6. Application security

### Input and output

- Pydantic validates request shape and primitive constraints.
- Service-layer validation enforces domain invariants.
- SQLAlchemy parameterizes queries; never concatenate SQL.
- Error responses expose only safe messages and request IDs.
- Do not return stack traces, SQL, or internal hostnames.
- Encode output; React escapes by default, but dangerous HTML injection is
  prohibited without review.

### HTTP

- CORS uses an explicit allowlist.
- Credentialed CORS is disabled when a wildcard is configured.
- Request IDs are length- and character-validated.
- The API should run behind TLS in every non-local environment.
- Add HSTS and a Content Security Policy before production.
- Enforce request body limits at the proxy and application layers.
- Credential endpoints use database-backed rate limits; general API rate
  limiting is planned.

### Frontend

- `X-Content-Type-Options: nosniff`.
- `X-Frame-Options: DENY`.
- `Referrer-Policy: strict-origin-when-cross-origin`.
- `Permissions-Policy` disables camera, microphone, and geolocation.
- `poweredByHeader` is disabled.
- A stricter CSP must be designed and tested with Next.js before production.

## 7. Data protection

- Use TLS for all network paths.
- Encrypt PostgreSQL storage and backups at rest.
- Treat names, emails, addresses, supplier terms, and order data as confidential.
- Do not place PII in URLs or access logs.
- Define retention and deletion policies before onboarding tenants.
- Provide tenant data export and deletion for offboarding.
- Backups inherit tenant isolation obligations.
- Analytics and support tooling must not become an isolation bypass.

## 8. Logging and monitoring

Current logs are structured JSON with request ID, method, path, status, and
duration. Future logging must:

- Never log credentials, tokens, cookies, full request bodies, or payment data.
- Redact sensitive fields centrally.
- Correlate errors with request IDs and traces.
- Alert on authentication failures, authorization denials, cross-tenant
  indicators, migration failures, and error-rate spikes.
- Retain security logs according to policy and restrict access.

## 9. Dependencies and supply chain

- Lockfile-based npm installs in CI (`npm ci`).
- Python dependency ranges are constrained; a lock or constraints workflow will
  be added for reproducible production builds.
- Dependabot monitors npm, pip, GitHub Actions, and Docker images.
- CI builds both production images to catch broken dependency resolution.
- Planned: license checks, SAST, secret scanning, image scanning, and SBOM
  generation.
- Review new dependencies for maintenance, transitive weight, and necessity.

## 10. Infrastructure and deployment

- Containers run as non-root users.
- `.dockerignore` excludes secrets, virtual environments, and test artifacts.
- Use managed PostgreSQL with private networking and automated backups.
- Use Secret Manager or an equivalent for database credentials and keys.
- Use Workload Identity Federation for CI-to-GCP authentication, not long-lived
  service-account keys.
- Separate runtime and migration database roles.
- Restrict egress and ingress with VPC controls and a load balancer.
- Enable audit logging, uptime checks, and alerting.
- Keep staging isolated from production data.

## 11. Incident response

1. Contain the impact: revoke credentials, disable affected sessions or
   deployments, and isolate the tenant if necessary.
2. Preserve evidence: logs, request IDs, database audit records, and deploy
   history.
3. Assess scope, including cross-tenant exposure.
4. Notify according to contractual and legal obligations.
5. Remediate root cause and add regression tests.
6. Conduct a blameless review and document follow-up actions.

## 12. Reporting vulnerabilities

Do not open a public issue for a suspected vulnerability. Report it privately to
the repository owner with:

- Affected component and version.
- Reproduction steps or proof of concept.
- Potential impact, especially tenant isolation impact.
- Suggested remediation, if known.

## 13. Pre-production security gate

Before any production deployment:

- Authentication and authorization are implemented and tested.
- Tenant RLS is enabled and verified with cross-tenant tests.
- Rate limiting, CSP, HSTS, and request size limits are enforced.
- Dependency, secret, and image scans pass without unresolved critical findings.
- Backups and restore procedures are tested.
- Logging redaction and alerting are verified.
- A security review of the release is completed.
