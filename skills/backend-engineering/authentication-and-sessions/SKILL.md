---
name: authentication-and-sessions
description: Authenticate users and services safely - passwords, passkeys, sessions, cookies, JWTs, OAuth/OIDC, and revocation.
license: MIT
metadata:
  halx:
    category: backend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [backend, authentication, sessions, cookies, jwt, oauth, oidc, webauthn, mfa]
    last_reviewed: "2026-12-16"
    references:
      - https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html
      - https://www.rfc-editor.org/rfc/rfc6749.html
      - https://openid.net/specs/openid-connect-core-1_0.html
      - https://www.rfc-editor.org/rfc/rfc9700.html
---

# Authentication and Sessions

## Mission and Scope

Prove who a caller is, keep that proof fresh and revocable, and store it safely. Covers passwords, passkeys/WebAuthn, server-side sessions, cookies, JWTs, OAuth 2.0/OIDC, MFA, API keys, and service identity.

Authorization (what an identity may do) is a separate skill: `authorization-and-multi-tenancy`.

## When to Use

Use when:

- Adding login, registration, logout, password reset, or MFA.
- Choosing between sessions and tokens.
- Integrating an identity provider (OIDC) or building an OAuth client/server.
- Reviewing cookie/token handling for security.
- Issuing API keys or service credentials.

When not to use:

- Permission models, roles, tenant isolation - use the authorization skill.
- Pure crypto questions - use go-security or the language security skill.

## Required Inputs

- Clients: browser, mobile, CLI, service-to-service.
- Identity source: own user database, IdP, enterprise SSO.
- Sensitivity of actions (step-up authentication?).
- Revocation requirements (logout everywhere, admin disable, password change).
- Session lifetime expectations.

## Core Principles

1. **Authentication is server-authoritative.** The client proves; the server decides.
2. **Credentials are hashed, never encrypted-reversible.** Passwords with argon2id/bcrypt/scrypt; tokens stored hashed.
3. **Sessions/tokens are revocable.** If you cannot revoke, a compromise lasts until expiry.
4. **Short-lived access, longer-lived refresh, server-side revocation.**
5. **Secrets never touch JavaScript-readable storage** if XSS can be avoided (HttpOnly cookies).
6. **Every credential has entropy from `crypto/rand`.**
7. **Do not build auth protocols.** Use a vetted library or IdP.

## Workflow

### 1. Choose the mechanism per client

| Client | Recommended |
| --- | --- |
| Browser app | Server-side session cookie (HttpOnly, Secure, SameSite) or OIDC with BFF pattern |
| SPA + API | OIDC Authorization Code + PKCE, tokens held by a BFF or short-lived in memory |
| Mobile | OIDC + PKCE, refresh token in platform secure storage |
| CLI | OAuth device flow or API key/token from a secure store |
| Service-to-service | mTLS / workload identity / short-lived tokens |
| Third-party API | API keys (scoped, hashed at rest) or OAuth client credentials |

### 2. Passwords (if you must have them)

- Hash with argon2id (tune memory/time/parallelism to your hardware) or bcrypt (cost >= 12 today). Never SHA-256/MD5 alone, never reversible encryption.
- Minimum length 8-12, no composition rules, no forced rotation; block breached passwords (e.g. k-anonymity check against a breach corpus).
- Constant-time verification (the library does it).
- Rate limit + account lockout with backoff (not permanent lockout, which is a DoS).
- Password reset: 256-bit single-use token, hashed at rest, 15-60 min expiry, invalidated on use/password change, no user enumeration, rate limited.

### 3. Sessions (server-side)

```text
login -> verify credential (and MFA) -> create session:
  sid = 256-bit random (crypto/rand), stored hashed in DB with user_id, created_at,
        last_seen, expires_at, ip/ua (for display, not security), revoked_at
cookie: __Host-sid=<sid>; Path=/; Secure; HttpOnly; SameSite=Lax; Max-Age=...
```

Rules:

- Regenerate the session ID on login and privilege change (fixation defense).
- Idle timeout (e.g. 30 min-24 h) and absolute timeout (e.g. 7-30 days), configurable for risk.
- Logout and password change revoke server-side; "logout everywhere" lists and revokes sessions.
- CSRF: SameSite=Lax/Strict plus a token for state-changing requests if cookies authenticate them.
- Store the session store where it scales (Redis/DB) and treat it as authoritative.

### 4. JWTs (only where they fit)

Validate, in order:

```text
1. Signature with an allowed key (kid from JWKS, cached with rotation)
2. Algorithm pinned to an allowlist (RS256/ES256/EdDSA) - reject "none" and algorithm confusion
3. iss, aud exact match
4. exp/nbf/iat with small skew (<= 60 s)
5. jti replay when relevant
6. Scope/claims for this operation
```

Reality check: JWTs are not revocable by default. Keep access tokens short (5-15 min), use refresh tokens with rotation and reuse detection, or keep a denylist for high-risk actions. Do not put sensitive data in the payload (it is readable, not encrypted).

### 5. OAuth 2.0 / OIDC

- Authorization Code + PKCE for all user-facing clients (PKCE is required for public clients per current best practice).
- Exact redirect URI matching (no wildcards), state for CSRF, nonce for OIDC ID tokens.
- Minimal scopes; consent is explicit.
- Validate the ID token like a JWT (issuer, audience = client_id, nonce, signature, expiry).
- Store tokens server-side (BFF) where possible; never in URLs.
- Client credentials for machine-to-machine; never ship a client secret in a mobile app or SPA.
- Use a maintained library; do not implement the flows yourself.

### 6. MFA

- TOTP (skew +/- 1 window, single use, rate limited), recovery codes (hashed, single use).
- Prefer phishing-resistant WebAuthn/passkeys where UX allows.
- Step-up authentication for sensitive operations (payment, admin, deletion).
- MFA enrollment changes are themselves sensitive (re-authenticate, notify the user).

### 7. Service identity

Use mTLS or workload identity (SPIFFE/Kubernetes service accounts/cloud IAM) with short-lived credentials. Long-lived static service tokens are a liability: rotate, scope, and store in a secret manager.

### 8. Account lifecycle

Registration (verification, enumeration-safe responses), login, logout, logout-all, password/email change (re-auth + notify), account deletion (sessions revoked, data policy), admin disable (immediate revocation), and audit logging of security events.

## Decision Guide

| Question | Rule |
| --- | --- |
| Session or JWT? | Browser with a backend: session cookie. Stateless API across services: short JWT + refresh with revocation. |
| Where store tokens? | HttpOnly Secure cookie (BFF) or memory; never localStorage for sensitive tokens. |
| SameSite? | `Lax` default; `Strict` for high-risk; `None` only with `Secure` and a CORS need. |
| Revocation needed? | Almost always - opaque sessions, or JWT + denylist/refresh rotation. |
| Roll your own OAuth? | No. Use a library or IdP. |
| MFA required? | For admin, money, destructive actions, and ideally all accounts. |
| API key format? | Prefix + random secret, hashed at rest, scoped, rotatable, last-used tracking. |

## Verification (Auth Test Matrix)

- Anonymous, valid user, other tenant's user, disabled user, expired token, tampered token, revoked session, wrong MFA code, CSRF-less state change.
- Cookie flags asserted in tests (`HttpOnly`, `Secure`, `SameSite`, `Path`).
- Session fixation: ID changes at login.
- Logout revokes server-side (old cookie rejected).
- Password change revokes other sessions.
- JWT: `none` algorithm rejected, wrong `aud` rejected, expired rejected.
- Rate limiting on login/reset/MFA.
- No user enumeration (same response/timing for unknown user).
- No tokens in logs/URLs.

## Common Mistakes

- Storing JWTs in `localStorage`.
- Session ID not rotated at login (fixation).
- No revocation path.
- Long-lived access tokens.
- Weak password hashing or missing salt (use a proper KDF).
- User enumeration in login/reset/registration.
- CSRF missing for cookie auth.
- Accepting `alg: none` or not pinning algorithms.
- Trusting `email` claims for authorization without verification.
- Secrets in mobile apps/SPAs.
- MFA that can be bypassed by skipping a step.
- Reset tokens reusable or never expiring.
- Sessions surviving password changes.
- Logging credentials/tokens.

## Security Considerations

- HTTPS everywhere; `Secure` cookies; HSTS.
- Brute force/credential stuffing: rate limits, breach lists, CAPTCHA as a last resort, anomaly detection.
- Token leakage: short TTL, rotation, reuse detection, hashed storage, no tokens in URLs.
- XSS defeats cookie protections only partially - add CSP and output encoding; HttpOnly prevents token theft.
- CSRF via SameSite + token.
- Session revocation on compromise; audit log of login/logout/failed attempts/MFA changes.
- Password managers and passkeys are allies - do not block them.
- Be careful with "remember me" (separate long-lived token with rotation, not a forever session).
- Privacy: store minimal identity data; hashed breach checks should not send full passwords to third parties.

## Deliverables

- Authentication mechanism per client with rationale.
- Session/token schema, lifetime, and revocation design.
- Cookie attributes and CSRF strategy.
- OAuth/OIDC configuration (redirect URIs, scopes, PKCE).
- MFA and step-up policy.
- Auth test matrix and security event audit logging.

## Completion Criteria

- [ ] Mechanism chosen per client type.
- [ ] Passwords hashed with a modern KDF; breach checks and rate limits.
- [ ] Session IDs random, rotated, revocable; cookies hardened.
- [ ] JWTs (if used) validated fully and kept short-lived.
- [ ] OAuth/OIDC uses PKCE, exact redirects, state/nonce, minimal scopes.
- [ ] MFA available; step-up for sensitive actions.
- [ ] Service identity short-lived and scoped.
- [ ] Logout/logout-all/password-change revocation tested.
- [ ] No enumeration, no token leakage, no secrets in client code.
- [ ] Security events audited.
