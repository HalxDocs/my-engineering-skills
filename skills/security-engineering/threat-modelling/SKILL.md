---
name: threat-modelling
description: Find design-level security problems early - data-flow diagrams, trust boundaries, STRIDE, risk ranking, and tracked mitigations.
license: MIT
metadata:
  halx:
    category: security-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [security, threat-modelling, stride, privacy, risk, secure-design]
    last_reviewed: "2026-12-16"
    references:
      - https://owasp.org/www-community/Threat_Modeling
      - https://learn.microsoft.com/en-us/azure/security/develop/threat-modeling-tool-threats
      - https://www.ncsc.gov.uk/collection/risk-management
---

# Threat Modelling

## Mission and Scope

Identify credible security and privacy threats to a design *before* implementation, rank them, and turn them into tracked mitigations with owners. A threat model is a living artifact tied to an architecture, not a compliance checkbox.

## When to Use

Use when:

- Designing a new feature, service, or integration touching auth, data, money, files, or the network.
- Changing trust boundaries (new external API, new tenant model, new admin surface).
- Before a launch or a security review.
- A dependency or deployment model changes.

When not to use:

- A tiny internal script with no data or network exposure - a one-line risk note suffices.
- During a live incident - respond first; model the fix afterwards.
- As a substitute for code-level review and testing - it is one input among several.

## Required Inputs

- Architecture diagram (or the ability to draw one).
- Data flows: what data moves where, who can read/write it.
- Assets and their classification (PII, credentials, money, availability).
- Actors: users, admins, services, third parties, attackers (external, insider, compromised dependency, malicious tenant).
- Entry points and deployment environment.

## Workflow: Threat Modelling Method

### 1. Scope and diagram

Draw a data-flow diagram with four element types:

```text
[External entity] --data flow--> [Process] <--> [Data store]
                     trust boundary: browser | backend | third-party | cluster | tenant
```

Mark trust boundaries - every place data crosses from less-trusted to more-trusted is where threats live. One diagram per feature is enough; do not boil the ocean.

### 2. Enumerate assets, actors, and entry points

```markdown
Assets: user credentials, session tokens, payment data, uploaded files, admin access, availability.
Actors: anonymous, authenticated user, tenant admin, support, internal service, attacker.
Entry points: HTTP routes, webhooks, uploads, queue messages, admin UI, CI/CD, database access.
```

### 3. Elicit threats

Use STRIDE per element as a prompt, not a religion:

| STRIDE | Threat | Applied to |
| --- | --- | --- |
| **S**poofing | Pretend to be another user/service | Auth, identity, signatures |
| **T**ampering | Modify data in transit/at rest | Flows, stores, inputs |
| **R**epudiation | Deny an action happened | Audit logs, signatures |
| **I**nformation disclosure | Leak data | Stores, logs, errors, caches |
| **D**enial of service | Exhaust resources | Entry points, queues, uploads |
| **E**levation of privilege | Gain unauthorized capability | Authz, admin, deserialization |

Also add:

- **Abuse cases** ("what would a malicious tenant do?").
- **Privacy threats** (LINDDUN): linking, identifying, non-repudiation, detecting, data disclosure, unawareness, non-compliance.
- **Attack trees** for high-value paths (e.g. "steal another tenant's invoice").

```text
Goal: read tenant B's invoices
  -> guess object id (control: server-side authz, opaque ids)
  -> tamper tenant header (control: derive tenant from identity)
  -> SQL injection (control: parameterized queries)
  -> steal admin session (control: HttpOnly cookie, MFA, rotation)
```

### 4. Rank

Use likelihood x impact with a one-line justification:

```markdown
| Threat | Likelihood | Impact | Risk | Decision |
| Cross-tenant read via id | Medium | Critical | High | Mitigate |
| Upload DoS | High | Medium | High | Mitigate |
| Log leak of tokens | Low | High | Medium | Mitigate |
```

Be honest about assumptions ("requires a compromised admin account"). Avoid DREAD-style pseudo-precision if it does not help decisions.

### 5. Decide mitigations

For each threat: **prevent, detect, respond, accept, or transfer** - with an owner and a due date.

```markdown
| Threat | Mitigation | Type | Owner | Verified by |
| Cross-tenant read | Authorize object + tenant, RLS | Prevent | @team | cross-tenant test |
| Upload DoS | size limits, type allowlist, async scan | Prevent+Detect | @team | load test |
| Token leak | redact logs, secret scan | Detect | @platform | log review |
```

Acceptance requires the risk owner's written sign-off and a review date.

### 6. Worked Example: Avatar Upload

```text
Entry: POST /users/me/avatar (auth required)
Flow: browser -> API -> object storage -> CDN
Trust boundaries: user -> API, API -> storage, CDN -> browsers
Threats:
  - Stored XSS via SVG/HTML upload        -> allowlist image types, re-encode, Content-Disposition + nosniff
  - Path traversal in filename           -> ignore client filename, generate id, store metadata in DB
  - Cross-tenant overwrite               -> authorize by identity, key by tenant/user
  - Malware distribution                -> scan, serve from a separate domain, no execution
  - DoS via huge/concurrent uploads      -> size limit, rate limit, async processing
  - SSRF if fetching by URL             -> allowlist, block metadata IPs
```

### 7. Validate and maintain

- Review with the implementing team; adjust for feasibility.
- Convert mitigations into tests (negative tests, authz matrix) and backlog items.
- Re-run when the design changes (new endpoint, new data type, new trust boundary).
- Keep the document with the design doc/ADR and link it from the security review.

## Decision Guide

| Question | Rule |
| --- | --- |
| How deep? | Time-box: 1-2 h for a feature, a day for a new service/tenant model. Depth follows blast radius. |
| Who participates? | Engineers who will build it + someone who thinks adversarially (security champion). |
| What to model? | Data flows across trust boundaries, not every line of code. |
| When to stop? | When remaining threats are low risk, accepted, or have owners - not when "all possible" threats are listed. |
| Threat model or pen test? | Both: model informs design; tests find implementation bugs. |
| Privacy? | Add LINDDUN prompts whenever personal data is processed. |

## Verification

- Mitigations implemented and tested (authz matrix, upload tests, log scans).
- Residual risks accepted in writing by the owner.
- No threat marked "mitigated" without a test.
- Threat model reviewed after architecture changes.
- Attack-tree paths for the top asset are covered.

## Common Mistakes

- **Checklist without a diagram** - generic threats, no context.
- **One-time exercise** - stale model after redesign.
- **Security team only** - builders do not understand or trust it.
- **Every threat "accepted"** without an owner.
- **Threat list without prioritization** - nobody acts.
- **Modelling only the happy architecture**, not admin/support/CI paths.
- **Ignoring insiders and compromised dependencies.**
- **Confusing threats with vulnerabilities** - the model guides testing; the scanner finds bugs.
- **No link to tests or backlog** - mitigations evaporate.
- **Pasting sensitive architecture details into public issue trackers.**

## Security Considerations

The threat model itself is sensitive: it describes weaknesses and controls. Store it with the design docs, restrict access, and never include real credentials or production data. When sharing, strip internal hostnames and unpatched weaknesses. Accepted risks need an accountable owner and a review date, and an accepted risk is not a hidden one.

## Deliverables

- Data-flow diagram with trust boundaries.
- Asset/actor/entry-point inventory.
- Ranked threat table with mitigations, owners, and tests.
- Residual risk register with sign-offs.
- Review date and change triggers.

## Completion Criteria

- [ ] Scope and diagram with trust boundaries.
- [ ] Assets, actors, entry points listed.
- [ ] Threats elicited with STRIDE + abuse cases + privacy prompts.
- [ ] Risks ranked with justification.
- [ ] Every mitigation has an owner and a verification method.
- [ ] Residual risks accepted in writing.
- [ ] Mitigations linked to tests/backlog.
- [ ] Model scheduled for review on design change.
