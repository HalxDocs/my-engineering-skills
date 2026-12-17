---
name: gcp-and-azure-architecture
description: Work on GCP or Azure - org hierarchy, identity, networking, compute choices, data services, and provider-specific assumptions.
license: MIT
metadata:
  halx:
    category: cloud-infrastructure
    subcategory: multi-cloud
    version: 0.1.0
    maturity: reviewed
    tags: [gcp, azure, cloud, architecture, iam, networking, kubernetes, cost]
    last_reviewed: "2026-12-17"
    references:
      - https://cloud.google.com/architecture/framework
      - https://learn.microsoft.com/en-us/azure/well-architected/
      - https://cloud.google.com/docs/enterprise/best-practices-for-enterprise-organizations
---

# GCP and Azure Architecture

## Mission and Scope

Design workloads on Google Cloud or Azure with the right resource hierarchy, identity model, network layout, compute choice, data services, and guardrails - and know where each provider's assumptions differ from AWS and from each other.

The provider-neutral principles are in `cloud-iam`; the AWS deep dive is `aws-architecture`.

## When to Use

Use when:

- Standing up a GCP project/folder structure or Azure tenant/subscription model.
- Choosing compute (GKE/Cloud Run/GCE vs AKS/Container Apps/VMs/Functions).
- Reviewing identity, networking, or cost on either cloud.
- Porting a workload between clouds.

When not to use:

- AWS-only work (`aws-architecture`).
- Generic architecture design (`system-design`).

## Provider Assumptions That Bite

```text
GCP
- Project is the main resource and billing boundary; folders/organization sit above.
- IAM grants (principal + role + resource) are evaluated together; allow policies are additive
  (no deny by default in allow policies - use IAM Conditions and deny policies where available).
- Firewall rules are VPC-wide and stateful; default network is permissive - do not use it.
- Service accounts are both identity and resource - a role on a service account can enable
  privilege escalation (serviceAccountTokenCreator / actAs).
- GKE Autopilot vs Standard changes how much node management you own.
- Cloud Run/Lambda differences: request-based scaling, cold starts, concurrency.
- BigQuery is serverless and priced by bytes scanned (or slots) - SELECT * is expensive.
- Egress is charged; use Private Google Access / PSC.

Azure
- Tenant -> management groups -> subscriptions -> resource groups is the hierarchy.
- Entra ID (formerly Azure AD) is the identity plane; RBAC role assignments at each scope.
- Subscription is the billing/scale unit; management groups apply policy.
- Virtual network per region, subnets, NSGs (stateful) + Azure Firewall; private endpoints for PaaS.
- Managed identities (system/user-assigned) instead of secrets.
- AKS vs Container Apps vs App Service vs Functions - different operational ownership.
- Cost Management + tags; reservations/savings plans.
- Activity Log is per subscription (90 days by default) - export for retention.
```

## Workflow

### 1. Build the hierarchy

- **GCP:** Organization -> folders (env/business unit) -> projects (one per workload/environment), with Organization Policies as guardrails (domain restricted sharing, location restrictions for residency, disable service account key creation).
- **Azure:** Tenant -> management groups (platform/landing zones) -> subscriptions (prod/non-prod per workload) -> resource groups per lifecycle. Azure Policy at management group scope.
- Central logging/security subscriptions or projects; workload teams cannot tamper with audit storage.

### 2. Identity

- Humans via IdP federation (Google Workspace/Entra ID) with MFA and groups, no personal long-lived keys.
- Workloads: GCP service accounts with Workload Identity Federation (GKE Workload Identity, GitHub OIDC); Azure managed identities with federated credentials. No JSON key files.
- Least privilege with conditions; review role grants at the resource level, not just project/subscription.
- Break-glass account locked and monitored.

### 3. Network

- **GCP:** custom VPC (not default), regional subnets, firewall rules by service account/tag, Private Google Access, Cloud NAT, load balancing + Cloud Armor.
- **Azure:** hub-and-spoke or Virtual WAN, NSGs at subnet level, Azure Firewall for egress, private endpoints for PaaS, DDoS protection, Front Door/WAF.
- Plan non-overlapping CIDRs before peering.

### 4. Compute

| Need | GCP | Azure |
| --- | --- | --- |
| Managed containers | Cloud Run | Container Apps |
| Kubernetes | GKE (Autopilot default) | AKS |
| VMs | Compute Engine | Virtual Machines |
| Functions | Cloud Functions | Functions |
| Batch | Batch | Batch |

Choose based on the operational model your team can own, not the logo.

### 5. Data and messaging

- GCP: Cloud SQL/AlloyDB/Spanner, Firestore, Bigtable, GCS, Pub/Sub, BigQuery.
- Azure: Azure SQL/Database for PostgreSQL, Cosmos DB, Blob Storage, Service Bus, Event Hubs, Synapse/Fabric.
- Match semantics (ordering, delivery, consistency) to the need - the glossy name is not a design (`messaging-patterns`).

### 6. Reliability

Multi-zone by default; multi-region with a tested DR plan. Managed service SLAs do not protect your users by themselves. Quotas are per project/subscription - review them.

### 7. Observability and security baseline

- GCP: Cloud Logging/Monitoring, Error Reporting, Cloud Trace, Security Command Center, Cloud Audit Logs (org-level log sinks to immutable storage).
- Azure: Azure Monitor, Application Insights, Defender for Cloud, Activity Log exported to a Log Analytics workspace with retention.
- Encryption at rest by default; customer-managed keys where required; secrets in Secret Manager/Key Vault.

### 8. Cost

- Tag/label everything; budgets and alerts; BigQuery bytes-scanned controls; storage lifecycle; right-sizing; committed use/savings plans for steady load; watch egress and inter-zone traffic.

## Decision Guide

| Question | Rule |
| --- | --- |
| GCP, Azure, or AWS? | Existing organisational skill, compliance constraints, and the services you actually need - not benchmark charts. |
| GKE or Cloud Run? | Cloud Run for request-driven containers without K8s needs; GKE when you need the platform. |
| AKS or Container Apps? | Container Apps for simpler event-driven apps; AKS when you own the cluster. |
| BigQuery or operational DB? | BigQuery for analytics; never as an OLTP store. |
| Cosmos DB? | When its consistency levels and global distribution fit - model and cost it first. |
| Default VPC network? | Never in production. |

## Verification

- Hierarchy and guardrails applied (org policies / Azure Policy assignments).
- No long-lived user keys (service account key inventory = 0; no app secrets where managed identity exists).
- Workload identity configured and tested.
- Network private by default; no 0.0.0.0/0 admin rules.
- Audit logs centralized, immutable, and retained.
- Backups and restore tested.
- Budgets and labels in place.
- IaC covers resources; drift detected.

## Common Mistakes

- Using the GCP default network or Azure defaults without review.
- JSON service account keys committed or mounted in pods.
- Role grants at project/subscription level that are far broader than needed.
- Ignoring `actAs`/token-creation permissions on service accounts (privilege escalation).
- Public buckets/blobs.
- No org policy for residency.
- Activity/audit logs not exported (lost after retention).
- Cross-region egress ignored.
- Assuming GKE/AKS give you the same defaults as a self-managed cluster.
- Treating BigQuery/synapse as transactional stores.

## Security Considerations

Both clouds make the control plane the primary attack surface: protect identity (IdP, federation conditions, managed identities), guardrail the org (org policies / Azure Policy), centralize audit logs outside workload control, and keep workloads private. Role grants are the security boundary - review them like code. Encryption, Key Vault/Secret Manager, and network policy are defaults, not extras. Test deny paths, not just allow paths.

## Deliverables

- Hierarchy and guardrail design.
- Identity and workload-federation map.
- Network design with CIDR plan.
- Compute/data/messaging choices with rationale.
- Observability and audit log architecture.
- Cost controls and labels.
- IaC structure.

## Completion Criteria

- [ ] Hierarchy with guardrails and centralized logging.
- [ ] No long-lived keys; workload identity federation.
- [ ] Least-privilege role grants reviewed, including actAs paths.
- [ ] Private networking with planned CIDRs.
- [ ] Compute/data chosen against operational capability.
- [ ] Multi-zone default; DR documented.
- [ ] Audit logs exported and protected.
- [ ] Budgets, labels, and cost review.
- [ ] IaC-managed with drift detection.
