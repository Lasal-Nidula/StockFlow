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
| Authentication | **Not implemented.** |
| Authorization and tenant resolution | **Not implemented.** |
| Rate limiting | **Not implemented.** |
| Database RLS enforcement | Designed; **not implemented**. |
| Production encryption and key management | Planned for deployment. |

Do not expose this phase to untrusted production traffic.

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
- `SECRET_KEY` is optional only because authentication is not implemented; the
  authentication phase must fail fast if it is missing outside development.

## 4. Authentication and authorization plan

Authentication is not implemented. When it is:

- Prefer an established OIDC provider or a reviewed session architecture.
- Hash passwords with Argon2id if password authentication is offered.
- Use short-lived access tokens and rotating refresh tokens.
- Store browser refresh tokens in `HttpOnly`, `Secure`, `SameSite` cookies.
- Never store tokens in `localStorage`.
- Enforce MFA for administrative roles.
- Resolve tenant membership from the server-side identity context after login.
- Require an explicit membership and role check for every tenant-scoped action.
- Support immediate session revocation and audit administrative actions.
- Apply CSRF protection for cookie-authenticated state-changing requests.

### Authorization model

- Roles are assigned through tenant memberships, not global user flags.
- Permissions are checked in services, not only in UI or route guards.
- Every endpoint documents its required membership and permission.
- Tests cover unauthenticated, wrong-tenant, insufficient-role, and valid cases.

## 5. Multi-tenant isolation

The shared-schema strategy requires strict discipline:

- Every tenant-owned row has `tenant_id NOT NULL`.
- Tenant identity comes from verified membership, never a raw header or body.
- Repositories require tenant scope; no unscoped query helpers.
- Composite indexes and unique constraints include `tenant_id`.
- PostgreSQL RLS will use a transaction-local `app.tenant_id` setting.
- The runtime database role must not own tables or bypass RLS.
- Migrations use a separate owner role.
- Cross-tenant access tests are mandatory for each domain.
- Analytics, exports, background jobs, and support tooling are in scope.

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
- Add HSTS, a Content Security Policy, and rate limiting before production.
- Enforce request body limits at the proxy and application layers.
- Add CSRF protection when cookie-based authentication is introduced.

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
