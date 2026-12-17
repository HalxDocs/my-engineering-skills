# API Standard

## Contract

- Every public API has an OpenAPI (or protobuf) contract in the repository, reviewed like code.
- Contract-first where practical; if generated from code, generation is part of CI.
- Contract tests verify the implementation matches the document.

## URLs and Methods

- `/v1/<resource>` plural nouns; hierarchy for ownership, query params for filters.
- Major version in the path by default; document any other scheme.
- Methods follow HTTP semantics: GET safe, PUT/DELETE idempotent, POST for create/actions.
- Long-running work: `202 Accepted` + operation resource.

## Requests

- JSON, one naming convention, RFC 3339 UTC timestamps, money as string/integer minor units (never float).
- Bounded sizes (body, arrays, page size), strict validation, unknown fields rejected where forward compatibility is not required.
- Idempotency-Key for retryable unsafe operations.
- Content-Type validated; `415` otherwise.

## Responses

- Correct status codes: `201` + Location, `204`, `400` malformed, `401` unauthenticated, `403` forbidden, `404` not found, `409` conflict, `412` precondition, `422` semantic, `429` with Retry-After, `5xx` server.
- No `200` with an error payload.
- Error format consistent across all endpoints (e.g. RFC 9457 problem details) with a stable machine `code`, human `title`/`detail`, field errors, and no internal details.
- List responses: object with `items` + pagination (`nextCursor`), never a bare array.
- Cursor pagination for large/ordered data; bounded `limit`; stable sort documented.

## Security

- Authentication on every endpoint by default; object-level authorization enforced server-side.
- Rate limits documented and returned in headers; input validated; no secrets in URLs.
- CORS explicit allowlist; no wildcard with credentials.

## Compatibility and Deprecation

- Additive changes are compatible: new optional fields, endpoints, enum values (clients must tolerate unknown).
- Breaking: removal/rename/type change/tightened validation - requires a new major version.
- Deprecation: announce in the contract (`deprecated: true`), `Deprecation`/`Sunset` headers, migration guide, documented window, usage monitoring before removal.

## Observability

Request id, structured access logs (no bodies), RED metrics per route template, trace propagation.

## Checklist

- [ ] Contract committed and contract-tested
- [ ] Status/error matrix tested
- [ ] Authn + object authz tested
- [ ] Limits, pagination, idempotency
- [ ] Versioning/compat policy applied
- [ ] Rate limit and CORS
