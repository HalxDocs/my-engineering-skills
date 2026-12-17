# Threat Model: <system / feature>

- **Owner:**
- **Date:**
- **Review date:**
- **Design doc:**

## Scope

What is modelled (and what is not). One diagram:

```text
[External entity] --> (process) --> [data store]
trust boundary: browser | api | third-party | cluster | tenant
```

## Assets

| Asset | Classification | Why it matters |
| --- | --- | --- |
| Session tokens | Confidential | Account takeover |
| Customer invoices | PII | Privacy/legal |
| Admin capability | Critical | Full compromise |

## Actors and Entry Points

- Actors: anonymous, user, tenant admin, support, service, attacker (external/insider/dependency).
- Entry points: routes, webhooks, uploads, queue, admin UI, CI/CD, DB.

## Threats

| # | Threat (STRIDE) | Path | Likelihood | Impact | Risk | Mitigation | Owner | Status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| T1 | Cross-tenant read (I) | Guess invoice id | Med | Critical | High | Authorize object+tenant, RLS, test | | Open |

Prompts to expand: spoofing, tampering, repudiation, information disclosure, denial of service, elevation of privilege, abuse cases, privacy (LINDDUN).

## Attack Trees (high-value)

```text
Goal: read another tenant's data
├── guess id -> control: object authz
├── tamper tenant header -> control: derive from identity
├── SQL injection -> control: parameterized queries
└── steal admin session -> control: HttpOnly, MFA, rotation
```

## Residual Risk

| Risk | Accepted by | Expiry | Rationale |
| --- | --- | --- | --- |

## Verification

- [ ] Mitigations implemented and tested (link tests)

## Review Triggers

Re-run when a trust boundary, data type, tenant model, or external integration changes.
