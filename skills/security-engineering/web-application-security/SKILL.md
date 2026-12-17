---
name: web-application-security
description: Defend web apps and APIs against the OWASP Top 10 - access control, injection, XSS, CSRF, SSRF, headers, uploads, and logging.
license: MIT
metadata:
  halx:
    category: security-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [security, owasp, web, api, xss, csrf, ssrf, injection, access-control, headers]
    last_reviewed: "2026-12-16"
    references:
      - https://owasp.org/Top10/
      - https://owasp.org/API-Security/editions/2023/en/0x11-t10/
      - https://cheatsheetseries.owasp.org/
---

# Web Application Security

## Mission and Scope

Build and review web applications and APIs so the OWASP Top 10 classes are prevented by design, not by luck: server-side authorization, context-aware output encoding, parameterized everything, safe defaults, and security logging. Language-agnostic; pair with `go-security`, `authentication-and-sessions`, and `authorization-and-multi-tenancy`.

## When to Use

Use when:

- Building or reviewing any HTTP application or API.
- Adding uploads, redirects, URL fetching, templates, rich text, or admin surfaces.
- Preparing for a security review or pentest.
- Triaging a scanner finding.

When not to use:

- Pure cryptography design - use crypto guidance and vetted libraries.
- Infrastructure/cloud IAM policy - cloud security skills.
- A live incident - contain first.

## Required Inputs

- Application architecture, entry points, and trust boundaries.
- Data classification and auth model.
- Framework and versions.
- Existing scanner/SAST/DAST results.
- Deployment (TLS termination, CDN, WAF - never as the only control).

## The OWASP Top 10 (2021) as Controls

| Risk | Concrete controls | How to test |
| --- | --- | --- |
| A01 Broken Access Control | Deny by default; authorize every object server-side; tenant from identity; no directory listing; CORS locked | Cross-tenant/IDOR matrix tests |
| A02 Cryptographic Failures | TLS everywhere; modern KDFs; no custom crypto; no secrets in code; encrypt sensitive data at rest | Config review, secret scan, TLS scan |
| A03 Injection | Parameterized SQL; no shell with input; context-aware output encoding; allowlist identifiers | Fuzzing, payload tests, SAST |
| A04 Insecure Design | Threat model; business-logic abuse cases; limits | Abuse-case tests |
| A05 Security Misconfiguration | Hardened defaults, no debug in prod, headers, least privilege, no default creds | Config review, header check |
| A06 Vulnerable Components | Lockfiles, audits, patching, SBOM | Dependency scan |
| A07 Auth Failures | Strong auth, sessions, MFA, rate limits, no enumeration | Auth matrix tests |
| A08 Integrity Failures | Signed artifacts, trusted CI, safe deserialization | Supply-chain review |
| A09 Logging Failures | Security events logged, monitored, alerted; no PII | Log inspection, alert test |
| A10 SSRF | Allowlist egress, no raw URL fetch, metadata IPs blocked | SSRF payload tests |

API-specific (OWASP API Top 10 2023): BOLA (object-level authz), broken authentication, broken object property-level authorization (mass assignment), unrestricted resource consumption, broken function-level authorization, unrestricted business flow access, SSRF, misconfiguration, improper inventory management, unsafe API consumption.

## Deep Dives

### Access control

```text
Every request: authenticate -> resolve tenant -> authorize (subject, action, resource)
Never: trust role/tenant from body/header; check only the route; rely on hidden UI.
```

- IDOR test: user A's session with user B's resource id -> 404/403, not data.
- Nested resources: verify the whole parent chain.
- Mass assignment: bind only allowlisted fields (`tenant_id`, `role`, `is_admin` are never client-settable).
- Function-level: admin routes must enforce admin, not just hide the link.

### Injection

- SQL: placeholders; identifiers from allowlists.
- Shell: `exec.Command` with args, never `sh -c` with input; `--` before user args.
- Templates: auto-escaping (`html/template`), never `text/template` for HTML.
- HTML: encode by context (element, attribute, JS, URL, CSS). Use framework escaping; avoid `innerHTML` with untrusted data; sanitize rich text with a maintained library on the server.
- Headers: never interpolate input into `Location`, `Set-Cookie`, or custom headers.
- Log injection: structured fields, sanitize newlines.
- LDAP/XPath/NoSQL: parameterize or allowlist.
- Deserialization: never deserialize untrusted native objects (Java serialization, Python pickle, PHP unserialize); use JSON with schema validation.

### XSS (the practical rules)

```text
Server-rendered: escape at output by context; template autoescape on.
Rich text: sanitize with an allowlist library (server-side), then render.
Client-side: textContent, not innerHTML; framework escaping understood.
CSP: default-src 'self'; no 'unsafe-inline' where avoidable; nonces for scripts.
```

Stored XSS is the one that persists - test every field that is later rendered (profile names, comments, filenames).

### CSRF

Cookie-authenticated state-changing requests need `SameSite=Lax/Strict` plus a token (double-submit or synchronizer) or an `Origin` check. Bearer-token APIs not using cookies are not CSRF-prone (but XSS steals tokens - separate problem).

### SSRF

Any server-side fetch of a user-supplied URL is dangerous: cloud metadata (`169.254.169.254`), localhost, internal RFC1918 ranges, `file://`, redirects to internal hosts, DNS rebinding.

Controls: scheme allowlist (https), destination allowlist, resolve and check the IP at connect time (re-check after redirects), disable redirects or re-validate, no raw response proxying, egress proxy with allowlist. Never let the client choose arbitrary hosts for webhooks/images in high-risk environments without these.

### File uploads

Allowlist types by content sniffing (not extension), re-encode images, generate filenames, store outside the web root or in object storage, serve with `Content-Disposition: attachment` and `X-Content-Type-Options: nosniff`, cap size, scan malware, isolate tenants by key, never execute uploaded content.

### Security headers (browser apps)

```http
Content-Security-Policy: default-src 'self'; script-src 'self' 'nonce-...'; object-src 'none'; frame-ancestors 'none'
Strict-Transport-Security: max-age=31536000; includeSubDomains
X-Content-Type-Options: nosniff
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: camera=(), microphone=(), geolocation=()
Cross-Origin-Opener-Policy: same-origin
```

CORS: explicit origins, no `*` with credentials, no reflecting `Origin` blindly.

### Logging and monitoring (A09)

Log auth events, access-control denials, admin actions, input validation failures (aggregated), and integrity errors - with request id, actor, tenant, action, result - without secrets/PII. Alert on spikes and on specific high-risk events. Test that a simulated attack produces a log and an alert.

## Workflow

1. Threat model (see `threat-modelling`) -> identify the top risks.
2. Secure defaults: framework settings, headers, auth middleware, deny-by-default routing.
3. Encode/parameterize at every sink; validate at every boundary.
4. Authorization on every object operation; tenant from identity.
5. Dependencies pinned and audited; no unsafe deserialization.
6. Security logging with alerts.
7. Verify: SAST, dependency scan, secret scan, DAST/fuzzing, authz matrix, manual review of high-risk surfaces.
8. Pentest/external review before high-stakes launches.

## Verification

- Authz matrix (anonymous/user/other tenant/admin) passes for every route, including writes and nested resources.
- Injection payload set (SQLi/XSS/SSRF/traversal) tested against every input.
- Upload tests (polyglot file, huge file, SVG with script, wrong tenant).
- Headers present; CSP has no unsafe-inline for scripts.
- Scanner findings triaged with evidence.
- Simulated attack produces logs and alerts.
- No secrets in JS bundles or repo (scan).
- Rate limits on auth and expensive endpoints.

## Common Mistakes

- **Client-side validation only.**
- **Relying on the WAF** as the control.
- **Blacklist sanitization** instead of allowlist + context encoding.
- **Homegrown crypto** or MD5 password hashing.
- **Verbose errors** with stack traces in production.
- **Secrets in frontend bundles** or source maps.
- **IDOR** on nested resources.
- **Missing authorization on WebSocket/queue/admin paths.**
- **`innerHTML` with user data.**
- **Open redirects** (`?next=` without allowlist).
- **Deserialization of untrusted data.**
- **Debug endpoints enabled in production.**
- **No `nosniff`/CSP**.
- **Logging tokens/passwords.**
- **Unbounded uploads/requests.**

## Security Considerations

This skill *is* the security guidance; the meta-rules: defense in depth (never one control), fail closed, least privilege, and treat all input as hostile (headers, cookies, filenames, JSON, XML, uploaded content, third-party responses). Never include real secrets in examples. When demonstrating a vulnerability, label it unsafe and show the fix.

## Deliverables

- Top-risk list from the threat model with controls.
- Secure configuration baseline (headers, CORS, cookies, error handling).
- Sink-by-sink encoding/parameterization review.
- Authorization test matrix.
- Upload/SSRF/redirect hardening.
- Security logging and alerts.
- Verification evidence (scans, tests, manual review).

## Completion Criteria

- [ ] Authorization enforced per object; cross-tenant tests pass.
- [ ] All sinks parameterized/encoded; no string-built SQL/shell/HTML.
- [ ] XSS/CSRF/SSRF/traversal/upload controls implemented and tested.
- [ ] Secrets out of code and bundles; dependencies audited.
- [ ] Security headers and CORS configured.
- [ ] Debug/default credentials off; errors non-verbose.
- [ ] Security events logged and alerted, no PII.
- [ ] Rate limiting on auth and costly endpoints.
- [ ] Scanner findings triaged; high-risk flows reviewed.
