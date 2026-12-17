---
name: cloud-iam
description: Design least-privilege cloud identity - org structure, SSO, workload identity, scoped roles, trust policies, boundaries, and access reviews.
license: MIT
metadata:
  halx:
    category: security-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [security, cloud, iam, aws, gcp, azure, least-privilege, workload-identity, federation]
    last_reviewed: "2026-12-17"
    references:
      - https://docs.aws.amazon.com/IAM/latest/UserGuide/best-practices.html
      - https://cloud.google.com/iam/docs/best-practices
      - https://learn.microsoft.com/en-us/azure/role-based-access-control/best-practices
---

# Cloud IAM

## Mission and Scope

Give humans and workloads exactly the access they need, for as long as they need it, with auditable identity - across AWS, GCP, and Azure concepts. Over-permissive IAM is the most common path from a small compromise to a full cloud takeover.

Provider-neutral principles first; provider-specific notes where they differ.

## When to Use

Use when:

- Setting up a new cloud account/org or landing zone.
- A service needs cloud access (database, bucket, queue, deploy).
- Reviewing a suspicious or over-broad policy.
- Onboarding/offboarding engineers.
- Preparing for a security audit or after an incident.

When not to use:

- Application-level authorization (`authorization-and-multi-tenancy`).
- Reviewing the whole cloud architecture (`cloud-infrastructure-review`).

## Required Inputs

- Org/account structure and environments.
- Human identity provider (SSO).
- Workload inventory (services, CI jobs, data pipelines) and what each needs.
- Data classification and resource inventory.
- Regulatory constraints (residency, audit).

## Core Concepts

| Concept | AWS | GCP | Azure |
| --- | --- | --- | --- |
| Principal | IAM role/user | Principal (user/group/SA) | Object id / managed identity |
| Permission unit | Policy statement | Role (permissions) | Role definition |
| Assignment | Attach policy to role/user | Bind role to principal on resource | Role assignment at scope |
| Workload identity | IAM role (instance profile/IRSA/OIDC) | Service account + WIF | Managed identity |
| Trust | AssumeRole trust policy | Workload identity pool | Federated credentials |
| Guardrail | SCP, permission boundary | Org policy, deny policy | Azure Policy, PIM |
| Hierarchy | Org -> OU -> account | Org -> folder -> project | Management group -> subscription -> RG |

## Workflow

### 1. Structure the organisation

- Separate accounts/subscriptions/projects per environment and per blast radius (prod, non-prod, security/logging, identity, data).
- Central security and logging accounts the workloads cannot tamper with.
- Organisation policies as guardrails (deny public buckets, deny root usage, region restrictions for residency).
- Central identity account for SSO federation.

### 2. Human access

- Federate through SSO (SAML/OIDC) with MFA - no long-lived IAM users/keys.
- Just-in-time elevation (PIM on Azure, permission sets, break-glass roles) with expiry and approval for production.
- Per-person identity (no shared roles), least-privilege permission sets by role.
- Quarterly access reviews, automatic deprovisioning on offboarding.

### 3. Workload identity - no static keys

```text
Kubernetes -> IRSA / Workload Identity / AKS managed identity
CI/CD       -> OIDC federation from the CI provider, short-lived
EC2/compute -> instance profile / service account attached to the workload
```

Never put access keys in env vars, images, or repos. If a key must exist, treat it as a secret with rotation (`secrets-management`).

### 4. Scope permissions by resource and condition

```json
{
  "Effect": "Allow",
  "Action": ["s3:GetObject", "s3:PutObject"],
  "Resource": "arn:aws:s3:::halx-orders-uploads/*",
  "Condition": { "StringEquals": { "aws:PrincipalOrgID": "o-example123" } }
}
```

Rules: explicit resource ARNs (no `*` except where unavoidable and documented), specific actions (no `service:*`), conditions for org id, source VPC/ARN, tags, MFA. Separate read and write roles. Use permission boundaries for delegated administration so a team cannot exceed its mandate.

### 5. Cross-account trust carefully

- Trust policy names the exact principal (role ARN), not `Principal: "*"`.
- Conditions on `aws:PrincipalOrgID` or `aws:SourceAccount`/`aws:SourceArn` (confused-deputy defense).
- `ExternalId` for third-party access.
- Short session durations by default.

### 6. Break-glass

Lock the root account (hardware MFA, no keys), document an emergency role with MFA and heavy auditing, and alert on its use. Practice the procedure once.

### 7. Detect and review

- Org-wide CloudTrail/activity logs to an immutable, separate account; GuardDuty/Defender/Security Command Center; Access Analyzer for unused/public/cross-account access.
- Alerts on root use, policy changes, new keys, role trust changes, unusual regions.
- Access reviews quarterly; unused permissions removed.
- Credential age and key inventory.

## Decision Guide

| Question | Rule |
| --- | --- |
| User or role? | Humans federate into roles; workloads assume roles/service accounts; IAM users only for documented exceptions. |
| How broad? | Start from nothing and add what the workload demonstrably needs. |
| Admin for developers? | Just-in-time, time-boxed, audited; never standing admin. |
| Wildcard resource? | Only with a condition that bounds it, plus a comment and review. |
| Cross-account? | Exact principal + org/source conditions + ExternalId if third party. |
| Permission boundary? | For teams that create roles (delegated admin). |
| Deny vs allow? | Explicit deny for hard guardrails (org policy/SCP), allow for normal access. |
| Where do credentials live? | Nowhere: short-lived via workload identity. |

## Verification

- Access Analyzer (or equivalent) shows no unintended public/cross-account access.
- No long-lived access keys for humans or workloads (inventory check).
- Policy simulation: a principal cannot perform an action outside its scope (test with `--dry-run` / policy simulator).
- Trust policies have no wildcard principals (grep).
- Unused permissions identified and removed.
- MFA enforced; root/global admin locked and monitored.
- Logs centralized and immutable; alerts tested.
- Offboarding removes access within the policy window.

## Common Mistakes

- `Action: "*", Resource: "*"` admin roles for convenience.
- `Principal: "*"` in a trust policy (anyone can assume).
- Static access keys in CI or apps.
- One shared role for all services or all humans.
- Long session durations for privileged roles.
- No conditions on cross-account trust (confused deputy).
- Root/global admin used for daily work.
- No MFA on privileged identities.
- Logs in the same account as the workloads (attacker deletes them).
- Permissions never reviewed; ex-employee access remains.
- Over-broad SCPs breaking legitimate work, then being removed entirely.
- Secrets in Terraform state.

## Security Considerations

IAM is the security boundary of the cloud. Assume a compromised workload will try to escalate: least privilege, permission boundaries, and separation of accounts limit the blast radius. Protect identity providers (a compromised IdP is game over), audit policy changes, and never grant access you cannot explain. Test the deny path as seriously as the allow path.

## Deliverables

- Org/account structure with guardrails.
- SSO and human access model with JIT elevation.
- Workload identity map (service -> role -> permissions).
- Scoped policies with conditions, reviewed.
- Cross-account trust policies.
- Break-glass procedure.
- Detection, logging, and access review process.

## Completion Criteria

- [ ] Human access via SSO + MFA, no standing admin, no static keys.
- [ ] Workloads use short-lived identity.
- [ ] Policies scoped by action and resource with conditions.
- [ ] No wildcard trust principals.
- [ ] Permission boundaries where delegation exists.
- [ ] Root/global admin locked, monitored, break-glass documented.
- [ ] Central immutable audit logs and tested alerts.
- [ ] Quarterly access review and unused-permission cleanup.
- [ ] Offboarding verified.
