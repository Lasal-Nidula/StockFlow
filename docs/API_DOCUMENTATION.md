# API Documentation

## 1. Status

Phases 1 and 2 are implemented in code. Health, identity, session, tenancy,
catalogue, warehouse, and supplier endpoints are available. A migrated
PostgreSQL database and the `stockflow_app` runtime role are required for every
endpoint except health. Inventory, purchasing, orders, and analytics endpoints
are not implemented.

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

## 6. Catalogue and warehouse endpoints

All endpoints in this section require an authenticated session whose active
tenant equals `{tenant_id}`. A mismatched path returns `403`
(`tenant_mismatch`); an unknown or cross-tenant identifier returns `404` without
revealing whether another tenant owns it. State-changing calls require CSRF and
trusted-origin headers.

### 6.1 Authorization

| Capability | Permission | Roles |
| --- | --- | --- |
| Read catalogue, warehouses, suppliers | `product:read`, `warehouse:read`, `supplier:read` | All five roles |
| Create, update, archive, deactivate, delete | `product:write`, `warehouse:write`, `supplier:write` | Owner, admin, manager only |

Operators and viewers receive `403` (`insufficient_role`) for writes.

### 6.2 Units of measure

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/tenants/{tenant_id}/units-of-measure` | List units (`q`, `is_active`, `sort`, `order`, `limit`, `offset`). |
| `POST` | `/tenants/{tenant_id}/units-of-measure` | Create a unit. |
| `GET` | `/tenants/{tenant_id}/units-of-measure/{unit_id}` | Read a unit. |
| `PATCH` | `/tenants/{tenant_id}/units-of-measure/{unit_id}` | Update a unit. |
| `DELETE` | `/tenants/{tenant_id}/units-of-measure/{unit_id}` | Delete an unused unit. |

Unit codes are unique per tenant and stored uppercase. A unit referenced by a
product cannot be deleted.

### 6.3 Categories

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/tenants/{tenant_id}/categories` | List categories (`q`, `status`, `parent_id`, `sort`, `order`). |
| `POST` | `/tenants/{tenant_id}/categories` | Create a category. |
| `GET` | `/tenants/{tenant_id}/categories/{category_id}` | Read a category. |
| `PATCH` | `/tenants/{tenant_id}/categories/{category_id}` | Update a category. |
| `DELETE` | `/tenants/{tenant_id}/categories/{category_id}` | Delete an unused category. |

Slugs are unique per tenant and generated from the name when omitted. Categories
referenced by a product or child category cannot be deleted.

### 6.4 Products and variants

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/tenants/{tenant_id}/products` | List products (`q`, `status`, `category_id`, `sort`, `order`). |
| `POST` | `/tenants/{tenant_id}/products` | Create a product. |
| `GET` | `/tenants/{tenant_id}/products/{product_id}` | Read a product with its variants. |
| `PATCH` | `/tenants/{tenant_id}/products/{product_id}` | Update a product. |
| `DELETE` | `/tenants/{tenant_id}/products/{product_id}` | Archive a product and its variants. |
| `GET` | `/tenants/{tenant_id}/products/{product_id}/variants` | List variants (`q`, `status`, `sort`, `order`). |
| `POST` | `/tenants/{tenant_id}/products/{product_id}/variants` | Create a variant. |
| `PATCH` | `/tenants/{tenant_id}/products/{product_id}/variants/{variant_id}` | Update a variant. |
| `DELETE` | `/tenants/{tenant_id}/products/{product_id}/variants/{variant_id}` | Archive a variant. |

Variant creation request:

```json
{
  "sku": "OJ-1L",
  "name": "1 litre",
  "barcode": "1234567890123",
  "price_minor": 450,
  "cost_minor": 250,
  "currency": "USD",
  "attributes": {"size": "1L"},
  "is_default": true
}
```

SKUs and non-null barcodes are unique per tenant; comparison is case-insensitive.
`price_minor` and `cost_minor` are integers in the currency's minor unit.
The first variant becomes the default automatically. Archiving the default
variant promotes another active variant, if one exists. A product must be
archived only through the archive endpoint; deleting a product archives every
variant rather than removing rows.

### 6.5 Warehouses and storage locations

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/tenants/{tenant_id}/warehouses` | List warehouses (`q`, `status`, `sort`, `order`). |
| `POST` | `/tenants/{tenant_id}/warehouses` | Create a warehouse. |
| `GET` | `/tenants/{tenant_id}/warehouses/{warehouse_id}` | Read a warehouse with `location_count`. |
| `PATCH` | `/tenants/{tenant_id}/warehouses/{warehouse_id}` | Update a warehouse. |
| `DELETE` | `/tenants/{tenant_id}/warehouses/{warehouse_id}` | Deactivate a warehouse. |
| `GET` | `/tenants/{tenant_id}/warehouses/{warehouse_id}/locations` | List storage locations (`q`, `status`). |
| `POST` | `/tenants/{tenant_id}/warehouses/{warehouse_id}/locations` | Create a location. |
| `PATCH` | `/tenants/{tenant_id}/warehouses/{warehouse_id}/locations/{location_id}` | Update a location. |
| `DELETE` | `/tenants/{tenant_id}/warehouses/{warehouse_id}/locations/{location_id}` | Hard-delete a location. |

Warehouse codes are unique per tenant and stored uppercase. At most one
warehouse per tenant is the default; setting a new default clears the previous
one. Deactivating the default promotes another active warehouse. Location codes
are unique within a warehouse. Deleting a warehouse is a soft deactivation;
locations are hard-deleted only through their own endpoint.

### 6.6 Suppliers and contacts

| Method | Path | Purpose |
| --- | --- | --- |
| `GET` | `/tenants/{tenant_id}/suppliers` | List suppliers (`q`, `status`, `sort`, `order`). |
| `POST` | `/tenants/{tenant_id}/suppliers` | Create a supplier. |
| `GET` | `/tenants/{tenant_id}/suppliers/{supplier_id}` | Read a supplier with contacts. |
| `PATCH` | `/tenants/{tenant_id}/suppliers/{supplier_id}` | Update a supplier. |
| `DELETE` | `/tenants/{tenant_id}/suppliers/{supplier_id}` | Archive a supplier. |
| `GET` | `/tenants/{tenant_id}/suppliers/{supplier_id}/contacts` | List contacts. |
| `POST` | `/tenants/{tenant_id}/suppliers/{supplier_id}/contacts` | Create a contact. |
| `PATCH` | `/tenants/{tenant_id}/suppliers/{supplier_id}/contacts/{contact_id}` | Update a contact. |
| `DELETE` | `/tenants/{tenant_id}/suppliers/{supplier_id}/contacts/{contact_id}` | Delete a contact. |

Supplier codes are unique per tenant and stored uppercase. Emails are normalized
to lowercase. At most one contact per supplier is primary; the first contact
becomes primary automatically and promoting another clears the previous one.

### 6.7 Catalogue error codes

| Code | Status | Meaning |
| --- | --- | --- |
| `unit_code_taken`, `slug_taken`, `sku_taken`, `barcode_taken` | `409` | Tenant-scoped uniqueness conflict. |
| `warehouse_code_taken`, `location_code_taken`, `supplier_code_taken` | `409` | Parent- or tenant-scoped uniqueness conflict. |
| `category_in_use`, `unit_in_use` | `409` | The reference cannot be deleted while in use. |
| `product_not_found`, `variant_not_found`, `warehouse_not_found`, `location_not_found`, `supplier_not_found`, `supplier_contact_not_found` | `404` | Missing or cross-tenant resource. |
| `invalid_category`, `invalid_unit_of_measure` | `404` | Referenced record is not in the active tenant. |

## 7. Versioning

- The URL major version is `/api/v1`.
- Additive, backward-compatible fields do not require a version bump.
- Breaking changes require `/api/v2` and an overlap period.
- Deprecations will be documented with a sunset date and response headers before
  removal.

## 8. API conventions

These conventions apply to existing endpoints and future business resources.

### 8.1 Tenant context

Tenant identity must come from a verified authenticated membership, not from
request data. The active tenant is stored on the server-side session and switched
with `POST /auth/session/tenant`. `X-Tenant-ID` remains reserved and is never
trusted as proof of tenant access.

### 8.2 Resources and actions

- Use plural, lower-kebab-case resource paths: `/products`, `/warehouses`,
  `/sales-orders`.
- Use subresources for ownership: `/warehouses/{id}/inventory-levels`.
- Use explicit action subresources for state transitions that are not simple
  CRUD: `/sales-orders/{id}/cancel`, `/purchase-orders/{id}/receive`.
- Do not encode verbs in collection names.

### 8.3 Pagination

Offset pagination starts with:

```text
?limit=20&offset=0
```

Response envelope:

```json
{
  "items": [],
  "total": 0,
  "limit": 20,
  "offset": 0
}
```

Limits are capped at 100. Large analytics exports will use cursor pagination.

### 8.4 Filtering and sorting

- Filter with explicit query parameters: `?status=active&warehouse_id=<uuid>`.
- Sort with `?sort=created_at` and `?order=desc`.
- Whitelist sortable fields; never interpolate identifiers from query input.
- Use ISO 8601 dates and UTC.

### 8.5 Writes and idempotency

- Use `POST` for creation, `PATCH` for partial update, `PUT` only for full
  replacement.
- State transitions use explicit action endpoints or a validated status field.
- Retryable create/transition operations accept `Idempotency-Key`.
- Responses that trigger side effects must be safe to retry.

### 8.6 Concurrency

Where concurrent edits are expected, resources expose a version or `ETag`.
Updates with a stale version return `409 Conflict`.

### 8.7 Money and quantities

- Money is returned in minor units with a currency code, for example
  `{"amount_minor": 1250, "currency": "USD"}`.
- Quantities are decimal strings or numbers with documented precision; clients
  must not assume binary floating-point precision.

## 9. CORS

CORS origins come from `CORS_ORIGINS`, a comma-separated environment value. The
default local origins are:

```text
http://localhost:3000,http://127.0.0.1:3000
```

Only `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, and `OPTIONS` are allowed. Credentialed
requests are disabled automatically when `*` is configured.

## 10. Local examples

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

## 11. Client implementation notes

- The web client lives in `apps/web/src/services`.
- `apiRequest` adds JSON headers, credentials, CSRF headers, a 10-second timeout,
  request cancellation, and typed error handling.
- Public base URL configuration is `NEXT_PUBLIC_API_URL`.
- Auth screens live under `(auth)` and the protected shell lives at `/app`.
- Catalogue, warehouse, and supplier pages live under `/app/products`,
  `/app/warehouses`, and `/app/suppliers` and use the `/tenants/{tenant_id}`
  service modules.
- The browser-visible health indicator is the only unauthenticated integration.

## 12. Roadmap for API surfaces

| Phase | Surface |
| --- | --- |
| 1 | Authentication, tenant membership, current-user context. **Implemented.** |
| 2 | Products, categories, warehouses, suppliers. **Implemented.** |
| 3 | Inventory levels, movements, reservations, adjustments. |
| 4 | Purchase orders, receiving, supplier performance. |
| 5 | Sales orders, fulfillment, returns. |
| 6 | Analytics read models, summaries, exports. |

Phases 3 onwards are not implemented. Each phase requires an approved design
and its own tests, authorization matrix, and documentation update.
