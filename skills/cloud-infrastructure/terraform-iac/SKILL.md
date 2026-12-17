---
name: terraform-iac
description: Manage infrastructure as code - module structure, remote locked state, reviewed plans, policy checks, drift detection, and safe applies.
license: MIT
metadata:
  halx:
    category: cloud-infrastructure
    version: 0.1.0
    maturity: reviewed
    tags: [infrastructure-as-code, terraform, opentofu, state, modules, drift, policy-as-code, ci-cd]
    last_reviewed: "2026-12-17"
    references:
      - https://developer.hashicorp.com/terraform/docs
      - https://opentofu.org/docs/
      - https://www.terraform.io/docs/language/state/index.html
---

# Terraform / OpenTofu (IaC)

## Mission and Scope

Manage cloud resources declaratively with reviewable plans, isolated environments, locked remote state, pinned providers, reusable modules, policy checks, and drift detection - so infrastructure changes are as auditable as code changes.

OpenTofu and Terraform share the language and workflow; command names differ slightly (`tofu` vs `terraform`). Use whichever your organisation supports.

## When to Use

Use when:

- Provisioning or changing cloud infrastructure.
- Multiple environments must stay consistent.
- Auditing "who changed what" for infrastructure.
- Migrating manual console resources into code.

When not to use:

- A one-off experiment in a sandbox account (console is fine).
- Application configuration that belongs in the app's config system.
- When nobody will maintain the state (abandoned IaC is worse than manual).

## Required Inputs

- Provider(s) and versions, target environments/accounts.
- State backend (S3+GCS/Azure Blob + lock, or Terraform Cloud).
- Resource inventory and ownership.
- Team workflow (PR-based applies).
- Secrets strategy (never in code).

## Workflow

### 1. Structure the repository

```text
modules/
├── network/        # reusable, versioned
├── service/        # generic service infra
└── database/
environments/
├── dev/            # backend config, provider, module calls
├── staging/
└── prod/           # separate state, separate credentials, approval required
```

One state per environment (and per blast radius). Small states apply faster and fail smaller. Do not put all environments in one state.

### 2. Remote, locked, encrypted state

```hcl
terraform {
  required_version = ">= 1.8"
  backend "s3" {
    bucket         = "example-tfstate"
    key            = "prod/network/terraform.tfstate"
    region         = "eu-west-1"
    use_lockfile   = true # DynamoDB locking on older versions
    encrypt        = true
  }
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 6.0" }
  }
}
```

Rules: never commit state or `.terraform/`; commit `.terraform.lock.hcl` (provider checksums); encrypt the backend and restrict access (state contains secrets); use one backend key per environment.

### 3. Pin versions

Pin Terraform/OpenTofu (`required_version`), providers (`~>`), and modules (git tag or registry version). Upgrade deliberately with a plan review.

### 4. Write modules with clear contracts

```hcl
variable "vpc_cidr" {
  type        = string
  description = "CIDR for the VPC"
  validation {
    condition     = can(cidrhost(var.vpc_cidr, 0))
    error_message = "vpc_cidr must be a valid CIDR block."
  }
}

output "vpc_id" {
  value       = aws_vpc.this.id
  description = "ID of the created VPC"
}
```

Rules: typed variables with descriptions and validation, minimal required inputs, sensible defaults, outputs for consumers, no secrets in outputs, versioned modules. Avoid a module per resource - modules should represent a meaningful boundary.

### 5. Plan in CI, apply through the pipeline

```bash
terraform fmt -check -recursive
terraform init -backend-config=...
terraform validate
terraform plan -out=tfplan -lock-timeout=60s
# review the plan: creates/updates/destroys, IAM changes, replacements
terraform show -no-color tfplan
terraform apply tfplan
```

Rules: no local `terraform apply` against production; the plan artifact is reviewed; destroys and replacements are highlighted and require explicit approval; applies run with a scoped deploy role (OIDC, not static keys); concurrency controlled by state locking.

### 6. Read plans adversarially

Look for: unexpected `destroy`/`replace` (`forces replacement`), IAM widening, security group `0.0.0.0/0`, public buckets, changed default VPC, resource renames causing recreation. `-target` is a debugging tool, not a workflow.

### 7. Manage resource lifecycle

```hcl
resource "aws_db_instance" "main" {
  # ...
  deletion_protection = true
  lifecycle {
    prevent_destroy = true
    ignore_changes  = [password] # only with a real reason
  }
}
```

Renaming resources: use `moved` blocks (and `import` for existing resources) instead of destroy/recreate.

### 8. Secrets

Do not put secrets in `.tf` or variable files. Read them from a secret manager via data sources at apply time - but know that values referenced in resources can still land in state. Encrypt and restrict state; rotate after any exposure. Mark sensitive outputs (`sensitive = true`) - that only hides CLI output, not state.

### 9. Policy and scanning

Run `tflint`, `checkov`/`tfsec`/`trivy config`, and OPA/Conftest policies in CI (no public buckets, required tags, encryption, no wildcard IAM). Policy failures block the merge.

### 10. Testing and drift

- `terraform test` (1.6+) or Terratest for module behaviour.
- Plan in CI on a schedule to detect drift; reconcile by importing or changing code - not by quietly applying console changes.
- `terraform state list/mv/rm` carefully, with backups.

## Decision Guide

| Question | Rule |
| --- | --- |
| Workspaces or directories? | Directories for environment isolation; workspaces only for light variants with identical config. |
| Module or direct resource? | Module when used 2+ times or a clear boundary; direct for one-off.
| Managed or hand-written state? | Always generated by Terraform - never edit state by hand (except `state mv` with backup).
| Drift: apply or accept? | Fix code to match reality or import; console changes must be recorded.
| Provider upgrade? | Separate PR, plan review, changelog read.
| Plan looks empty? | Verify you are in the right directory/backend/workspace before trusting it.

## Verification

- `fmt`/`validate`/plan in CI for every PR.
- Plan reviewed: no unexpected destroys/replacements, no IAM/public exposure widening.
- State is remote, locked, encrypted, access-controlled, and never in git.
- Providers and modules pinned; lock file committed.
- Policy checks pass.
- Apply executed by the pipeline with OIDC, not personal credentials.
- Drift checked on schedule.
- Deletion protection on critical resources.
- Secrets not in code; state access restricted and audited.

## Common Mistakes

- Local state or state committed to git.
- `apply` without reading the plan.
- Broad IAM in IaC (admin roles) for convenience.
- Renames without `moved` (destroy/recreate of stateful resources).
- Manual console changes causing drift (or applied over them).
- Unpinned providers causing surprise changes.
- `-auto-approve` in production.
- `-target` as a normal workflow.
- Secrets in variables committed to git.
- Missing backend locking -> concurrent applies corrupting state.
- Not committing the lock file.
- Destroying databases because `prevent_destroy` was missing.

## Security Considerations

State files contain secrets and full resource attributes: encrypt, restrict, audit. CI must use short-lived OIDC credentials with a scoped deploy role, not admin keys. Policy checks guard against public buckets, open security groups, wildcard IAM, and unencrypted resources. Pin provider and module sources (and verify checksums via the lock file) to reduce supply-chain risk. Review plan diffs for security-relevant changes as carefully as code. Back up state before structural changes.

## Deliverables

- Repository structure with blocks and environments.
- Remote backend with locking and encryption.
- Pinned providers/modules and committed lock file.
- Reviewed modules with validation and outputs.
- CI pipeline: fmt, validate, plan artifact, policy checks, apply on approval.
- Drift detection schedule.
- Documented state access and recovery.

## Completion Criteria

- [ ] Remote locked encrypted state per environment; nothing in git.
- [ ] Versions pinned; lock file committed.
- [ ] Modules typed, validated, documented.
- [ ] CI runs fmt/validate/plan and posts the plan for review.
- [ ] Applies only via pipeline with OIDC and approval.
- [ ] Plans reviewed for destroys/replacements/security changes.
- [ ] `moved`/`import` used instead of recreation.
- [ ] Deletion protection on critical resources.
- [ ] Policy checks enforced.
- [ ] Drift detection scheduled.
- [ ] Secrets out of code; state access audited.
