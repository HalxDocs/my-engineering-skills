---
name: secrets-management
description: Keep credentials out of code, logs, and artifacts - secret managers, workload identity, rotation, leak response, and scanning.
license: MIT
metadata:
  halx:
    category: security-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [security, secrets, vault, kms, rotation, leak-response, supply-chain, ci-cd]
    last_reviewed: "2026-12-16"
    references:
      - https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html
      - https://developer.hashicorp.com/vault/docs
      - https://docs.github.com/en/actions/security-guides/using-secrets-in-github-actions
---

# Secrets Management

## Mission and Scope

Give workloads the credentials they need without ever storing them in code, images, logs, or chat: centralize secrets, prefer short-lived workload identity, scope and audit access, rotate, and respond correctly when a leak happens.

## When to Use

Use when:

- A service needs a database password, API key, TLS key, signing key, or webhook secret.
- Setting up CI/CD credentials.
- Reviewing a diff or artifact for leaked credentials.
- Responding to a suspicious key or a scanner finding.
- Designing local development versus production configuration.

When not to use:

- Non-sensitive configuration (timeouts, feature flags) - that is configuration, not secrets.
- You need identity for users - that is authentication.

## Required Inputs

- The secrets inventory: what exists, who needs it, where it is stored now.
- Platforms: cloud, Kubernetes, CI, local dev.
- Rotation capabilities of each credential.
- Access control and audit requirements.
- Incident policy for leaks.

## Principles

1. **Centralize**: one secret manager per organization/environment, not thirty `.env` files.
2. **Minimize**: fewest secrets, narrowest scope, shortest lifetime.
3. **Prefer identity over secrets**: workload identity (Kubernetes SA, cloud IAM roles, OIDC federation, mTLS, SPIFFE) issues short-lived credentials - nothing long-lived to steal.
4. **Encrypt**: at rest (KMS) and in transit (TLS).
5. **Audit**: who read which secret, when.
6. **Rotate**: scheduled for long-lived, immediately on suspicion.
7. **Separate environments**: dev/staging/prod secrets are different, never shared.
8. **Never log**: redact by construction.

## Workflow

### 1. Inventory and classify

```markdown
| Secret | Needed by | Current store | Lifetime | Rotation |
| DB password | api, worker | .env on host | 1 year | manual |
| Stripe key | api | env var in CI | long | provider |
| Signing key | auth | KMS | 90 days | supported |
```

### 2. Choose the storage per environment

| Environment | Recommended |
| --- | --- |
| Cloud runtime | Cloud secrets manager + workload identity (no static creds in pods) |
| Kubernetes | External Secrets Operator / Secrets Store CSI driver; never plain ConfigMaps; encryption at rest for Secrets |
| CI/CD | Platform secret store with masking, scoped per environment, OIDC to cloud instead of static keys |
| Local dev | `.env` gitignored, or SOPS/age-encrypted files, or a dev vault; use test credentials, never production |
| On-prem | Vault or equivalent with audit |

Anti-patterns: secrets in `values.yaml`, Dockerfiles, build args, CI logs, frontend bundles, Jupyter notebooks, test fixtures.

### 3. Inject at runtime

- Environment variables are convenient but visible via `/proc`, crash dumps, and `docker inspect` - prefer file mounts (tmpfs) for high-value secrets.
- Read once at startup, keep in memory, never print the config struct (`%+v` leaks).
- Kubernetes: mount as files or use CSI driver; avoid baking into images.
- Do not pass secrets as CLI flags (`ps` leaks).

### 4. Scope and authorize access

- Per-secret ACLs: the billing service reads only billing secrets.
- Human access is break-glass, audited, time-boxed.
- CI: environment-scoped secrets, protected branches, required reviewers for production.
- No shared "ops" super-secret.

### 5. Rotate

- Automate where the provider supports it (DB credentials via Vault dynamic secrets, cloud IAM short-lived).
- Schedule: TLS 90 days (automated), API keys per provider policy, DB credentials 30-90 days or dynamic.
- Rotation must be zero-downtime: dual-validity window (new secret accepted while old is drained).
- Test rotation: an untested rotation is a future outage.

### 6. Respond to a leak

```text
1. Assume compromise. Revoke/rotate immediately - do not wait to understand how it leaked.
2. Audit usage (provider logs, access logs) for the credential's lifetime.
3. Scope the blast radius: what could it access? Check for data access, spend, lateral movement.
4. Remove from the source (code, log, artifact) and, if public, from history - but rotation is the real fix.
5. Notify per policy (security team, customers if data was exposed, regulators if required).
6. Postmortem: how did it get there, which control failed, how is it prevented next time.
```

Deleting the commit/history does **not** un-leak a secret - it may already be copied. Rotate first.

### 7. Prevent recurrence

- Pre-commit scanning (`gitleaks`, `detect-secrets`) and CI scanning (history included).
- `.gitignore` for `.env`, keys, dumps.
- Secret scanning alerts on the hosting platform.
- Review templates that reference `${SECRET}` from the manager, not literal values.
- Redaction in logging libraries and error reporting.

## Decision Guide

| Question | Rule |
| --- | --- |
| Env var or file? | File (tmpfs) for high-value; env for lower-risk and compatibility. |
| Static key or workload identity? | Identity whenever the platform supports it. |
| Where for local dev? | Gitignored `.env` with non-production credentials, or encrypted files. |
| Rotate how often? | As short as operationally possible; dynamic secrets if available. |
| Secret in CI logs? | Never echo; mask; fail the job if printed. |
| Kubernetes? | External secret operator + encryption at rest + RBAC + network policy. |
| Emergency? | Revoke first, investigate second. |

## Verification

- Secret scan of the full git history and working tree is clean.
- No secrets in built images/artifacts (`docker history`, layer scan, bundle grep).
- Workloads authenticate via identity where possible (no long-lived keys in pods).
- Access audit shows least privilege.
- Rotation executed successfully in staging.
- Leak drill: rotate a test secret and confirm old one stops working.
- Logs sampled for accidental secret output.
- `.env` files ignored; templates use placeholders.

## Common Mistakes

- **Committing `.env`** "just this once".
- **Removing a secret in a later commit** - history keeps it.
- **Secrets in Docker layers/build args** - layers are recoverable.
- **Logging config structs** (`%+v`) with secrets.
- **Same secret across environments** or teams.
- **Long-lived static keys** where identity exists.
- **Sharing via chat/tickets/wikis.**
- **Secrets in frontend bundles** (anything shipped to a browser is public).
- **Untested rotation** breaking at 3 a.m.
- **Assuming private repo = safe.**
- **Storing secrets in CI variables visible to fork PRs.**
- **Not revoking after a leak** because "it was only internal".

## Security Considerations

Secrets are the highest-value target in most breaches. Assume any secret that ever touched a disk, log, or network may leak: minimize lifetime, scope, and blast radius. Encrypt backups too (they contain the database and often the keys). Restrict who can deploy or read the secret store - access to it is production access. Audit and alarm on unusual secret access. When in doubt, rotate.

## Deliverables

- Secrets inventory with owner, scope, lifetime, rotation method.
- Central store configuration per environment.
- Workload identity setup (where possible).
- Injection mechanism and redaction rules.
- Rotation automation and a tested procedure.
- Leak-response runbook.
- Scanning in pre-commit and CI.

## Completion Criteria

- [ ] Inventory complete with owners and rotation.
- [ ] No secrets in code, history, images, logs, or bundles (verified by scans).
- [ ] Central store with per-secret ACLs and audit.
- [ ] Workload identity preferred; static keys minimized and scoped.
- [ ] Runtime injection without exposing values (no flags/prints).
- [ ] Rotation automated or scheduled and tested.
- [ ] Leak-response runbook exists and revocation is fast.
- [ ] Pre-commit and CI scanning enabled.
- [ ] Environment separation enforced.
