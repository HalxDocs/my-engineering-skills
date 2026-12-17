---
name: go-security
description: Harden Go code - input validation, injection prevention, authn/authz, crypto, secrets, SSRF, file paths, and dependencies.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, security, injection, authentication, cryptography, ssrf, path-traversal, supply-chain]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/doc/security/
      - https://go.dev/doc/security/best-practices
      - https://owasp.org/www-project-top-ten/
      - https://pkg.go.dev/os#Root
---

# Go Security

## Mission and Scope

Write Go that fails safe: validate untrusted input at the boundary, neutralize every dangerous sink, enforce authorization server-side, use the standard crypto correctly, keep secrets out of code and logs, and verify with tooling plus adversarial tests.

Covers application-level security in Go code and libraries. Infrastructure, IAM policy, and incident handling belong to their own skills.

## When to Use

Use when:

- Writing or reviewing code that handles user input, files, URLs, auth, or crypto.
- Adding an endpoint, upload, webhook, CLI that shells out, or admin surface.
- Auditing dependencies or a suspicious code path.
- Preparing a security-sensitive change for review.

When not to use:

- Designing the overall threat model - start with the security-review playbook, then return here.
- Infrastructure/IAM questions - cloud security skills.
- You found a live vulnerability - follow the private disclosure process first.

## Required Inputs

- Trust boundaries: which inputs come from users, networks, files, or third parties.
- Data classification (public/internal/confidential/PII/regulated).
- Auth model and identity source.
- Go version (some protections, like `os.Root`, are recent).
- Deployment context (TLS termination, proxies, sandboxes).

## Workflow

### 1. Enumerate sources and sinks

Sources: request params/body/headers/cookies, files, env, database content (which may itself be attacker-influenced), queue messages, third-party responses, CLI args.

Sinks: SQL, shell, filesystem, HTML/templates, redirects, outbound HTTP (SSRF), deserialization, logging, crypto operations, `unsafe`.

For each source→sink path, decide the control: validate, encode, parameterize, allowlist, or authorize.

### 2. Validate at the boundary

- Enforce type, length, format, range, and charset; reject by default (allowlist over denylist).
- Bound sizes before decoding (`http.MaxBytesReader`).
- Decode into typed structs; validate after decode; reject unknown fields (`json.Decoder.DisallowUnknownFields`) where appropriate.
- Normalize (Unicode, paths, case) *before* validating, and validate the normalized form.
- Return generic errors to clients; keep details in logs.

### 3. Neutralize each sink

| Sink | Rule |
| --- | --- |
| SQL | Placeholders (`$1`, `?`); never concatenate values. Identifiers from an allowlist. |
| Shell | `exec.Command(name, args...)`; never `sh -c` with input. Use `--` before user arguments. |
| Filesystem | Resolve under a base and verify containment; prefer `os.Root` (Go 1.24+). |
| HTML | `html/template` auto-escapes; never `text/template` for HTML. `template.HTML` only for trusted sanitized content. |
| Redirects | Allowlist relative or known hosts; never reflect user input into `Location` blindly. |
| Outbound HTTP | SSRF controls (below). |
| Logs | Structured fields; never raw user input as the format string (`log.Printf(userInput)`) - log injection. |
| Regex | Compile static patterns; for user patterns use `regexp` with length limits (ReDoS). |
| XML | `encoding/xml` does not resolve external entities by default - keep it that way. |
| `unsafe` / cgo | Justify, minimize, review hard. |

### 4. Authentication and authorization

- Authenticate in middleware; **authorize per operation and per resource** in the handler/service. "Logged in" is not "allowed".
- Never trust role/tenant/user IDs from the client - derive them from the verified identity.
- JWT validation: pin the accepted algorithm (reject `none` and algorithm confusion), verify signature, `exp`, `nbf`, `iss`, `aud`; rotate keys; keep tokens short-lived; store them where XSS cannot reach (HttpOnly cookie) or in memory.
- Sessions: random 256-bit IDs from `crypto/rand`, HttpOnly + Secure + SameSite cookies, rotate on login/privilege change, expire server-side, revoke.
- Passwords: `bcrypt`/`scrypt`/`argon2id` with current parameters; constant-time comparison; no MD5/SHA-1/SHA-256 alone.
- CSRF: SameSite plus a token for state-changing cookie-authenticated requests.
- Multi-tenant: enforce tenant scoping in every query or with row-level security; test cross-tenant access.

### 5. Cryptography with the standard library

- Randomness: `crypto/rand` only (never `math/rand` for anything security-relevant).
- TLS: `tls.Config{MinVersion: tls.VersionTLS12}` (prefer 1.3), proper certificates, verify hostnames.
- Symmetric encryption: AES-GCM with a fresh random nonce per message and a managed key; never reuse a nonce.
- Hashing for integrity: SHA-256. For passwords: argon2id/bcrypt, not a hash function.
- Constant-time comparison for secrets: `crypto/subtle.ConstantTimeCompare`.
- Do not invent crypto protocols. Use vetted libraries (`golang.org/x/crypto`) and standard constructions.

### 6. SSRF: outbound requests driven by users

- Allowlist schemes (https only) and hosts where possible.
- Resolve DNS and reject private/loopback/link-local/metadata ranges (169.254.169.254, ::1, 10/8, 172.16/12, 192.168/16, fc00::/7) at connect time - re-check after resolution and on redirects.
- Cap redirects, timeouts, and response size.
- Do not forward raw headers (especially auth) to arbitrary hosts.
- Prefer egress proxies with allowlists for high-risk environments.

### 7. Verified helpers

This package compiles with `go vet` in the repository's validation (Go 1.24+ for `os.Root`):

```go
package secure

import (
	"crypto/rand"
	"crypto/subtle"
	"encoding/base64"
	"errors"
	"fmt"
	"os"
	"path/filepath"
	"strings"
)

// NewToken returns a 256-bit URL-safe random token.
func NewToken() (string, error) {
	b := make([]byte, 32)
	if _, err := rand.Read(b); err != nil {
		return "", fmt.Errorf("generate token: %w", err)
	}
	return base64.RawURLEncoding.EncodeToString(b), nil
}

// EqualSecret compares secrets without leaking length-prefix timing.
func EqualSecret(got, want string) bool {
	return subtle.ConstantTimeCompare([]byte(got), []byte(want)) == 1
}

// ResolveWithin joins userPath under base and rejects traversal.
// Note: it does not stop symlinks inside base from pointing outside.
func ResolveWithin(base, userPath string) (string, error) {
	clean := filepath.Clean(userPath)
	if !filepath.IsLocal(clean) {
		return "", errors.New("path escapes base directory")
	}
	full := filepath.Join(base, clean)
	rel, err := filepath.Rel(base, full)
	if err != nil || strings.HasPrefix(rel, "..") {
		return "", errors.New("path escapes base directory")
	}
	return full, nil
}

// OpenWithin opens a file under base, refusing traversal and symlink escapes
// (requires Go 1.24+).
func OpenWithin(base, userPath string) (*os.File, error) {
	root, err := os.OpenRoot(base)
	if err != nil {
		return nil, fmt.Errorf("open root: %w", err)
	}
	defer root.Close()
	f, err := root.Open(userPath)
	if err != nil {
		return nil, fmt.Errorf("open %q: %w", userPath, err)
	}
	return f, nil
}
```

### 8. Secrets and configuration

- Load from environment or a secret manager; never hardcode, never commit.
- Never log secrets, tokens, cookies, authorization headers, or full request bodies.
- Redact in error messages and metrics labels.
- Rotate on exposure; assume anything logged once is compromised.
- Use different credentials per environment and per service; least privilege.

### 9. Resource limits and availability

- Server timeouts (see `go-http-services`), body limits, rate limits, bounded concurrency, context deadlines.
- On overflow: fail with a clear 429/503, shed load, do not OOM.
- Watch for algorithmic complexity attacks (regex, JSON depth, map hash flooding is mitigated in Go's runtime, but sorting large attacker-controlled input is not).

### 10. Dependencies and tooling

```bash
go vet ./...
govulncheck ./...              # known vulnerabilities in deps and stdlib
staticcheck ./...
gosec ./...                    # if installed: security-focused static analysis
go test -race ./...
go test -fuzz=FuzzParse -fuzztime=30s ./...
```

Keep `go.mod` small, review new dependencies (maintenance, license, CVEs), commit `go.sum`, use `GOFLAGS=-mod=readonly` in CI.

### 11. Log and monitor security events

Log authentication failures (rate-limited), authorization denials, privilege changes, admin actions, validation rejections in aggregate. Never log the secret that caused the failure. Alert on spikes.

## Decision Guide

| Question | Rule |
| --- | --- |
| Where to authorize? | Middleware authenticates, handler/service authorizes the specific resource. |
| Deny or allow by default? | Deny. Allowlists for hosts, fields, paths, roles. |
| How to return errors? | Generic to clients, detailed with correlation id in logs (see `go-errors`). |
| Encrypt at rest? | Required for PII/regulated data; rely on DB/cloud encryption plus app-level for high sensitivity. |
| Store JWT? | HttpOnly cookie (with CSRF protection) or memory; avoid localStorage for sensitive tokens. |
| Use `os.Root` or manual checks? | `os.Root` when available: it handles symlinks; otherwise `filepath.IsLocal` + `Rel` checks and no symlink following. |
| Third-party auth library? | Prefer a maintained one over hand-rolled JWT/oauth; still validate configuration. |

## Verification

- `govulncheck ./...` clean (or findings triaged).
- `gosec`/`staticcheck` findings reviewed.
- Negative tests: unauthorized, cross-tenant, malformed, oversized, traversal payloads, SSRF attempts.
- Fuzz targets for parsers pass.
- Secrets scan of the diff; logs inspected for sensitive data.
- Auth matrix tested per endpoint (anonymous, user A, user B, admin).
- Race detector clean on session/auth code.

## Common Mistakes

- **Authorization only at the route level** - `/orders/{id}` lets user A read user B's order.
- **Trusting client-supplied tenant/user/role** in the request body.
- **String-concatenated SQL** or identifiers.
- **Path traversal** via `filepath.Join(base, userInput)` without containment (and symlink escape).
- **Shell injection** through `sh -c` or unescaped args (including argument injection: `--upload-pack=...`).
- **`text/template` for HTML**, or `template.HTML` on user data.
- **`math/rand` for tokens.**
- **JWT algorithm not pinned**, or `exp` not checked.
- **Comparing secrets with `==`.**
- **Logging tokens/cookies/passwords** - including via `%+v` of request structs.
- **SSRF** via webhook/image fetchers without egress restrictions.
- **Disabled TLS verification** to "make it work": `InsecureSkipVerify: true` is never a fix.
- **Unbounded reads** (`io.ReadAll(r.Body)` without a limit).
- **Ignoring the error from `crypto/rand`** (it can fail).
- **Custom crypto** or static IV/nonce reuse.

## Security Considerations

Security is this skill's subject; the summary is: validate at boundaries, parameterize at sinks, authorize per resource, use vetted crypto with `crypto/rand`, treat secrets as toxic in logs, restrict egress, bound resources, and verify with tooling plus adversarial tests. Assume every input is hostile and every internal service can be compromised. Defense in depth: a missed check at one layer should not be the only barrier.

## Deliverables

- Hardened code with boundary validation and sink-safe construction.
- Authorization checks per operation with tests.
- Secret handling policy (sources, redaction).
- Tooling results (govulncheck, gosec, fuzz, race).
- Negative security tests.
- Notes on accepted risks and their rationale.

## Completion Criteria

- [ ] Every source→sink path has an explicit control.
- [ ] Authorization enforced server-side per resource; cross-tenant tests pass.
- [ ] No injection surfaces (SQL, shell, path, template, logs, redirects).
- [ ] Crypto uses stdlib/vetted libs, `crypto/rand`, no nonce reuse, TLS verified.
- [ ] Secrets from managed sources; none in code, logs, or tests.
- [ ] Egress restricted (SSRF), resources bounded (timeouts, sizes, concurrency).
- [ ] Dependencies audited; `govulncheck` clean or triaged.
- [ ] Negative tests and fuzzing included.
- [ ] Security-relevant logging in place without sensitive data.
