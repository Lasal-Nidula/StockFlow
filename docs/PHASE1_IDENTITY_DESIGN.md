# Phase 1 — Identity and Tenant Foundation (Design and Implementation)

## 1. Status

**Implemented in code; real-database validation pending.**

This document defines the authentication, session, membership, authorization, and
tenant-isolation design for Phase 1. D1 and D3 were confirmed, and the remaining
recommendations were approved as the implementation defaults.

Phase 0 delivered structure only. Phase 1 introduces the first tenant-owned
tables and the first authenticated endpoints, so it is the security-critical
phase of the project. Do not expose the build to production traffic until the
database and deployment gates pass.

## 2. Scope

### In scope

- Email/password identity with Argon2id hashing.
- Server-side sessions delivered through secure cookies.
- Tenant creation, membership, invitations, and role assignment.
- Active-tenant selection with server-verified membership.
- Authorization checks in the service layer.
- PostgreSQL Row-Level Security for tenant-owned tables.
- Audit events for security-sensitive actions.
- Rate limiting for credential endpoints.
- Integration and isolation tests against a real PostgreSQL instance.

### Out of scope

- Business domains (products, inventory, orders, and so on).
- OIDC/SSO, MFA, SCIM, and enterprise directory sync.
- Billing, plans, and entitlements.
- Production deployment.
- Password breach-list lookups (optional follow-up).
- Email template design.

### Explicit non-goals

- No dashboard beyond an authenticated shell.
- No `X-Tenant-ID` trust path.
- No JWTs in browser storage.
- No tenant data access before membership verification.

## 3. Decisions requiring approval

| ID | Decision | Recommendation |
| --- | --- | --- |
| D1 | Authentication mechanism | First-party email/password with Argon2id, behind an identity port so OIDC can be added later. |
| D2 | Browser session strategy | Opaque server-side sessions in `HttpOnly` cookies; no tokens in browser storage. |
| D3 | Onboarding model | Self-serve registration plus email invitations; invitation-only mode configurable. |
| D4 | Role model | Five fixed tenant roles: owner, admin, manager, operator, viewer. |
| D5 | Tenant selection | Active tenant stored server-side on the session; switched through an explicit endpoint. |
| D6 | RLS enforcement | RLS on tenant-owned tables; platform identity tables protected by grants and application scoping. |
| D7 | Transaction model | One unit of work per request, owned by the dependency; services flush, never commit. |
| D8 | Audit retention | 12 months for auth events, 24 months for tenant audit events, archive before deletion. |

D1 and D3 are the most consequential and are the two questions asked at review.

### Decision log

| Date | Decision | Outcome |
| --- | --- | --- |
| 2026-12-12 | D1 — authentication mechanism | **Confirmed:** first-party email/password with Argon2id, behind an `IdentityProvider` port. |
| 2026-12-12 | D3 — onboarding model | **Confirmed:** self-serve registration plus email invitations; invitation-only mode remains configurable. |
| 2026-12-12 | Implementation review | Platform-table exception expanded to `auth_session`, `account_token`, `invitation`, and `auth_rate_limit`; invitation lookup precedes tenant context. Unit of work commits before the response is sent. |

## 4. D1 — Authentication mechanism

### Recommendation

Implement first-party credential authentication:

- Email as the login identifier, stored as `citext`, normalized to lowercase.
- Passwords hashed with **Argon2id** (`argon2-cffi`), per-password random salt.
- Parameters: memory 64 MiB, iterations 3, parallelism 1, hash length 32,
  tuned on the deployment target; parameters are stored in the hash string and
  can be upgraded on successful login.
- Minimum length 12 characters, maximum 128, no composition rules, no forced
  rotation (NIST SP 800-63B direction).
- Generic login failure responses; a dummy hash verification runs when the
  account does not exist to reduce timing-based enumeration.
- Rate limiting applied **before** password hashing to avoid CPU exhaustion.
- Account states: `active`, `suspended`, `deleted` (soft delete).
- Password reset tokens are random, hashed at rest, single-use, 30-minute
  expiry, and never logged.

### Why not a managed provider first

- Local development, tests, and CI work without third-party accounts or secrets.
- The full security path is reviewable and testable in this repository.
- No vendor lock-in before requirements are known.

### Migration path to OIDC

- Identity logic sits behind an `IdentityProvider` port (`authenticate`,
  `provision`, `link_external_identity`).
- `external_identity` (provider, subject, user_id) can be added without changing
  membership or authorization.
- When enterprise SSO is required, add an OIDC provider and keep password login
  as an optional, policy-controlled fallback.

### Alternatives considered

| Option | Advantage | Disadvantage |
| --- | --- | --- |
| Managed OIDC (Auth0, Clerk, Entra, Google Identity Platform) | Offloads credential risk and MFA | Cost, vendor dependency, harder local/CI testing, migration effort. |
| Passwordless magic links | No password storage | Email deliverability becomes the login dependency; link interception risk. |
| Passkeys only | Strong phishing resistance | Device/browser support and recovery complexity; poor fit for shared warehouse devices. |

MFA is deliberately deferred. Before production, TOTP must be enforced for the
owner and admin roles, and the schema must carry an MFA secret or rely on an
external provider.

## 5. D2 — Session strategy

- On successful login, generate a 256-bit opaque token with
  `secrets.token_urlsafe(32)`.
- Store only `SHA-256(token)` in `auth_session.token_hash` (unique index).
- Deliver the raw token once in a cookie; never persist it server-side in clear.
- Cookie (production/staging):
  - Name: `__Host-stockflow_session`
  - `HttpOnly`, `Secure`, `SameSite=Lax`, `Path=/`, no `Domain`.
- Cookie (local HTTP development): `stockflow_session` without `Secure`,
  controlled by `COOKIE_SECURE=false`.
- Idle timeout: 12 hours, using `last_seen_at` updated at most once per 5
  minutes to limit write amplification.
- Absolute lifetime: 7 days. No silent extension beyond the absolute limit.
- Rotation: new session row on login and on password change; all other sessions
  are revoked on password change or reset.
- Revocation: logout revokes the current session; role removal, membership
  suspension, account suspension, and password reset revoke all sessions for
  that user (or membership).
- `Cache-Control: no-store` on all auth responses.
- CSRF: `SameSite=Lax` plus an `Origin`/`Referer` allowlist check on every
  state-changing request, plus a double-submit `stockflow_csrf` cookie echoed in
  `X-CSRF-Token`. Login and registration are covered too (login CSRF).
- Session data is resolved per request from the database; there is no trusted
  client-side session state.
- Browser storage (`localStorage`, `sessionStorage`) holds no credentials.

Session lookup happens before tenant context is established, so `auth_session`
access uses the identity repository and is limited by database grants.

## 6. D3 — Identity and tenant data model

### Tables

**`app_user`** (platform table, not tenant-scoped)

```text
id                 uuid primary key
email              citext not null
email_verified_at  timestamptz null
password_hash      text null            -- null when external identity only
display_name       text not null
status             text not null        -- active | suspended | deleted
created_at         timestamptz not null
updated_at         timestamptz not null
deleted_at         timestamptz null
```

`app_user` is used instead of `user` to avoid a reserved-word table name.

**`tenant`** (platform table)

```text
id          uuid primary key
name        text not null
slug        text not null
status      text not null        -- active | suspended | pending_deletion
created_at  timestamptz not null
updated_at  timestamptz not null
deleted_at  timestamptz null
```

**`membership`** (tenant-owned, RLS)

```text
id          uuid primary key
tenant_id   uuid not null references tenant(id)
user_id     uuid not null references app_user(id)
role        text not null        -- owner | admin | manager | operator | viewer
status      text not null        -- invited | active | suspended
invited_by  uuid null references app_user(id)
created_at  timestamptz not null
joined_at   timestamptz null
```

Unique `(tenant_id, user_id)`. Index `(user_id)` for tenant discovery.

**`invitation`** (platform table, not RLS; token lookup precedes tenant context)

```text
id           uuid primary key
tenant_id    uuid not null references tenant(id)
email        citext not null
role         text not null
token_hash   text not null
invited_by   uuid not null references app_user(id)
expires_at   timestamptz not null
accepted_at  timestamptz null
revoked_at   timestamptz null
created_at   timestamptz not null
```

One pending invitation per `(tenant_id, email)` enforced by a partial unique
index. Tokens are hashed, single-use, and valid for 7 days.

**`auth_session`** (platform table, not RLS)

```text
id                uuid primary key
user_id           uuid not null references app_user(id)
token_hash        text not null unique
active_tenant_id  uuid null references tenant(id)
ip_address        inet null
user_agent        text null
created_at        timestamptz not null
last_seen_at      timestamptz not null
expires_at        timestamptz not null
revoked_at        timestamptz null
revoke_reason     text null
```

`active_tenant_id` is advisory: it is re-validated against an active membership
on every request and cleared when the membership is removed.

**`account_token`** (platform table, not RLS)

```text
id          uuid primary key
user_id     uuid not null references app_user(id)
purpose     text not null        -- email_verify | password_reset
token_hash  text not null unique
expires_at  timestamptz not null
used_at     timestamptz null
created_at  timestamptz not null
```

Reset tokens live for 30 minutes; verification tokens live for 24 hours. Both
are single-use and stored only as hashes.

**`audit_event`** (tenant-owned, RLS, append-only) and **`auth_rate_limit`**
(internal counters) are defined in sections 12 and 13.

### Constraints and naming

Follow the existing convention in `app/db/base.py`:
`pk_`, `fk_`, `uq_`, `ix_`, `ck_` prefixes.

Additional rules:

- Partial unique indexes for soft-deleted rows:

  ```sql
  CREATE UNIQUE INDEX uq_app_user_email_active
    ON app_user (email) WHERE deleted_at IS NULL;

  CREATE UNIQUE INDEX uq_tenant_slug_active
    ON tenant (slug) WHERE deleted_at IS NULL;
  ```

- `role` and `status` are `text` with `CHECK` constraints, not PostgreSQL enums,
  so adding a role does not require a type migration. Values are mirrored by
  Python enums in `app/modules/auth/enums.py`.
- All timestamps are `timestamptz` in UTC.

### Registration flow

`POST /api/v1/auth/register` creates, in one transaction:

1. `app_user` with the Argon2id hash.
2. `tenant` with a generated unique slug.
3. `membership` with role `owner` and status `active`.

The response sets the session cookie. Email verification is sent but does not
block basic use; inviting members and changing security settings require a
verified email.

If tenant creation must be separate from identity creation later, the service
boundary already allows it; the initial API keeps the atomic flow for simplicity.

## 7. D4 — Roles and authorization

### Roles

| Role | Intent |
| --- | --- |
| `owner` | Full control of the tenant, including deletion and ownership transfer. Exactly one active owner per tenant. |
| `admin` | Manage members, catalog, warehouses, and settings; cannot delete the tenant or modify the owner. |
| `manager` | Operate catalog, purchasing, and sales; no member or security administration. |
| `operator` | Execute inventory and fulfillment actions; no configuration or destructive operations. |
| `viewer` | Read-only access, including analytics. |

### Permission matrix

Permissions are `resource:action` strings checked in the service layer. The
matrix is static code in Phase 1; it may become tenant-configurable later.

| Permission | Owner | Admin | Manager | Operator | Viewer |
| --- | :---: | :---: | :---: | :---: | :---: |
| `tenant:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `tenant:update` | ✓ | ✓ | – | – | – |
| `tenant:delete` | ✓ | – | – | – | – |
| `tenant:transfer_ownership` | ✓ | – | – | – | – |
| `membership:read` | ✓ | ✓ | ✓ | – | – |
| `membership:invite` | ✓ | ✓ | – | – | – |
| `membership:update_role` | ✓ | ✓\* | – | – | – |
| `membership:remove` | ✓ | ✓\* | – | – | – |
| `audit:read` | ✓ | ✓ | – | – | – |
| `product:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `product:write` | ✓ | ✓ | ✓ | – | – |
| `warehouse:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `warehouse:write` | ✓ | ✓ | ✓ | – | – |
| `supplier:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `supplier:write` | ✓ | ✓ | ✓ | – | – |
| `inventory:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `inventory:adjust` | ✓ | ✓ | ✓ | ✓ | – |
| `purchase:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `purchase:write` | ✓ | ✓ | ✓ | – | – |
| `purchase:approve` | ✓ | ✓ | ✓ | – | – |
| `purchase:receive` | ✓ | ✓ | ✓ | ✓ | – |
| `order:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `order:write` | ✓ | ✓ | ✓ | – | – |
| `order:fulfill` | ✓ | ✓ | ✓ | ✓ | – |
| `order:cancel` | ✓ | ✓ | ✓ | – | – |
| `analytics:read` | ✓ | ✓ | ✓ | ✓ | ✓ |
| `analytics:export` | ✓ | ✓ | ✓ | – | – |

\* An admin cannot grant or remove the `owner` role, modify an owner's
membership, or remove the last active owner.

### Rules

1. Authorization runs in services, after tenant resolution and before data
   access. Route-level guards are an additional layer, never the only one.
2. Ownership transfer is explicit and audited; the previous owner becomes
   `admin` and the new owner must already be an active member.
3. A tenant always has exactly one active owner. Removing or demoting the owner
   requires a transfer first.
4. Role changes take effect on the next request because the membership is read
   per request; revoked sessions are terminated immediately.
5. Permission checks are covered by table-driven tests for every role/action
   pair.

## 8. D5 — Tenant resolution and switching

### Request flow

```text
Cookie -> auth_session (hash lookup)
       -> app_user (status check)
       -> validate active_tenant_id against active membership
       -> begin transaction
       -> set_config('app.tenant_id', <uuid>, true)
       -> set_config('app.user_id',   <uuid>, true)
       -> route -> service (authorization) -> repository (RLS-scoped SQL)
```

Ordering matters: the session and membership lookups occur before tenant
context is set, using the platform repository. No tenant-owned query may run
before `app.tenant_id` is set.

### Switching

- `POST /api/v1/auth/session/tenant` with `{ "tenant_id": "<uuid>" }`.
- The server verifies an `active` membership for the current user.
- On success, update `auth_session.active_tenant_id`, emit
  `session.tenant_switched`, and return the new session view.
- On failure, return `403` or `404` without revealing whether the tenant exists.
- If the active membership is suspended or removed, subsequent requests fail
  with `403 tenant_access_revoked` and the session's active tenant is cleared.
- Requests with no active tenant may only call session, tenant-list, and
  tenant-selection endpoints.

### Explicit tenant identifiers

Tenant-scoped routes use `/api/v1/tenants/{tenant_id}/...` for unambiguous URLs
and audit records. The server requires the path `tenant_id` to equal the
session's active tenant; a mismatch is `403`. Client-supplied tenant identifiers
are therefore never trusted as authorization.

`X-Tenant-ID` is not read in Phase 1.

## 9. D6 — Row-Level Security

### Roles

| Role | Purpose | Properties |
| --- | --- | --- |
| `stockflow_owner` | Migrations and schema ownership | Owns tables; not used at runtime. |
| `stockflow_app` | API runtime | `NOSUPERUSER`, `NOBYPASSRLS`, DML grants only. |
| `stockflow_metrics` | Future read-only analytics | Deferred; must not bypass isolation. |

Local development and CI create the app role; Compose initialization and test
fixtures connect as it for isolation tests. Migrations run as the owner, which
is why tables use `ENABLE ROW LEVEL SECURITY` rather than `FORCE`; the owner
credential is migration-only and never mounted into the API container.

### Context

Use transaction-local settings, never session-level `SET` (pooled connections
would leak context):

```sql
SELECT set_config('app.tenant_id', $1, true);
SELECT set_config('app.user_id',   $2, true);
```

Missing or empty values fail closed:

```sql
nullif(current_setting('app.tenant_id', true), '')::uuid  -- NULL -> no rows
```

### Policies

Tenant-owned tables receive a policy per operation:

```sql
ALTER TABLE membership ENABLE ROW LEVEL SECURITY;

CREATE POLICY membership_select ON membership
  FOR SELECT
  USING (
    tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid
    OR user_id = nullif(current_setting('app.user_id', true), '')::uuid
  );

CREATE POLICY membership_write ON membership
  FOR ALL
  USING  (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid)
  WITH CHECK (tenant_id = nullif(current_setting('app.tenant_id', true), '')::uuid);
```

- The `user_id` branch on `membership` SELECT lets a user list their own
  memberships before choosing an active tenant.
- `audit_event` is tenant-scoped for SELECT. The runtime role has `INSERT` and
  `SELECT` only; `UPDATE` and `DELETE` are revoked. Null-tenant inserts are
  allowed only for `auth.%` platform events emitted by the identity module.
- `invitation` is not RLS-protected: accepting a token happens before tenant
  context exists. Token lookup uses a high-entropy hash and every other query
  filters `tenant_id` explicitly.
- Every future tenant-owned table must ship with policies in the same migration
  as the table.

### Platform table exception

`app_user`, `tenant`, `auth_session`, `account_token`, `invitation`, and
`auth_rate_limit` are not RLS-protected in Phase 1:

- They are needed before tenant context exists (login, session lookup, invitation
  acceptance, tenant discovery, rate limiting).
- Access is confined to the identity module's repositories.
- The runtime role has only the grants those queries need.
- Cross-tenant exposure is prevented by query shape and service checks, then
  revisited when the access model stabilizes.

This exception is explicit and must be reviewed in the Phase 1 security review.
No business table may claim it.

## 10. D7 — Transaction and unit-of-work model

Phase 0 states that services own commit boundaries. RLS changes that calculus:
a commit ends the transaction and discards `SET LOCAL` settings, so a second
implicit transaction would run without tenant context.

Phase 1 revises the rule:

- A function-scoped `UnitOfWork` dependency opens the transaction, applies the
  RLS context, and commits before the response is sent. It rolls back on
  exception.
- Services and repositories **flush**; they do not commit.
- Audit events and rate-limit counters use short, independent transactions so
  they survive a rolled-back business transaction.
- Use cases that genuinely need multiple transactions must re-apply the context
  before any query. This is discouraged and reviewed case by case.
- The health endpoint keeps using no database session at all.
- `SYSTEM_ARCHITECTURE.md` and `DATABASE_DESIGN.md` are updated with the unit of
  work and the platform-table exception.

This keeps one atomic scope per request and makes isolation impossible to lose
mid-request.

## 11. API surface for Phase 1

All endpoints are under `/api/v1`.

### Authentication

| Method | Path | Purpose |
| --- | --- | --- |
| `POST` | `/auth/register` | Create user, tenant, owner membership; start session. |
| `POST` | `/auth/login` | Credential login; start session. |
| `POST` | `/auth/logout` | Revoke current session; clear cookie. |
| `GET` | `/auth/session` | Current user, memberships, active tenant, CSRF token. |
| `POST` | `/auth/session/tenant` | Switch active tenant after membership check. |
| `POST` | `/auth/password/change` | Change password; revoke other sessions. |
| `POST` | `/auth/password/forgot` | Send reset link; generic `202` response. |
| `POST` | `/auth/password/reset` | Consume reset token; revoke sessions. |
| `POST` | `/auth/email/verify` | Consume an email verification token. |
| `POST` | `/auth/invitations/accept` | Accept an invitation and activate membership. |

### Tenant administration

| Method | Path | Permission |
| --- | --- | --- |
| `GET` | `/tenants/{tenant_id}/members` | `membership:read` |
| `POST` | `/tenants/{tenant_id}/invitations` | `membership:invite` |
| `PATCH` | `/tenants/{tenant_id}/members/{membership_id}` | `membership:update_role` |
| `DELETE` | `/tenants/{tenant_id}/members/{membership_id}` | `membership:remove` |
| `POST` | `/tenants/{tenant_id}/ownership?membership_id=...` | `tenant:transfer_ownership` |
| `GET` | `/tenants/{tenant_id}/audit-events` | `audit:read` |
| `PATCH` | `/tenants/{tenant_id}` | `tenant:update` |
| `DELETE` | `/tenants/{tenant_id}` | `tenant:delete` (soft delete, owner only) |

### Conventions

- Errors use the existing envelope; new codes include `invalid_credentials`,
  `session_expired`, `tenant_access_revoked`, `insufficient_role`,
  `invitation_invalid`, and `rate_limited`.
- `401` for missing/expired sessions, `403` for failed membership or permission,
  `429` with `Retry-After` for limits.
- Auth responses are `no-store`; cookies are set only on login, register,
  tenant switch (CSRF rotation), and logout (clear).
- Request and response schemas live in `app/modules/auth/schemas.py`, not in the
  shared `app/schemas` package.

## 12. Audit events

`audit_event`:

```text
id             uuid primary key
tenant_id      uuid null            -- NULL only for platform/system events
actor_type     text not null        -- user | system
actor_user_id  uuid null
action         text not null        -- e.g. auth.login.succeeded
target_type    text null
target_id      uuid null
request_id     text null
ip_address     inet null
user_agent     text null
metadata       jsonb not null default '{}'
created_at     timestamptz not null
```

Actions in Phase 1:

```text
auth.register
auth.login.succeeded
auth.login.failed
auth.logout
auth.email.verified
auth.password.changed
auth.password.reset_requested
auth.password.reset_completed
session.tenant_switched
membership.invited
membership.invitation_accepted
membership.role_changed
membership.removed
membership.ownership_transferred
tenant.updated
tenant.deletion_requested
```

Session revocation is recorded on the session row rather than a separate
`session.revoked` event.

Rules:

- Append-only; the runtime role cannot update or delete.
- No passwords, tokens, cookies, or full request bodies.
- Do not store invitee emails in `metadata`; use the `invitation` id.
- `request_id` links the event to structured logs.
- Index `(tenant_id, created_at desc)`; add `(action, created_at desc)` for
  security queries.
- Auth failures record a reason code, never the raw email or password.
- Retention: auth/security events 12 months; tenant business audit 24 months;
  archive to cold storage before deletion. Tenant offboarding deletes after a
  30-day grace period, subject to legal hold.
- Monthly partitioning is deferred until volume justifies it (roughly 10M rows).

## 13. Rate limiting

Phase 1 uses PostgreSQL-backed fixed-window counters so limits hold across API
instances without adding Redis:

```text
auth_rate_limit(bucket text, window_start timestamptz, count integer,
                primary key (bucket, window_start))
```

| Bucket | Limit |
| --- | --- |
| Login per IP + email hash | 10 / 15 min |
| Login per IP | 50 / 15 min |
| Registration per IP | 20 / hour |
| Password reset request per IP + email hash | 5 / hour |
| Password reset request per IP | 20 / hour |
| Password reset completion per IP | 20 / hour |
| Invitation per tenant | 100 / hour |

- Checked before Argon2id verification.
- `429` responses include `Retry-After`.
- Tenant switching is not rate limited yet.
- `RateLimitRepository.clear_expired` exists; wiring a scheduled cleanup job is
  deferred until a worker or scheduler is added.
- Replace with a managed limiter (Redis or the load balancer) when traffic or
  multi-region deployment requires it.

## 14. Email delivery

- `EmailSender` port with a single `send(EmailMessage)` method.
- Development: console transport that logs messages; no external account required.
- Tests: unit tests do not send email; integration tests exercise the console path.
- Production: a managed provider (SES, SendGrid, or Resend) selected at
  deployment; credentials come from the secret manager. **No production
  transport is implemented yet**; `build_email_sender` fails fast for any
  non-console value, so deployment needs a transport implementation first.
- Links are built from `APP_PUBLIC_URL`, never from the request `Host` header.
- Reset and verification tokens are hashed at rest, single-use, and expiring.

## 15. Configuration additions

```text
APP_PUBLIC_URL=https://app.example.com
SESSION_COOKIE_NAME=__Host-stockflow_session
SESSION_IDLE_MINUTES=720
SESSION_ABSOLUTE_DAYS=7
COOKIE_SECURE=true
CSRF_COOKIE_NAME=stockflow_csrf
ARGON2_MEMORY_KIB=65536
ARGON2_TIME_COST=3
ARGON2_PARALLELISM=1
PASSWORD_MIN_LENGTH=12
REGISTRATION_MODE=self_serve        # self_serve | invite_only
EMAIL_PROVIDER=console              # implemented: console (future: ses, sendgrid, resend)
EMAIL_FROM=no-reply@example.com
```

All values are environment-driven; no credentials in code. Production must set
`COOKIE_SECURE=true` and an explicit `APP_PUBLIC_URL`; startup fails otherwise.

## 16. Migration plan

Implementation uses three reviewed revisions:

1. `0001_initial_baseline` — revision chain only.
2. `0002_identity_tables` — `app_user`, `tenant`, `membership`, `invitation`,
   `auth_session`, `account_token`, `audit_event`, and `auth_rate_limit`, with
   indexes and constraints.
3. `0003_identity_rls` — enable RLS for `membership` and `audit_event`, create
   policies, and grant least-privilege access to `stockflow_app` when the role
   exists.

Role creation is environment-specific: Compose and CI create `stockflow_app` via
init scripts or explicit setup, not production migrations. Because the schema is
greenfield, no data backfill is required. Downgrades drop the objects in reverse
order; production rollback should prefer forward fixes.

## 17. Test plan

### Unit

- Password hashing and verification, including parameter upgrade.
- Token generation, hashing, expiry, and single-use enforcement.
- Permission matrix, table-driven over every role and action.
- Session lifetime, idle timeout, and revocation logic.
- Invitation and reset token validation.

### Integration (PostgreSQL required)

- Register → session cookie → `GET /auth/session`.
- Login success, wrong password, unknown account, suspended account.
- Rate limit boundary and `Retry-After`.
- Logout and session revocation; revoked cookie rejected.
- Password change revokes other sessions.
- Invite → accept → membership active; expired/revoked/reused token fails.
- Role change, owner protection, last-owner protection.
- Tenant switch success and failure; suspended membership fails closed.
- Every tenant-scoped endpoint tested as tenant A against tenant B data.
- RLS verified while connected as `stockflow_app` (not the owner):
  - Missing `app.tenant_id` returns zero rows.
  - Cross-tenant `SELECT`, `UPDATE`, `DELETE`, `INSERT` fail.
  - `audit_event` rejects update/delete.
- Cookie attributes asserted in responses for secure and development modes.

### End-to-end (Playwright)

- Register or log in, reload, and remain authenticated.
- Switch tenant and see the active tenant change.
- Log out and confirm protected pages redirect.
- CSRF rejection for a state-changing request without the header.

### CI changes

- Add a PostgreSQL 17 service container to the backend job.
- Run migrations as the owner role, then tests as `stockflow_app`.
- Keep unit tests runnable without a database.

## 18. Security gates and exit criteria

Phase 1 code is implemented; the database and CI gates remain open until the
runtime-role test run is green.

- [x] Approved design decisions D1–D8 are recorded.
- [x] All endpoints require a valid session except register, login, forgot,
      reset, and invitation acceptance.
- [x] No route reads tenant identity from a request header or body.
- [ ] Cross-tenant tests pass for every endpoint and repository.
- [ ] RLS is enabled and proven with the runtime role.
- [x] Auth rate limits and audit events are active.
- [x] Cookies are `HttpOnly`, `Secure` (outside local), and `SameSite=Lax`.
- [x] Password hashes use Argon2id with approved parameters.
- [x] Session revocation is immediate for role removal and suspension.
- [x] Frontend auth screens exist with loading, error, and expired-session
      states; no token is stored in browser storage.
- [x] Documentation and OpenAPI are updated.
- [ ] CI is green, including the new database-backed tests.

## 19. Risks

| Risk | Impact | Mitigation |
| --- | --- | --- |
| Authorization bug | Cross-tenant data exposure | Service-layer checks, RLS, table-driven tests, least privilege. |
| RLS context lost on commit | Unscoped queries | One unit of work per request; context re-applied on explicit new transactions. |
| Credential stuffing | Account takeover | Rate limits, generic errors, Argon2id, audit, future MFA. |
| Platform tables without RLS | Identity data exposure | Narrow repositories, minimal grants, security review, revisit in Phase 2. |
| Email deliverability | Locked-out users | Provider abstraction, retryable sends, support runbook. |
| Scope growth | Delayed delivery | Fixed Phase 1 scope; MFA, SSO, and passkeys explicitly deferred. |

## 20. Decisions and remaining questions

### Confirmed

- **D1:** first-party email/password with Argon2id.
- **D3:** self-serve registration plus email invitations.
- Defaults approved for implementation: multi-tenant membership, 12-hour idle
  and 7-day absolute sessions, deferred MFA, and console email transport in
  development.

### Remaining questions for production readiness

1. Is TOTP MFA required before the first customer, or can it remain deferred?
2. Which email provider should production use? Only the console transport is
   implemented today.
3. Should users remain able to belong to multiple tenants after launch? The
   implemented model supports it; product packaging may restrict it later.
