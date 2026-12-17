---
name: secure-sdlc
description: Build security into every phase - requirements, design, code, verification, release, deploy, operate - with evidence, gates, and feedback.
license: MIT
metadata:
  halx:
    category: security-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [security, sdlc, threat-modelling, sast, dast, code-review, supply-chain, security-champions]
    last_reviewed: "2026-12-17"
    references:
      - https://csrc.nist.gov/pubs/sp/800/218/final
      - https://owasp.org/www-project-integration-standards/
      - https://martinfowler.com/articles/lean-secure-development.html
---

# Secure SDLC

## Mission and Scope

Make security a property of how software is built: requirements that name threats, designs that are reviewed, code that is checked, artifacts that are signed, deployments that are constrained, and operations that detect and respond - with evidence at each gate and a feedback loop from incidents back to requirements.

## When to Use

Use when:

- Establishing or improving an engineering organisation's security process.
- Adding a new service, data class, or external integration.
- Preparing for enterprise/security review.
- Deciding which security gates to enforce in CI.

When not to use:

- A single vulnerability fix (use the response playbooks).
- Legal/compliance certification questions - this is engineering practice, not certification.

## Required Inputs

- Data classification and regulatory constraints.
- Current practices, tooling, and gaps (audit).
- Team size, skills, and security staffing (champions model).
- Risk appetite agreed with leadership.
- Existing incident history and threat landscape.

## Phase Model

| Phase | Activities | Evidence |
| --- | --- | --- |
| Requirements | Data classification, security requirements, abuse cases, compliance constraints | Requirements doc with security NFRs |
| Design | Threat model, architecture review, trust boundaries, crypto choices | Threat model + review record |
| Build | Secure defaults, code review, secret scanning, SAST, dependency policy, pinned toolchains | PR evidence, scan results |
| Verify | Negative/security tests, fuzzing, DAST, contract tests, pen test for high risk | Test reports, findings closed |
| Release | SBOM, signing, provenance, policy check | Signed artifact + SBOM |
| Deploy | Least-privilege creds, IaC scan, admission policy, environment isolation | Pipeline policy results |
| Operate | Monitoring, vulnerability SLAs, access reviews, incident response, patch cadence | Dashboards, SLAs, postmortems |
| Retire | Data deletion, credential revocation, DNS cleanup | Decommission record |

## Workflow

### 1. Baseline the organisation

Assess the engineering maturity model's security dimension. Identify the top 3 gaps (e.g., no threat modelling, secrets in code, unpatched dependencies) and fix those first - not 20 initiatives.

### 2. Define minimum requirements per risk tier

```markdown
Tier 1 (auth, money, PII, public): threat model, security review, pen test, signed artifacts, strict SLA.
Tier 2 (internal service): threat model for data flows, SAST/dependency gates, code review.
Tier 3 (tooling, no data): scanning and code review only.
```

Risk tiering keeps the process proportionate - applying Tier 1 to everything creates bureaucracy and gets bypassed.

### 3. Put gates where they are enforceable

- Pre-commit: secret scanning, formatting.
- PR: SAST on changed code, dependency review, CODEOWNERS for security-sensitive paths.
- Merge: required checks, no bypass without a recorded exception.
- Release: SBOM, signing, policy verification (signed + scanned + no criticals).
- Deploy: admission control (signed images, no privileged, digest pinned).
- Runtime: detection, alerting, response.

Every gate needs a fix path and an exception process with an owner and expiry - otherwise people route around it.

### 4. Threat model the risky changes

Use `threat-modelling` for anything touching auth, data, money, files, or the internet. Time-box it.

### 5. Review security-relevant code

The review checklist (see `code-review`): per-object authorization, injection sinks, secrets, crypto, deserialization, uploads, SSRF, CI permissions. High-risk changes need a security-capable reviewer.

### 6. Verify behaviour, not just tools

Scanners find patterns; tests find behaviour. Required: negative authorization tests, injection payload tests, fuzz targets for parsers, and integration tests for tenant isolation. Pen test before high-stakes launches.

### 7. Supply chain

Lockfiles, pinned actions by SHA, SBOM, signed artifacts, provenance, dependency review, and a vulnerability response SLA (`supply-chain-security`).

### 8. Operate

Patch cadence and SLAs, access reviews, secret rotation, detection (audit logs, alerts), incident response rehearsed, postmortem actions fed back into requirements/tests.

### 9. Measure

Meaningful: critical vulns open and age, % services with a current threat model, secrets found, mean time to patch, incidents by class, security tests per service, % artifacts signed.

Not meaningful: number of scans run, training completion alone, "shift-left" slogans.

### 10. Grow capability

Security champions per team, short training tied to real incidents, pairing with security on reviews, and a blameless learning loop from incidents.

## Decision Guide

| Question | Rule |
| --- | --- |
| Gate or guidance? | Gate what is objective and fixable (secrets, criticals); guide what needs judgment (threat models). |
| Block on what? | Secrets, critical reachable vulns, unsigned artifacts, missing authz tests for Tier 1. |
| Exceptions? | Written, owned, expiring, with compensating controls. |
| SAST findings? | Triage by reachability; never blanket-suppress. |
| Pen test? | Tier 1 before major launch, annually, and after major changes. |
| Champions or central team? | Both: central expertise, champions embedded. |
| Train everyone? | Role-based: all engineers on secure coding, owners on threat modelling. |

## Verification

- Every phase has at least one enforced control and recorded evidence.
- Exceptions have owners and expiry dates.
- A simulated vulnerable change is blocked by a gate (test the gate).
- Security tests exist for Tier 1 services.
- Vulnerability SLA tracked with aging data.
- Incident actions feed requirements/tests (trace one).
- Artifacts signed and verified at admission.

## Common Mistakes

- Checkbox compliance with no real security outcome.
- Gates that block with no fix path -> bypass culture.
- Scanning without triage.
- Security owned only by a security team.
- Threat modelling only at the end (or never).
- Training without practice.
- No measurement of whether anything improved.
- Tool sprawl without integration.
- Ignoring the humans: no support for teams under pressure.
- Treating a scanner pass as a security review.

## Security Considerations

The process itself handles sensitive material: threat models, pentest reports, and incident data are confidential - restrict access and redact when sharing. Exceptions are accepted risks and must be visible to accountable owners. Do not certify compliance you cannot prove. Avoid practices that discourage reporting (blame) - you will lose visibility into real risk.

## Deliverables

- Risk-tiered security requirements.
- Gate configuration and exception process.
- Threat model coverage plan.
- Security testing requirements.
- Supply-chain controls.
- Metrics dashboard.
- Champions/training plan.
- Incident-to-requirements feedback loop.

## Completion Criteria

- [ ] Risk tiers defined and applied.
- [ ] Controls per phase with evidence.
- [ ] Gates enforced with fix paths and expiring exceptions.
- [ ] Threat models for Tier 1 changes.
- [ ] Security tests for authorization, injection, isolation.
- [ ] Artifacts signed and verified.
- [ ] Vulnerability SLAs and patch cadence.
- [ ] Metrics tracked and reviewed.
- [ ] Incident lessons feed back into requirements and tests.
- [ ] Access reviews and detection in place.
