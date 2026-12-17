---
name: aws-architecture
description: Design on AWS - account structure, IAM, VPC, compute choices, S3/RDS/messaging, multi-AZ, observability, cost, and Well-Architected pillars.
license: MIT
metadata:
  halx:
    category: cloud-infrastructure
    subcategory: aws
    version: 0.1.0
    maturity: reviewed
    tags: [aws, cloud, architecture, well-architected, iam, vpc, s3, rds, lambda, eks, cost]
    last_reviewed: "2026-12-17"
    references:
      - https://docs.aws.amazon.com/wellarchitected/latest/framework/welcome.html
      - https://docs.aws.amazon.com/vpc/latest/userguide/
      - https://docs.aws.amazon.com/whitepapers/latest/aws-overview/
---

# AWS Architecture

## Mission and Scope

Design and operate workloads on AWS across the six Well-Architected pillars - operational excellence, security, reliability, performance efficiency, cost optimization, and sustainability - with the AWS-specific assumptions that differ from other clouds stated explicitly.

Provider-neutral cloud IAM principles are in `cloud-iam`; this skill is the AWS-specific layer.

## When to Use

Use when:

- Designing a new AWS workload or landing zone.
- Reviewing an AWS architecture for reliability, security, or cost.
- Choosing between EC2, ECS, EKS, Lambda, and Fargate.
- Planning multi-AZ or multi-region behaviour.

When not to use:

- GCP/Azure specifics (see the provider notes in this repository's cloud skills).
- Generic architecture questions (`system-design`).

## AWS Assumptions That Bite

```text
- A region contains multiple AZs; an AZ is not a region, and resources like EBS volumes are AZ-scoped.
- RDS Multi-AZ is a failover standby, NOT a read replica (unlike Aurora replicas).
- ALB is L7 (HTTP), NLB is L4 (TCP/UDP/static IPs); choosing wrong changes what you can do.
- SQS Standard is at-least-once with no ordering; FIFO gives ordering/dedupe per group with lower throughput.
- S3 has strong read-after-write consistency (since 2020) but eventual LISTing across regions is not something to rely on for caching.
- Lambda: 15-minute max, memory-bound CPU, ephemeral /tmp, cold starts, concurrency limits.
- Data transfer across AZs and regions costs money; NAT Gateway data processing is charged per GB.
- KMS key policies govern who can use a key - losing them locks data.
- IAM is global; organizations and SCPs apply at the account level.
```

## Workflow

### 1. Structure accounts

- AWS Organizations with OUs (security, infrastructure, workloads: prod/staging/dev, sandbox).
- Separate accounts per environment and blast radius; Control Tower or equivalent for landing zone.
- Central logging account (CloudTrail organization trail to immutable storage) and a security account (GuardDuty delegated admin, Security Hub).
- SCPs as guardrails (deny root, deny region outside residency, deny public S3 changes where appropriate).

### 2. Identity

- Humans via IAM Identity Center (SSO) + MFA, permission sets, short sessions - no IAM users/keys.
- Workloads via IAM roles (instance profiles, EKS IRSA, ECS task roles, GitHub OIDC).
- Least-privilege policies; permission boundaries for teams that create roles; Access Analyzer.
- Break-glass root with hardware MFA, locked away, alerted on use.

### 3. Network

```text
VPC CIDR planned (no overlap if peering/Transit Gateway later)
3 AZs: public subnets (ALB/NAT only), private app subnets, isolated DB subnets
VPC endpoints for S3/DynamoDB/Secrets Manager (avoid NAT cost and egress)
Security groups as the primary firewall (least privilege, no 0.0.0.0/0 on admin ports)
Network ACLs only where needed
Route 53 for DNS, CloudFront + WAF + Shield at the edge
```

## 4. Compute selection

| Need | Service |
| --- | --- |
| Full control, daemons, GPUs | EC2 |
| Containers, simple | ECS + Fargate |
| Containers, platform team | EKS |
| Event-driven functions | Lambda |
| Batch/queue processing | Lambda (short) or ECS/EC2 workers (long) |
| Long-running stateful | EC2/ECS with EBS |

Default to the simplest that meets the need; the operational cost of EKS is real.

### 5. Data and messaging

- S3: Block Public Access on all accounts, versioning, encryption (SSE-KMS), lifecycle rules, bucket policies scoped.
- RDS/Aurora: Multi-AZ, automated backups with PITR, encryption, private subnets, performance insights.
- DynamoDB: see `dynamodb`.
- ElastiCache: see Redis skill.
- SQS/SNS/EventBridge/Kinesis/MSK: choose by semantics (point-to-point, broadcast, routing, stream) - `messaging-patterns`.

### 6. Reliability

- Multi-AZ by default for stateful services; stateless workloads spread across AZs.
- Backups configured and **restore tested**; cross-region copies for critical data.
- Multi-region only with a DR plan and tested failover (`multi-region-architecture`).
- Service quotas reviewed (they are per-account/per-region and cause "weird" production failures).
- Health checks and autoscaling with sensible limits.

### 7. Observability

CloudWatch metrics/logs/alarms, X-Ray or OpenTelemetry, CloudTrail (API audit), Config (compliance/drift), VPC flow logs, AWS Health dashboards. Alarm on symptoms (SLO) not just CPU.

### 8. Security baseline

GuardDuty, Security Hub, Access Analyzer, Config rules, CloudTrail, KMS, Secrets Manager, WAF, Shield, patch management (SSM), malicious access protection. Encrypt at rest and in transit.

### 9. Cost

- Tag everything (owner, env, service) and enable cost allocation.
- Right-size from metrics; gp3 instead of gp1; Savings Plans/Reserved for steady load; Spot for fault-tolerant batch.
- S3 lifecycle to cheaper tiers; delete old snapshots and unattached EBS.
- Watch NAT/data transfer; use endpoints.
- Budgets + anomaly alerts, and a monthly review owner.

## Decision Guide

| Question | Rule |
| --- | --- |
| One account or many? | Many: environment and blast-radius separation is the single biggest security control. |
| Lambda or containers? | Short event work: Lambda. Long-running, predictable, or big dependencies: containers. |
| Multi-region? | Only with a tested DR plan; start with multi-AZ. |
| Aurora or RDS? | Aurora for scale/HA needs at a cost; RDS for simpler/cheaper small workloads. |
| NAT or endpoints? | VPC endpoints for AWS services; NAT only for real internet egress. |
| Managed or self-hosted? | Managed by default unless a specific constraint requires otherwise. |

## Verification

- No IAM users/keys for humans; roles everywhere; no wildcard admin roles (Access Analyzer).
- S3 Block Public Access enabled; no public buckets (Config rule).
- Databases private, encrypted, Multi-AZ, backups restored at least once.
- Multi-AZ spread visible; AZ-failure tested in staging.
- CloudTrail org trail to protected bucket; GuardDuty findings triaged.
- Budgets and cost tags in place.
- Quotas reviewed.
- IaC covers resources; no untracked console drift.

## Common Mistakes

- One account for everything.
- Long-lived access keys.
- Databases in public subnets / open security groups.
- Assuming RDS Multi-AZ gives read scaling.
- NAT gateway costs ignored.
- No backup restore test.
- Ignoring quotas.
- No cost tags/budgets.
- Using root for daily work.
- EBS/resource confusion across AZs.
- SQS Standard assumed ordered.
- Lambda for long-running work.
- CloudTrail only in one region or stored where workloads can delete it.

## Security Considerations

Account separation, least privilege, and central immutable logging are the foundation. Treat the network as hostile (security groups + WAF + private subnets), encrypt everywhere, and keep KMS policies tight. Validate that public exposure is intentional (Config rules for public S3, open SGs). Patch quickly and monitor GuardDuty. Root credentials locked. Secrets in Secrets Manager, never in IaC state if avoidable.

## Deliverables

- Account/OU structure and SCP guardrails.
- Identity and access model.
- VPC and network design with CIDR plan.
- Compute/data/messaging choices with rationale.
- Multi-AZ/DR design and tested backups.
- Observability and security baseline.
- Cost model and tags.

## Completion Criteria

- [ ] Multi-account structure with guardrails.
- [ ] SSO for humans, roles for workloads, least privilege.
- [ ] VPC per environment, private workloads, endpoints, no public admin ports.
- [ ] Compute chosen against the decision table.
- [ ] Data services private, encrypted, backed up, restore-tested.
- [ ] Multi-AZ verified; DR documented.
- [ ] CloudTrail/GuardDuty/Config enabled and centralized.
- [ ] Budgets, tags, and cost review.
- [ ] Quotas reviewed.
- [ ] IaC-managed with drift detection.
