# API Documentation

## 1. Status

Phase 1 is implemented in code. Health, identity, session, and tenancy endpoints
are available; business resources are not. A migrated PostgreSQL database and
the `stockflow_app` runtime role are required for every endpoint except health.

| Item | Value |
| --- | --- |
| Base URL (local) | `http://localhost:8000` |
| Versioned prefix | `/api/v1` |
| OpenAPI schema | `http://localhost:8000/api/v1/openapi.json` |
| Swagger UI | `http://localhost:8000/docs` |
| ReDoc | `http://localhost:8000/redoc` |
| Content type | `application/json` |

Interactive documentation can be disabled with `DOCUMENTS_ENABLED=false`.

## 2. Health check

### `GET /api/v1/health`

Returns process liveness only. It does not query PostgreSQL or any external
dependency, so it is safe to use as a container liveness probe.

**Request**

```bash
curl --include http://localhost:8000/api/v1/health
```

**Response — `200 OK`**

```http
HTTP/1.1 200 OK
content-type: application/json
x-request-id: 0f9c3b5e-6a41-4f02-8c3d-1c4d6f6b8a10

{
  "status": "ok",
  "service": "StockFlow API",
  "version": "0.1.0",
  "environment": "development",
  "timestamp": "2026-12-12T01:40:00.000000Z"
}
```

**Response schema**

| Field | Type | Description |
| --- | --- | --- |
| `status` | `"ok"` | Fixed liveness value. |
| `service` | `string` | Configured service name. |
| `version` | `string` | API package version. |
| `environment` | `string` | `development`, `test`, `staging`, or `production`. |
| `timestamp` | ISO 8601 UTC string | Response generation time. |

## 3. Request correlation

Every response includes `X-Request-ID`.

- A client-provided ID is reused if it matches `[A-Za-z0-9._-]{1,128}`.
- Missing or invalid IDs are replaced with a new UUID.
- The value appears in structured logs and error responses.

```bash
curl --header "X-Request-ID: support-ticket-12345" \
  http://localhost:8000/api/v1/health
```

Clients should log the returned request ID and include it in support requests.
The correlation ID is not an authorization mechanism.

## 4. Error format

All handled errors share one envelope:

```json
{
  "error": {
    "code": "http_error",
    "message": "Not Found",
    "details": null,
    "request_id": "0f9c3b5e-6a41-4f02-8c3d-1c4d6f6b8a10"
  }
}
```

| Field | Description |
| --- | --- |
| `code` | Stable machine-readable error code. |
| `message` | Safe human-readable summary. |
| `details` | Optional validation or domain context. |
| `request_id` | Correlation ID for logs and support. |

Unexpected errors return `500` with `internal_error`; stack traces and internal
details are never exposed.

### Status codes

| Code | Meaning |
| --- | --- |
| `200` | Success. |
| `202` | Accepted for asynchronous work (password reset request). |
| `204` | Success with no response body. |
| `400` | Invalid application request or expired token. |
| `401` | Authentication required or invalid credentials. |
| `403` | Authenticated but not permitted, or CSRF/origin rejected. |
| `404` | Resource or route not found. |
| `409` | State conflict or duplicate resource. |
| `422` | Request validation failed. |
| `429` | Rate limited; inspect `Retry-After`. |
| `500` | Unexpected server error. |

## 5. Identity and tenancy endpoints

### 5.1 Session model

- Login and registration issue two cookies: a session cookie (opaque, `HttpOnly`)
  and a CSRF cookie (readable by JavaScript).
- The server stores only a SHA-256 hash of the session token.
- Idle sessions expire after `SESSION_IDLE_MINUTES` (default 12 hours); absolute
  sessions expire after `SESSION_ABSOLUTE_DAYS` (default 7 days).
- The active tenant is stored on the session and re-validated against an active
  membership on every request.
- Browser clients must send cookies (`credentials: "include"` in `fetch`).

When the web app and API are on different hosts, the session response includes
`csrf_token` so the browser can use it without reading a cross-origin cookie.

### 5.2 CSRF and origin checks

State-changing endpoint calls require:

```http
X-CSRF-Token: <value of the CSRF cookie>
Origin: https://app.example.com
```

The `Origin` header, when present, must match `CORS_ORIGINS` or
`APP_PUBLIC_URL`. Missing or mismatched CSRF tokens return `403`
(`csrf_failed`); untrusted origins return `403` (`origin_not_allowed`).

### 5.3 Authentication endpoints

| Method | Path | Auth | CSRF | Purpose |
| --- | --- | --- | --- | --- |
| `POST` | `/auth/register` | No | No | Create user, tenant, owner membership, and session. |
| `POST` | `/auth/login` | No | No | Authenticate and create a session. |
| `POST` | `/auth/logout` | Yes | Yes | Revoke the current session and clear cookies. |
| `GET` | `/auth/session` | Yes | No | Return the current user, active tenant, and memberships. |
| `POST` | `/auth/session/tenant` | Yes | Yes | Switch the session's active tenant. |
| `POST` | `/auth/password/change` | Yes | Yes | Change the password and revoke other sessions. |
| `POST` | `/auth/password/forgot` | No | No | Request a reset email. Always returns `202`. |
| `POST` | `/auth/password/reset` | No | No | Consume a reset token. |
| `POST` | `/auth/email/verify` | No | No | Consume an email verification token. |
| `POST` | `/auth/invitations/accept` | Optional | No | Accept an invitation, creating an account if needed. |

Registration request:

```json
{
  "email": "owner@example.com",
  "password": "a-long-password",
  "display_name": "Alex Morgan",
  "tenant_name": "Acme Supply Co."
}
```

Session response:

```json
{
  "user": {
    "id": "00000000-0000-0000-0000-000000000001",
    "email": "owner@example.com",
    "display_name": "Alex Morgan",
    "status": "active",
    "email_verified_at": null
  },
  "active_tenant": {
    "id": "00000000-0000-0000-0000-000000000002",
    "name": "Acme Supply Co.",
    "slug": "acme-supply-co",
    "status": "active"
  },
  "memberships": [
    {
      "tenant": {
        "id": "00000000-0000-0000-0000-000000000002",
        "name": "Acme Supply Co.",
        "slug": "acme-supply-co",
        "status": "active"
      },
      "role": "owner",
      "status": "active"
    }
  ],
  "csrf_token": "opaque-token"
}
```

Identity error codes include `email_in_use`, `invalid_credentials`,
`session_expired`, `weak_password`, `token_invalid`, `invitation_invalid`,
`invitation_email_mismatch`, `account_exists`, `registration_closed`, and
`rate_limited`.

### 5.4 Tenant administration endpoints

All endpoints below require an authenticated session whose active tenant equals
`tenant_id`.

| Method | Path | Permission |
| --- | --- | --- |
| `GET` | `/tenants/{tenant_id}/members` | `membership:read` |
| `POST` | `/tenants/{tenant_id}/invitations` | `membership:invite` |
| `PATCH` | `/tenants/{tenant_id}/members/{membership_id}` | `membership:update_role` |
| `DELETE` | `/tenants/{tenant_id}/members/{membership_id}` | `membership:remove` |
| `POST` | `/tenants/{tenant_id}/ownership?membership_id=...` | `tenant:transfer_ownership` |
| `GET` | `/tenants/{tenant_id}/audit-events` | `audit:read` |
| `PATCH` | `/tenants/{tenant_id}` | `tenant:update` |
| `DELETE` | `/tenants/{tenant_id}` | `tenant:delete` |

Owners cannot be demoted or removed through member endpoints; ownership must be
transferred first. Invitations cannot grant the owner role. Member and audit
lists accept `limit` and `offset`.

## 6. Versioning

- The URL major version is `/api/v1`.
- Additive, backward-compatible fields do not require a version bump.
- Breaking changes require `/api/v2` and an overlap period.
- Deprecations will be documented with a sunset date and response headers before
  removal.

## 7. API conventions

These conventions apply to existing endpoints and future business resources.

### 7.1 Tenant context

Tenant identity must come from a verified authenticated membership, not from
request data. The active tenant is stored on the server-side session and switched
with `POST /auth/session/tenant`. `X-Tenant-ID` remains reserved and is never
trusted as proof of tenant access.

### 7.2 Resources and actions

- Use plural, lower-kebab-case resource paths: `/products`, `/warehouses`,
  `/sales-orders`.
- Use subresources for ownership: `/warehouses/{id}/inventory-levels`.
- Use explicit action subresources for state transitions that are not simple
  CRUD: `/sales-orders/{id}/cancel`, `/purchase-orders/{id}/receive`.
- Do not encode verbs in collection names.

### 7.3 Pagination

Offset pagination starts with:

```text
?limit=20&offset=0
```

Planned response envelope:

```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

Limits are capped at 100. Large analytics exports will use cursor pagination.

### 7.4 Filtering and sorting

- Filter with explicit query parameters: `?status=active&warehouse_id=<uuid>`.
- Sort with `?sort=created_at` and `?order=desc`.
- Whitelist sortable fields; never interpolate identifiers from query input.
- Use ISO 8601 dates and UTC.

### 7.5 Writes and idempotency

- Use `POST` for creation, `PATCH` for partial update, `PUT` only for full
  replacement.
- State transitions use explicit action endpoints or a validated status field.
- Retryable create/transition operations accept `Idempotency-Key`.
- Responses that trigger side effects must be safe to retry.

### 7.6 Concurrency

Where concurrent edits are expected, resources expose a version or `ETag`.
Updates with a stale version return `409 Conflict`.

### 7.7 Money and quantities

- Money is returned in minor units with a currency code, for example
  `{"amount_minor": 1250, "currency": "USD"}`.
- Quantities are decimal strings or numbers with documented precision; clients
  must not assume binary floating-point precision.

## 8. CORS

CORS origins come from `CORS_ORIGINS`, a comma-separated environment value. The
default local origins are:

```text
http://localhost:3000,http://127.0.0.1:3000
```

Only `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, and `OPTIONS` are allowed. Credentialed
requests are disabled automatically when `*` is configured.

## 9. Local examples

```bash
# Liveness
curl http://localhost:8000/api/v1/health

# Inspect response headers
curl --dump-header - --output /dev/null http://localhost:8000/api/v1/health

# OpenAPI document
curl http://localhost:8000/api/v1/openapi.json

# Scenario: confirm the error envelope
curl http://localhost:8000/api/v1/not-a-route
```

## 10. Client implementation notes

- The web client lives in `apps/web/src/services`.
- `apiRequest` adds JSON headers, credentials, CSRF headers, a 10-second timeout,
  request cancellation, and typed error handling.
- Public base URL configuration is `NEXT_PUBLIC_API_URL`.
- Auth screens live under `(auth)` and the protected shell lives at `/app`.
- The browser-visible health indicator is the only unauthenticated integration.

## 11. Roadmap for API surfaces

| Phase | Surface |
| --- | --- |
| 1 | Authentication, tenant membership, current-user context. **Implemented.** |
| 2 | Products, categories, warehouses, suppliers. |
| 3 | Inventory levels, movements, reservations, adjustments. |
| 4 | Purchase orders, receiving, supplier performance. |
| 5 | Sales orders, fulfillment, returns. |
| 6 | Analytics read models, summaries, exports. |

Phase 2 onwards is not implemented. Each phase requires an approved design and
its own tests, authorization matrix, and documentation update.
