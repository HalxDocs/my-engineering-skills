# Security Standard

> Non-negotiable baseline. Teams may be stricter; they may not be looser without a documented, owner-approved exception.

## Non-Negotiables

1. **Authorization per object**, server-side, derived from the authenticated identity - never from client-supplied tenant/role fields.
2. **Parameterized queries** and context-appropriate output encoding. No string-built SQL, shell, HTML, or file paths from input.
3. **Secrets** from a secret manager or environment - never in code, images, logs, issues, or chat. Short-lived/workload identity preferred.
4. **TLS** for all network traffic; certificate verification never disabled.
5. **Dependency review** on addition; lockfiles committed; automated vulnerability scanning in CI.
6. **Authentication** through vetted libraries/IdP - no home-grown crypto or auth protocols.
7. **Deny by default** at every trust boundary (routes, tools, network, cloud IAM).
8. **Bounded input** (body size, array length, string length, timeouts, concurrency).
9. **No sensitive data in logs** (tokens, passwords, cookies, PII).
10. **Threat model** for anything touching auth, money, PII, files, uploads, or the public internet.

## Change Requirements

| Change type | Required evidence |
| --- | --- |
| Auth/authz | Cross-tenant/role test matrix; security review |
| New dependency | Justification, license, maintenance, scan |
| Secrets/config | Secret manager reference; no plaintext in repo |
| Public endpoint | Rate limit, input validation, authn; abuse cases |
| Data model with PII | Classification, retention, deletion path, encryption |
| CI/CD change | Least-privilege permissions, pinned actions, review |
| Container/deploy | Digest-pinned, signed, non-root (see container security) |

## Vulnerability Handling

- Dependabot/advisory: critical/high patched within the agreed SLA (e.g. 7 days), medium 30, low next release.
- Unpatched critical with no fix: mitigate (disable feature, WAF rule as defense-in-depth only), document, monitor.
- Never disable a security control to make CI pass.

## Disclosure

Report privately per `SECURITY.md`. Do not open public issues for exploitable findings.

## Exceptions

Record in the risk register: what, why, compensating controls, owner, expiry. An exception without an expiry is a permanent weakness.

## Review Checklist

- [ ] Every new endpoint authorizes the object and its parents
- [ ] Untrusted input validated and bounded
- [ ] Secrets not exposed anywhere in the diff
- [ ] Errors do not leak internals
- [ ] Tests include negative/security cases
- [ ] Dependencies audited
