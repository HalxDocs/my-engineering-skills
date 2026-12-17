---
name: rest-api-design
description: Design HTTP APIs that last - resource modelling, status codes, errors, pagination, validation, versioning, and idempotency.
license: MIT
metadata:
  halx:
    category: api-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [api, rest, http, openapi, versioning, pagination, idempotency, errors]
    last_reviewed: "2026-12-16"
    references:
      - https://www.rfc-editor.org/rfc/rfc9110.html
      - https://www.rfc-editor.org/rfc/rfc9457.html
      - https://spec.openapis.org/oas/latest.html
      - https://owasp.org/API-Security/editions/2023/en/0x11-t10/
---

# REST API Design

## Mission and Scope

Design HTTP APIs that clients can use correctly for years: predictable resource URLs, honest status codes, stable error contracts, safe pagination, strict validation, and a compatibility policy. This is the contract discipline; implementation is covered by language and framework skills.

## When to Use

Use when:

- Adding or changing a public or internal HTTP API.
- Designing a new endpoint, pagination, or error format.
- Reviewing an API for compatibility or security.
- Writing an OpenAPI contract.

When not to use:

- Internal function design (no HTTP contract).
- gRPC-only services (same contract principles, different encoding).
- A throwaway script endpoint nobody else consumes.

## Required Inputs

- Consumers (browser, mobile, partner, internal service) and their needs.
- Resources and operations in the domain.
- Data sensitivity and authentication model.
- Compatibility expectations (who breaks if you change a field?).
- Limits: payload sizes, page sizes, rate limits.

## Workflow

### 1. Model resources

- URLs are nouns: `/v1/orders`, `/v1/orders/{orderId}/items`.
- Use stable, opaque IDs (strings, not sequential integers exposed to clients if enumeration matters).
- Non-CRUD operations: a sub-resource (`POST /orders/{id}/cancel`) or a command resource (`POST /orders/{id}/cancellations`); be consistent across the API.
- Long-running work: `202 Accepted` + `Location: /v1/operations/{id}` with status polling.
- Bulk operations: explicit endpoint with partial-failure semantics and per-item results.
- Keep nesting shallow (<= 2 levels); use query filters instead.

### 2. Use HTTP semantics honestly

| Method | Safe | Idempotent | Use |
| --- | --- | --- | --- |
| GET | yes | yes | Read, cacheable |
| HEAD | yes | yes | Metadata |
| POST | no | no (unless idempotency key) | Create, actions |
| PUT | no | yes | Full replace |
| PATCH | no | not guaranteed | Partial update (define semantics) |
| DELETE | no | yes | Remove (or mark deleted) |

Status codes you must get right:

```text
200 OK            201 Created (+ Location)        202 Accepted (async)
204 No Content    206 Partial Content
301/308 moved     304 Not Modified (ETag)          307 temporary redirect (preserve method)
400 Bad Request (malformed)                       401 Unauthorized (not authenticated)
403 Forbidden (authenticated, not allowed)         404 Not Found (also for existence hiding)
405 Method Not Allowed (+ Allow)                   409 Conflict (state/version)
410 Gone          412 Precondition Failed (If-Match)  415 Unsupported Media Type
422 Unprocessable Content (semantically invalid)   428 Precondition Required
429 Too Many Requests (+ Retry-After)              500 Internal Server Error
502/503/504 upstream/unavailable/timeout
```

Rules: never `200 OK` with an error object; never `500` for a client mistake; `401` includes `WWW-Authenticate`; `403` only when the caller is authenticated and must not learn more; prefer `404` over `403` when resource existence is sensitive.

### 3. Define representations

- JSON, one naming convention everywhere (e.g. camelCase), documented.
- Timestamps: RFC 3339 UTC (`2026-12-16T10:00:00Z`).
- Money: string decimal or integer minor units + currency; never float.
- IDs: strings; document opacity.
- Enums: additive by default; clients must tolerate unknown values.
- Null vs absent: define it; prefer absent for "not set" and document nullable fields.
- Top-level resource objects (not bare arrays) so you can add metadata later: `{ "items": [...], "nextCursor": "..." }`.
- Field naming and shape stability are part of the contract.

### 4. Error contract (RFC 9457 style)

```json
{
  "type": "https://api.example.com/errors/insufficient-funds",
  "title": "Insufficient funds",
  "status": 422,
  "detail": "Account 123 has 40.00, transfer requires 100.00.",
  "instance": "/v1/transfers/0192...",
  "code": "INSUFFICIENT_FUNDS",
  "fields": [
    { "name": "amount", "reason": "exceeds available balance" }
  ]
}
```

Rules: stable machine `code`, human `title`/`detail`, field-level errors, correlation id in the body or header, never stack traces or SQL errors. Document the error catalogue.

### 5. Pagination and filtering

| Style | Good | Bad |
| --- | --- | --- |
| Offset/limit | Small admin lists, jump-to-page | Large or changing datasets (drift, expensive OFFSET) |
| Cursor | Feeds, large tables, real-time data | No random access |

Cursor rules: opaque token encoding the sort key + tiebreaker (id); stable sort order; `limit` bounded (e.g. 1-200); return `nextCursor: null` at the end; document the sort. Prefer keyset SQL (`WHERE (created_at, id) < ($1, $2)`).

Filtering: allowlist fields and operators, index-backed, reject unknown parameters (400) or ignore them explicitly. Sorting: allowlist. Never interpolate parameter names into SQL.

### 6. Validate strictly

- Reject malformed JSON, wrong content type (`415`), oversized bodies (`413`), unknown fields where forward compatibility is not required.
- Bound every array and string length.
- Validate enums against a known set but tolerate unknown values on read.
- Return all field errors at once (422) with machine codes.

### 7. Version and evolve

- Major version in the URL (`/v1`) is the simplest, most observable policy; header versioning is an alternative with its own pains.
- Backward-compatible changes do not need a version: adding optional response fields, new endpoints, new enum values (if clients tolerate), relaxing validation.
- Breaking: removing/renaming fields, changing types, tightening validation, changing semantics, new required parameters.
- Deprecation: announce, mark in docs and OpenAPI (`deprecated: true`), send `Deprecation`/`Sunset` headers, keep a documented window (e.g. 12 months for partners), provide migration guidance, monitor old-version usage before switching off.

### 8. Idempotency for unsafe operations

`Idempotency-Key` header on POST/PATCH (payments, creates). Server stores key -> response for a TTL, scoped to the caller, fingerprinting the request. Retries replay the stored response. See `idempotency-and-exactly-once`.

### 9. Cryptographic and caching headers

- `ETag` + `If-None-Match` -> `304` for reads; `If-Match` -> `412` for optimistic concurrency on writes.
- `Cache-Control: private, no-store` for user data; `public, max-age` for static content.
- `Vary` on relevant headers.
- Security headers for browser-facing APIs (CORS explicit allowlist, no wildcard with credentials).

### 10. Contract-first

Write or generate OpenAPI, review it as the contract, test the implementation against it (Schemathesis/Dredd-style), generate clients, and keep it in the repo. The document and the server must not drift.

## Decision Checklist for a New Endpoint

```markdown
- Method + path:
- Authn required? Authz rule?
- Request schema (bounded):
- Response 2xx schema:
- Errors (with codes):
- Idempotent? Key?
- Pagination/filtering:
- Cacheable? ETag?
- Rate limited? Limits?
- Backward-compatible with existing clients?
- OpenAPI updated? Contract test?
```

## Decision Guide

| Question | Rule |
| --- | --- |
| PUT or PATCH? | PUT for full replacement; PATCH with documented merge semantics (JSON Merge Patch or JSON Patch). |
| POST action or new resource? | Prefer a command sub-resource with a noun; stay consistent. |
| 400 or 422? | 400 malformed syntax; 422 well-formed but semantically invalid. |
| 403 or 404? | 403 when the caller is allowed to know the resource exists; 404 otherwise. |
| Offset or cursor? | Cursor by default for large/ordered data. |
| Version bump? | Only for breaking changes; document them. |
| Async? | 202 + operation resource when work exceeds a request budget. |
| Expose internal IDs? | Opaque public IDs; map internally. |

## Verification

- OpenAPI matches implementation (contract test in CI).
- Status/error matrix tested per endpoint (including 401/403/404/409/422/429).
- Pagination stable under inserts/deletes (test).
- Size/field limits enforced (test with max payloads).
- Idempotency key replays the same response.
- Compatibility check: old client fixtures still pass against the new server.
- No sensitive data in errors or logs.
- Rate limits and `Retry-After` verified.

## Common Mistakes

- Verbs in URLs (`/getOrders`) or inconsistent action styles.
- `200` with `{ "error": ... }`.
- Leaking stack traces/SQL in errors.
- Different error shapes per endpoint.
- Offset pagination on big tables.
- Unbounded page size or array fields.
- Breaking changes without a version/deprecation.
- Missing `Location` on `201`.
- `401` vs `403` confusion; `500` for validation.
- Top-level arrays (no room to extend).
- Trusting `Content-Type` without checking, or parsing JSON without a size limit.
- IDs enumerable where that matters.
- No idempotency on payment-like POSTs.

## Security Considerations

- Enforce authentication on every endpoint (default deny) and object-level authorization (BOLA/IDOR is the top API risk) - never rely on the URL alone.
- Bound request bodies, headers, arrays, and query parameters.
- Reject unexpected content types; parse strictly.
- Rate limit by identity and IP; return 429 with `Retry-After`.
- CORS: explicit origins, no `*` with credentials.
- Never accept secrets in URLs (logs, referrers) - use headers.
- Validate URLs supplied by clients before fetching (SSRF).
- Avoid verbose errors that reveal internals or existence.
- Cache only what is safe; `no-store` for user data.
- Log request ids and status, not bodies with PII/tokens.

## Deliverables

- OpenAPI contract with examples and error catalogue.
- Endpoint design checklist per route.
- Pagination/filtering/versioning policy.
- Idempotency and caching headers.
- Contract and negative tests.

## Completion Criteria

- [ ] Resources and operations consistently modelled.
- [ ] Status codes and headers semantically correct.
- [ ] Representation conventions documented.
- [ ] Error contract stable and machine-readable.
- [ ] Pagination bounded, stable, and documented.
- [ ] Validation strict with bounded inputs.
- [ ] Versioning and deprecation policy applied.
- [ ] Idempotency for unsafe retryable operations.
- [ ] OpenAPI updated and contract-tested.
- [ ] Authn/authz and rate limits in place.
