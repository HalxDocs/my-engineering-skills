---
name: third-party-integration-review
description: Vet a vendor, SDK, or webhook integration - data flows, security posture, reliability, contract terms, exit plan, and runbook.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, vendor, integration, third-party, security, privacy, webhooks, sdk, dpa]
    last_reviewed: "2026-12-16"
    references:
      - https://cheatsheetseries.owasp.org/cheatsheets/Third_Party_Javascript_Management_Cheat_Sheet.html
      - https://cloud.google.com/security/compliance
      - https://www.nist.gov/cyberframework
---

# Third-Party Integration Review Playbook

## Purpose

Decide whether to integrate a third party (SaaS, SDK, payment provider, identity provider, data processor, webhook source) with evidence about data exposure, security posture, reliability, cost, legal terms, and how you will leave if it fails.

## When to Use

Use for:

- Adding any vendor or SDK that touches user data, auth, money, or production traffic.
- Renewing or expanding an existing integration.
- Annual review of critical vendors.
- Evaluating an open-source alternative.
- After a vendor incident or acquisition.

When not to use:

- A dev-only linting tool with no data or runtime.
- A pure dependency-library upgrade (use dependency-vulnerability-response).
- Already-signed emergency vendor use - still do the review afterwards and record the risk.

## Roles

| Role | Responsibility |
| --- | --- |
| Integration owner | Business case, technical integration, ongoing relationship |
| Security reviewer | Vendor security posture, integration threat model |
| Privacy/legal counsel | DPA, data residency, retention, subprocessors, contract |
| SRE | Reliability, limits, failure modes, monitoring |
| Finance/procurement | Cost, terms, exit |

## Required Information

```text
- Business need and alternatives (including building it or an OSS option)
- Data to be shared: fields, classification, direction, volume, retention
- Vendor docs: API, rate limits, SLA, status page, changelog, deprecation policy
- Security evidence: SOC 2 / ISO 27001 reports, pentest summary, trust center,
  breach history, encryption, SSO, subprocessors
- Contract: DPA, data residency, breach notification, deletion on exit, liability
- Pricing model and expected spend
- Integration design: auth, timeouts, retries, webhooks, fallback
```

## Procedure

### 1. Justify the integration

What problem, what alternatives, what happens if the vendor disappears or is down? "Everyone uses it" is not a justification. Prefer fewer vendors and smaller data exposure.

### 2. Map the data flow

```text
Our service -> vendor API:  user email, order id (PII?)
Vendor -> our webhook:      payment result
Vendor storage:             what do they keep, for how long, where?
Subprocessors:              who else sees it?
```

Classify, minimize (send only what is needed), and decide whether the data may leave your environment/region at all.

### 3. Assess the vendor

| Area | Check |
| --- | --- |
| Certifications | SOC 2 Type II / ISO 27001 current, scope covers the service, trust center |
| Independent testing | Pentest summary, bug bounty |
| Breach history | Public incidents and how they responded |
| Encryption | In transit (TLS), at rest, key management |
| Access control | SSO/SAML, SCIM, RBAC, audit logs, IP allowlist |
| Data practices | Retention, training on your data, residency, subprocessors, deletion |
| Availability | Published SLA, status page history, incident record |
| Company risk | Financial health, acquisition risk, open-source dependency |
| Deprecation | API versioning and sunset policy |

Absence of a certification is not automatically a rejection - assess the risk against data sensitivity.

### 4. Design the integration defensively

```text
- Credentials: scoped API keys or OAuth, stored in a secret manager, rotated
- Timeouts on every call; retries only for idempotent operations with backoff
- Circuit breaker + fallback (queue for later, degraded UX, manual path)
- Webhooks: verify signature (HMAC, constant-time), timestamp to prevent replay,
  dedupe by event id, respond 2xx quickly and process asynchronously
- Idempotency keys for our outbound mutations
- Sandbox environment for tests; separate credentials per environment
- Egress allowlist to the vendor
- Logging without payload PII; metrics for errors and latency
- Rate limits respected (client-side limiter)
```

### 5. Legal and privacy

- DPA signed for personal data; check retention, subprocessors, breach notification, deletion on termination.
- Data residency requirements (region of processing).
- Terms of service: IP, SLA credits, liability caps, unilateral change clauses.
- Customer notification obligations if data leaves.

### 6. Cost and commercial

Price at expected volume, growth, and exit costs. Watch per-seat, per-call, egress, and minimum commitments.

### 7. Decision

```text
APPROVE      evidence sufficient, risks acceptable
APPROVE WITH CONDITIONS  (e.g. DPA pending, SSO required by date, fallback implemented)
REJECT       data or reliability risk unacceptable, or a better alternative exists
```

Record who decided, the risk accepted, and the review date.

### 8. Operate

- Integration runbook: credentials, rotation, failure modes, fallback, vendor contacts, status page.
- Monitoring: error rate, latency, webhook failures, auth failures.
- Track vendor changes (changelog) and renewals; re-review annually or on incident.

### 9. Exit plan (before signing)

How to leave: data export format, deletion certificate, alternative vendor, migration effort, notice period. A vendor you cannot leave has more leverage than the contract suggests.

## Decision Points

| Decision | Rule |
| --- | --- |
| Approve without a DPA? | No personal data until signed; counsel decides. |
| Once certified = safe? | No - scope, recency, and your data sensitivity matter. |
| Sync or async integration? | Sync only where the user needs the result; prefer async with fallback. |
| Trust webhook payloads? | Never - verify signature and treat content as untrusted input. |
| Single vendor for critical path? | Require fallback or accept the risk explicitly. |
| Cost growth? | Model at 3x volume before committing. |
| Exit plan? | Required for any vendor holding data or in the critical path. |

## Safety Considerations

- No production credentials in sandbox tests; no real PII in test environments.
- Do not send production data to a vendor's trial sandbox.
- Verify webhook signatures before any processing.
- Rate-limit your own calls - violating vendor limits can suspend the account.
- Do not bypass the vendor's security controls (e.g., sharing account credentials among people).

## Escalation

Escalate to counsel for data residency or contract conflicts, to the security lead for vendor risk acceptance, to the executive owner for critical-path vendor dependence, and to the vendor for security incidents.

## Deliverables

- Integration assessment (data flow, vendor posture, reliability, cost).
- Decision record with conditions and risk acceptance.
- Signed DPA/terms (with legal).
- Defensive integration design (timeouts, signatures, fallback).
- Runbook and monitoring.
- Exit plan.
- Review date.

## Completion Criteria

- [ ] Business need and alternatives evaluated.
- [ ] Data flow mapped, minimized, classified.
- [ ] Vendor security and reliability assessed with evidence.
- [ ] DPA/legal review complete where personal data is involved.
- [ ] Integration designed with timeouts, retries, signature verification, fallback.
- [ ] Credentials scoped and stored securely.
- [ ] Monitoring and runbook in place.
- [ ] Cost modelled.
- [ ] Exit plan documented.
- [ ] Decision recorded with owner and review date.

## Failure Modes and Anti-Patterns

- Sending data before the DPA is signed.
- Trusting webhook payloads without signature verification.
- One API key shared across environments and people.
- No timeout/fallback - vendor outage becomes your outage.
- Vendor chosen without an exit plan.
- Reviewing certifications without checking scope/currency.
- Ignoring subprocessors.
- No monitoring of webhook failures.
- Integrating in production first.
- Assuming a vendor's SLA protects your users (it compensates you, not them).
- Forgotten credentials after the integration is removed.

## Security Considerations

Third-party code and services are outside your trust boundary. Treat vendor responses and webhooks as untrusted input; scope credentials minimally; isolate the SDK in a wrapper module so it can be replaced; audit what data leaves; and monitor for vendor compromise. For browser SDKs, pin versions, use SRI where possible, and assume the script can read anything on the page - never load untrusted third-party JS on pages with secrets.

## Verification

- A forged webhook payload is rejected; a valid one is accepted and deduplicated.
- Vendor timeout/outage is simulated: fallback or degraded mode behaves as documented.
- Credentials are scoped, stored in the secret manager, and rotation is tested.
- DPA and terms are signed before any personal data flows (confirmed with counsel).
- Cost model reviewed at 3x volume.
- Exit plan reviewed: export and deletion steps are known.
- Monitoring shows vendor errors, latency, and webhook failures.
