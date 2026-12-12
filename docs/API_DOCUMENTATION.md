# API Documentation

## 1. Status

The API is in its initialization phase. The only available endpoint is a
liveness health check. Authentication, tenant resolution, and business resources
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
| `400` | Invalid application request. |
| `401` | Authentication required (future). |
| `403` | Authenticated but not permitted (future). |
| `404` | Resource or route not found. |
| `409` | State conflict or duplicate resource (future). |
| `422` | Request validation failed. |
| `429` | Rate limited (future). |
| `500` | Unexpected server error. |

## 5. Versioning

- The URL major version is `/api/v1`.
- Additive, backward-compatible fields do not require a version bump.
- Breaking changes require `/api/v2` and an overlap period.
- Deprecations will be documented with a sunset date and response headers before
  removal.

## 6. Future API conventions

These conventions apply when business endpoints are introduced.

### 6.1 Tenant context

Tenant identity must come from a verified authenticated membership, not from
request data. `X-Tenant-ID` is reserved for future routing/context negotiation
only after authentication is implemented. A raw header must never be trusted as
proof of tenant access.

### 6.2 Resources and actions

- Use plural, lower-kebab-case resource paths: `/products`, `/warehouses`,
  `/sales-orders`.
- Use subresources for ownership: `/warehouses/{id}/inventory-levels`.
- Use explicit action subresources for state transitions that are not simple
  CRUD: `/sales-orders/{id}/cancel`, `/purchase-orders/{id}/receive`.
- Do not encode verbs in collection names.

### 6.3 Pagination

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

### 6.4 Filtering and sorting

- Filter with explicit query parameters: `?status=active&warehouse_id=<uuid>`.
- Sort with `?sort=created_at` and `?order=desc`.
- Whitelist sortable fields; never interpolate identifiers from query input.
- Use ISO 8601 dates and UTC.

### 6.5 Writes and idempotency

- Use `POST` for creation, `PATCH` for partial update, `PUT` only for full
  replacement.
- State transitions use explicit action endpoints or a validated status field.
- Retryable create/transition operations accept `Idempotency-Key`.
- Responses that trigger side effects must be safe to retry.

### 6.6 Concurrency

Where concurrent edits are expected, resources expose a version or `ETag`.
Updates with a stale version return `409 Conflict`.

### 6.7 Money and quantities

- Money is returned in minor units with a currency code, for example
  `{"amount_minor": 1250, "currency": "USD"}`.
- Quantities are decimal strings or numbers with documented precision; clients
  must not assume binary floating-point precision.

## 7. CORS

CORS origins come from `CORS_ORIGINS`, a comma-separated environment value. The
default local origins are:

```text
http://localhost:3000,http://127.0.0.1:3000
```

Only `GET`, `POST`, `PUT`, `PATCH`, `DELETE`, and `OPTIONS` are allowed. Credentialed
requests are disabled automatically when `*` is configured.

## 8. Local examples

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

## 9. Client implementation notes

- The web client lives in `apps/web/src/services`.
- `apiRequest` adds JSON headers, a 10-second timeout, request cancellation, and
  typed error handling.
- Public base URL configuration is `NEXT_PUBLIC_API_URL`.
- The browser-visible health indicator is the only current integration.

## 10. Roadmap for API surfaces

| Phase | Surface |
| --- | --- |
| 1 | Authentication, tenant membership, current-user context. |
| 2 | Products, categories, warehouses, suppliers. |
| 3 | Inventory levels, movements, reservations, adjustments. |
| 4 | Purchase orders, receiving, supplier performance. |
| 5 | Sales orders, fulfillment, returns. |
| 6 | Analytics read models, summaries, exports. |

No endpoint in these phases is implemented yet. Each phase requires an approved
design and its own tests, authorization matrix, and documentation update.
