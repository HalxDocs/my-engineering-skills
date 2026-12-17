---
name: api-security-review
description: Review an API for security - endpoint inventory, object-level authz, injection, rate limits, token handling, and findings with retests.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, security, api, owasp-api-top-10, authorization, review, penetration-test]
    last_reviewed: "2026-12-16"
    references:
      - https://owasp.org/API-Security/editions/2023/en/0x11-t10/
      - https://cheatsheetseries.owasp.org/cheatsheets/REST_Security_Cheat_Sheet.html
---

# API Security Review Playbook

## Purpose

Assess an HTTP/gRPC API for exploitable weaknesses before launch or after a significant change: enumerate what is exposed, test authorization per object, check input/output handling and resource limits, and leave a prioritized findings list with evidence and retests.

## When to Use

Use for:

- A new public or partner API.
- Any change to authn/authz, tenancy, uploads, or data exposure.
- Before a pentest or after a report.
- An API touching money, PII, or admin capability.
- Periodic review of a high-risk API.

When not to use:

- A purely internal function (no HTTP surface).
- A live incident - contain first.
- A full infrastructure pentest (different scope) - this is API-focused.

## Roles

| Role | Responsibility |
| --- | --- |
| Reviewer | Runs the review, writes findings |
| Service owner | Context, staging access, fixes |
| Security lead | Severity calibration, acceptance of risk |
| Data owner | Classification and retention questions |

## Required Information

```text
- OpenAPI/gRPC contract and route inventory (including deprecated and admin routes)
- Authn model (session/JWT/API key/mTLS) and authz model (roles/tenants)
- Threat model and data classification
- Deployment topology (public/internal/admin ports)
- Staging environment with representative data (synthetic!)
- Existing scanner output (SAST/DAST/dependency)
```

## Procedure

### 1. Build the endpoint inventory

Every route: method, path, authn required, who may call it, data in/out, rate limit, side effects. Include hidden/admin/internal/debug/legacy routes - the forgotten ones are the common breach path.

### 2. Create the access matrix

For each endpoint: anonymous, user A, user B (other tenant), admin A, admin B, disabled user, expired token. Expected result per cell. This becomes the test plan.

### 3. Test object-level authorization (the #1 risk)

For every endpoint that takes an identifier: call it with A's identity and B's object id (read, update, delete, nested paths). Expect 404/403, never data. Also try:
- Changing tenant/org id in the body/query/path.
- Mass assignment: send `role`, `tenant_id`, `is_admin`, `owner_id` fields.
- Nested resources where only the leaf id is checked.
- GraphQL: querying fields of other objects, batching, introspection in prod.

### 4. Test function-level authorization

- Admin/internal endpoints called by a normal user.
- HTTP method override / verb tampering.
- Forced browsing to undocumented routes.
- gRPC: calling methods not exposed by the UI.

### 5. Test authentication and token handling

- Expiry, signature, algorithm pinning (`none`), audience/issuer.
- Revocation (logout, password change, admin disable).
- Refresh rotation and reuse detection.
- Session fixation, cookie flags, CSRF on cookie-authenticated endpoints.
- API key scopes, rotation, leakage in URLs.

### 6. Test input handling

- Injection: SQL, NoSQL, command, template, header, log; send payloads through every parameter (path/query/body/headers/files).
- Deserialization of untrusted data; XML external entities.
- File upload: type/content, size, filename, storage location, served headers.
- SSRF: URL fields, webhooks, image fetch, PDF generators - target metadata/localhost/internal ranges.
- Path traversal, open redirects.
- Oversized payloads, deeply nested JSON, huge arrays (DoS).
- Unicode/canonicalization tricks in authz checks.

### 7. Test resource limits

- Rate limits per identity/IP/tenant; `429` with `Retry-After`.
- Expensive endpoints (search, export, report) without caps.
- Unbounded pagination, concurrency, file size, queue growth.
- Account-level quotas.

### 8. Test output and data exposure

- Over-fetching: fields the caller should not see (PII, internal ids, tokens).
- Verbose errors with stack traces/SQL.
- CORS: wildcard with credentials, reflecting origins.
- Cache headers on private data.
- Tenant data in exports/logs.

### 9. Test the deployment surface

- Debug/actuator/pprof/metrics endpoints exposed.
- Default credentials, directory listing.
- TLS configuration, HSTS.
- Admin API on the public interface.

### 10. Record findings

```markdown
| # | Finding | Severity | Endpoint | Evidence | Owner | Status |
| F1 | IDOR on GET /v1/invoices/{id} | Critical | ... | A's token returned B's invoice (curl + response) | | Open |
```

Severity: Critical (cross-tenant data, auth bypass, RCE), High (privilege escalation, stored XSS, SSRF to metadata), Medium (DoS, info leak), Low (hardening). Include reproduction commands with synthetic data.

### 11. Remediate and retest

Each finding gets a fix, an owner, a due date, and a retest with the same evidence method. Critical/high findings block launch unless the security lead accepts the risk in writing.

## Decision Points

| Decision | Rule |
| --- | --- |
| Launch or block? | Block on Critical/High unmitigated. |
| Accept risk? | Only the security lead or accountable owner, in writing, with expiry. |
| Is it a real finding? | Reproduce with a clean request; do not report scanner guesses. |
| Pentest now? | External review for high-value APIs before major launches. |
| Test in prod? | Read-only, non-destructive probes; destructive tests only in staging. |
| False positive from DAST? | Triage with evidence, document the dismissal. |

## Safety Considerations

- Test only environments you are authorized to test; never destructive payloads against production.
- Rate-limit your own probing; do not cause a DoS while testing for a DoS.
- Use synthetic accounts and data; never exfiltrate real customer data as "proof" - use a marker row you created.
- Coordinate with the owner and on-call before testing a shared staging environment.
- If you find an active compromise, stop and switch to `security-incident-response`.

## Escalation

Escalate to the security lead for critical findings, to the service owner for fixes, to counsel/data owner for exposed PII, and to the IC if testing reveals an active incident.

## Deliverables

- Endpoint inventory and access matrix.
- Findings with severity, evidence, and retests.
- Risk acceptance records.
- Hardening recommendations.
- Updated threat model.

## Completion Criteria

- [ ] Every endpoint inventoried, including admin/internal/debug.
- [ ] Access matrix executed for reads, writes, and nested resources.
- [ ] Object- and function-level authz verified.
- [ ] Token/session handling verified.
- [ ] Injection/SSRF/upload/traversal tested.
- [ ] Rate limits and resource bounds verified.
- [ ] Findings prioritized, fixed, retested.
- [ ] No Critical/High unmitigated at launch.
- [ ] Threat model updated.

## Failure Modes and Anti-Patterns

- Testing only the documented happy-path endpoints.
- Trusting the UI to enforce authorization.
- Testing with one tenant only.
- Reporting scanner output without reproduction.
- Blocking the release forever instead of prioritized fixes.
- Testing production destructively.
- Ignoring admin and deprecated routes.
- Accepting a risk silently.
- Retesting with a different method than the original finding.
- Findings without evidence (unactionable for the owner).

## Security Considerations

Review artifacts (inventory, findings, curl commands) describe exploitable weaknesses: keep them private to the team, use synthetic data, and never paste real tokens or customer records. Share a redacted summary with stakeholders. Fix critical findings before wider distribution of the report.

## Verification

- Every endpoint in the inventory was tested and its matrix row completed.
- Each finding is reproducible with the documented request and synthetic data.
- Fixed findings were retested with the same method and now fail closed.
- No Critical or High finding remains open without a written risk acceptance.
- Rate limits and body limits were exercised, not just read.
- Scanner findings were triaged (reproduced or dismissed with evidence).
