---
name: cloud-infrastructure-review
description: Review a cloud account or architecture - identity, network exposure, data protection, logging, resilience, cost, and IaC drift.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, cloud, aws, gcp, azure, iam, security, cost, infrastructure]
    last_reviewed: "2026-12-16"
    references:
      - https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
      - https://cloud.google.com/architecture/framework
      - https://learn.microsoft.com/en-us/azure/well-architected/
---

# Cloud Infrastructure Review Playbook

## Purpose

Assess a cloud account, landing zone, or workload for the things that cause breaches, outages, and surprise bills: over-permissive identity, public exposure, unprotected data, missing logging, no resilience, and uncontrolled cost - then produce a prioritized remediation list.

## When to Use

Use for:

- A new account/landing zone or a major architecture change.
- Pre-launch or acquisition due diligence.
- Annual or post-incident review.
- A bill that jumped, or a security alert you need to understand.

When not to use:

- Application-level code review (different scope).
- A single resource config question - check the provider docs.
- During an active incident - contain first.

## Roles

| Role | Responsibility |
| --- | --- |
| Cloud owner | Account structure, IAM, network, cost |
| Security reviewer | Exposure, identity, data protection, detection |
| SRE | Resilience, quotas, observability, DR |
| Finance | Cost model and budget |
| Workload owner | Application context and fixes |

## Required Information

```text
- Account/organisation structure and environments (prod/staging/dev isolated?)
- IAM: root/break-glass, roles, federation, access analyzer output
- Network: VPCs, subnets, public IPs, security groups, egress, private endpoints
- Workloads: compute, containers, serverless, managed services, Terraform/other IaC
- Data: buckets, databases, volumes, keys (KMS), backups, retention
- Detection: CloudTrail/GuardDuty/Security Hub or equivalents, log destinations
- Cost: billing export, budget alerts, tag coverage
- Compliance: data residency, certification obligations
```

## Review Areas and Checks

### Identity (the highest-risk area)

- Root/break-glass account: MFA enforced, no access keys, used only for exceptional tasks.
- Human access via federation/SSO, not long-lived IAM users; per-person identity.
- Workload access via roles/OIDC/service accounts - no static keys in repos or images.
- Least privilege: review wildcard policies (`Action: *`, `Resource: *`), admin roles, unused permissions (Access Analyzer / IAM recommender).
- Cross-account trust reviewed (who can assume what).
- Service control policies / org guardrails preventing dangerous actions.
- Secrets in the cloud secret manager, rotated.

### Network exposure

- Public subnets only for load balancers/edges; workloads private.
- Security groups: no `0.0.0.0/0` to SSH/RDP/databases/Redis/management ports.
- Egress controlled (NAT, firewall, egress proxy) for sensitive workloads.
- Private endpoints for managed services where possible.
- WAF/DDoS protection at the edge.
- VPC flow logs enabled and retained.

### Data protection

- Encryption at rest by default (managed keys or customer keys), TLS in transit.
- Public storage buckets/objects audited (block public access enabled).
- Database snapshots and backups encrypted; restore tested.
- Retention and deletion policies configured.
- Keys (KMS) with tight key policies - losing the key loses the data.
- Data classification and residency respected per service/region.

### Compute and images

- Patched managed services or automatic updates; base image age.
- Container images signed and scanned, digest-pinned.
- No privileged containers or host network unless required.
- Instance metadata service hardened (IMDSv2, hop limit, metadata denied to containers that don't need it).
- Auto-scaling limits set.

### Detection and logging

- CloudTrail/activity logs to a protected, separate account; immutable retention.
- GuardDuty/Security Hub/Defender or equivalent enabled.
- Alerts routed and tested (someone responds).
- Central log aggregation with access control.
- Config rules / drift detection.

### Resilience

- Multi-AZ by default; backup and restore tested; cross-region for critical data.
- Quotas sufficient for peak + failover (pods, IPs, DB connections).
- DR plan with RTO/RPO and last test date.
- Dependencies have timeouts and fallbacks.

### Cost and ownership

- Budgets and anomaly alerts; billing exported and tagged.
- Idle resources (unattached volumes, old snapshots, idle load balancers, stopped instances with EBS).
- Rightsizing evidence (utilization vs instance size).
- Storage lifecycle policies (logs to cold storage, expiry).
- Reserved/committed use where justified, not where it locks in the wrong architecture.
- Every resource tagged with owner/environment/service.

### IaC and change management

- Infrastructure in code (Terraform/OpenTofu/Pulumi) for critical resources.
- Drift detected; manual console changes audited.
- State file remote, locked, encrypted, access-controlled.
- Changes go through review and a pipeline, not console clicks.
- Environments isolated by account/subscription where possible.

## Procedure

1. Scope and access (read-only roles).
2. Inventory with provider tooling (Config, Asset Inventory, Resource Graph) plus IaC state.
3. Walk the review areas, recording evidence (query, screenshot, command output).
4. Classify findings by severity and exposure, like the API security review.
5. Remediate with owners and dates; verify with the same checks.
6. Automate the checks (Config rules, CSPM, policy-as-code) so they do not regress.

## Decision Points

| Decision | Rule |
| --- | --- |
| Blocking issue? | Public data store, exposed admin port, wildcard admin identity, root keys - fix now. |
| Fix or accept? | Accept only with an owner, compensating control, and expiry. |
| Account split? | Prefer separate accounts per environment and blast radius. |
| Cost vs reliability? | Multi-AZ is not optional for critical; optimize elsewhere. |
| Managed or self-run? | Managed by default unless a specific need justifies the burden. |

## Safety Considerations

- Read-only review; never modify production without the change process.
- Do not print secrets, keys, or customer data in the report.
- Snapshot evidence rather than running destructive provider commands.
- Cost experiments (instance resizing) go through the pipeline.

## Escalation

Escalate public exposure and credential compromise to `security-incident-response` immediately; cost spikes to finance; resilience gaps to the service owner; architectural issues to `architecture-review`.

## Deliverables

- Inventory summary and architecture sketch.
- Findings table with severity, evidence, owner, fix, retest.
- Cost analysis with actions.
- Identity/network/data deep-dive notes.
- Automated guardrails added.

## Completion Criteria

- [ ] Account structure and environments understood.
- [ ] Identity reviewed (root, federation, wildcards, keys).
- [ ] Public exposure enumerated and remediated or accepted.
- [ ] Data encrypted, backups tested, public access blocked.
- [ ] Logging/detection enabled and alerts tested.
- [ ] Resilience and DR assessed.
- [ ] Cost controlled with budgets, tags, lifecycle.
- [ ] IaC coverage and drift assessed.
- [ ] Critical findings fixed; accepted risks documented.

## Failure Modes and Anti-Patterns

- Reviewing only the app and ignoring IAM.
- Trusting a CSPM dashboard without triage.
- Accepting `0.0.0.0/0` on an admin port "temporarily" forever.
- Long-lived IAM user keys for CI.
- Untested backups.
- No budget alerts until the bill arrives.
- Console changes that IaC later reverts (or worse, does not).
- Tagging skipped - nobody knows who owns what.
- Root account used for routine work.
- Assuming multi-region means resilient without a DR test.

## Security Considerations

This review is a security activity: the report itself enumerates weaknesses. Restrict distribution, redact account ids/keys where possible, and track findings privately until fixed. Identity findings can be immediately exploitable - treat them like vulnerabilities with the same disclosure discipline.

## Verification

- Each finding is reproducible with a query, console check, or CLI command.
- Public exposure findings were retested after the fix (port closed, bucket private).
- IAM wildcards and long-lived keys were removed or accepted with an owner and expiry.
- Logging/detection alerts were tested (a synthetic event produced an alert).
- Backup restore was demonstrated, not just configured.
- Cost actions are reflected in the next billing period.
- Automated guardrails (Config/policy) prevent the same regression.
