---
name: gitops-and-cicd
description: Deliver software safely - CI stages, immutable artifacts, GitOps with Argo CD/Flux, environment promotion, and rollback.
license: MIT
metadata:
  halx:
    category: cloud-infrastructure
    version: 0.1.0
    maturity: reviewed
    tags: [devops, gitops, ci-cd, argocd, flux, deployment, rollback, dora, policy-as-code]
    last_reviewed: "2026-12-16"
    references:
      - https://argo-cd.readthedocs.io/
      - https://fluxcd.io/flux/
      - https://dora.dev/
      - https://slsa.dev/
---

# GitOps and CI/CD

## Mission and Scope

Build a delivery pipeline where every production change is reviewed, tested, built once, signed, and deployed from version-controlled desired state - with fast rollback, drift detection, and policy enforcement.

CI answers "is this good?"; CD answers "what is running where, and how does it get there safely?".

## When to Use

Use when:

- Setting up or reviewing CI/CD for any service.
- Moving from manual deploys to GitOps.
- Designing environments and promotion.
- Rollbacks are slow or untrustworthy.
- Deploy frequency or change failure rate is a problem.

When not to use:

- A one-off script with no deployment.
- Choosing the Kubernetes manifests themselves (kubernetes-production) - complementary.

## Required Inputs

- Repository structure (app repo vs config repo).
- Environments and their protection requirements.
- Artifact registry and signing capability.
- Cluster access model and secrets strategy.
- Test suite and quality gates.
- Rollback and database migration constraints.

## Principles

1. **Build once, promote the artifact.** The same digest is tested and deployed; never rebuild per environment.
2. **Git is the source of truth** for both code and desired deployment state.
3. **Pull-based deployment** (Argo CD/Flux) - the cluster fetches desired state; CI does not hold cluster-admin credentials.
4. **Every change reviewed**, including config and workflow changes.
5. **Rollback is a revert**, not a scramble.
6. **Drift is visible and reconciled.**
7. **Deploy small and often** - smaller changes have lower risk and faster recovery.
8. **Migrations and code are deployed separately** (expand/contract).

## Workflow

### 1. Design the pipeline stages

```text
PR:      lint -> unit -> integration -> build -> scan -> contract -> (optional) preview env
main:    build immutable artifact (digest) -> SBOM -> sign -> push
release: update GitOps repo (image digest, chart version) -> PR -> review -> merge
deploy:  Argo CD syncs environment -> health assessment -> canary/blue-green -> promote
verify:  smoke tests, SLO check -> auto-rollback on failure
```

Rules: CI produces artifacts; CD consumes them. CI should not have write access to production clusters.

### 2. Make artifacts immutable

- Tag with git SHA (and semver for releases), push by digest.
- Deploy by digest, never by mutable tag.
- Sign (cosign) and attach SBOM/provenance; verify at admission.

### 3. GitOps repository layout

```text
deploy/
├── base/                  # shared manifests (Kustomize) or chart
├── environments/
│   ├── dev/
│   ├── staging/
│   └── prod/              # image digest pinned here; promotion = PR
└── platform/              # cluster addons (app-of-apps)
```

Argo CD `Application`/`ApplicationSet` (or Flux `Kustomization`/`HelmRelease`) points at each environment path. Promotion is a pull request changing the digest.

### 4. Configure sync policy deliberately

```yaml
syncPolicy:
  automated:
    prune: true      # remove resources deleted from git - dangerous if git is wrong
    selfHeal: true   # revert manual changes
  syncOptions:
    - CreateNamespace=true
    - PruneLast=true
```

- Automated prune/self-heal is powerful; require protected branches and reviews.
- Use sync waves/hooks for ordering (CRDs, jobs, migrations).
- Health checks must reflect real readiness, not just "applied".
- App-of-apps for platform components; avoid one giant app.

### 5. Manage secrets in CD

Never commit plaintext secrets. Options: External Secrets Operator + cloud secret manager, Sealed Secrets, SOPS + age/KMS. The GitOps controller needs read access to the secret store - scope it tightly.

### 6. Promote through environments

- Dev: automatic on merge.
- Staging: automatic after dev smoke; production-like data shape.
- Prod: PR approval (CODEOWNERS) + canary (Argo Rollouts/Flagger) with analysis on error rate/latency, auto-abort.
- Feature flags decouple deploy from release for risky features.

### 7. Handle database migrations

- Expand/contract: deploy schema change (backward compatible) -> application -> backfill -> remove old.
- Migrations as a separate job/step, never hidden inside pod startup of every replica.
- Rollback plan: prefer forward-fix; know when a migration is irreversible and back up first.
- Test migrations on a production-like snapshot.

### 8. Rollback

```text
Fast path: revert the GitOps commit (Argo CD/Flux reconcile within minutes).
Feature flag kill switch for behaviour.
Image digest revert if config is fine.
Database: forward-fix unless the migration is backward compatible (expand/contract makes this possible).
```

Practice a rollback in staging; measure time to rollback.

### 9. Policy and guardrails

- Admission policies (Kyverno/OPA) for required labels, limits, non-root, signed images, no `latest`.
- Branch protection, required checks, CODEOWNERS for workflows and deploy paths.
- Environment protection rules with required reviewers in CI.
- OIDC federation instead of long-lived cloud keys.

### 10. Measure delivery

DORA-style diagnostics: lead time for changes, deployment frequency, change failure rate, time to restore. Use them to find bottlenecks, not to compare teams.

## Decision Guide

| Question | Rule |
| --- | --- |
| Push or pull deployment? | Pull (GitOps) for clusters; push only to platforms without controllers. |
| One repo or two? | App + config separate when config changes independently or access differs; monorepo is fine with CODEOWNERS. |
| Helm or Kustomize? | Kustomize for overlays of plain YAML; Helm for distributing reusable charts. GitOps supports both. |
| Auto-prune? | Yes with protected git and review; understand the blast radius. |
| Canary or blue-green? | Canary with analysis for most services; blue-green for instant switchback. |
| Approvals? | Required for prod; auto for dev. |
| Migration in pipeline? | Separate, ordered, idempotent, backed up. |
| Rollback trigger? | Automated on SLO/error thresholds during canary; manual otherwise. |

## Verification

- A commit to the app repo produces a signed digest artifact and a GitOps PR.
- Merging the PR deploys, and the deployed digest matches the tested one.
- Canary aborts on injected errors; rollback measured.
- Drift: manual `kubectl` change reverted (or reported) by the controller.
- Secrets never appear in git (scan).
- Admission policy rejects unsigned `latest` images (test).
- Migration expand/contract tested with old and new app versions simultaneously.
- Pipeline permissions are minimal; no long-lived cloud credentials.
- Rollback drill completed.

## Common Mistakes

- **Rebuilding per environment** - different artifact, untested binary in prod.
- **Mutable tags** in deployment.
- **CI with cluster-admin credentials** pushed into the cluster.
- **Manual `kubectl apply` in prod** with no record.
- **Auto-prune with a misconfigured git path** - deleting production.
- **Secrets in git**.
- **Migrations at app startup** from every replica.
- **No rollback plan** or never tested.
- **Giant monorepo app with no ownership**.
- **Pipelines that are not required checks** - the merge button bypasses them.
- **Long-lived AWS keys in GitHub secrets** instead of OIDC.
- **Unpinned actions**.
- **Flaky tests retried to green**.
- **Deploy frequency measured but never acted on**.

## Security Considerations

The CI/CD system is a production system: compromise means shipping anything. Enforce least-privilege tokens, OIDC short-lived credentials, pinned actions by SHA, protected branches, required review for workflow and deployment files, environment approvals, and signed artifacts verified at admission. Secrets must be scoped per environment and never exposed to fork PRs. The GitOps repo holds production configuration - protect it like production code, and audit who can merge.

## Deliverables

- Pipeline definition (CI stages, gates, artifact process).
- GitOps layout and sync policy.
- Environment promotion and approval flow.
- Secrets strategy.
- Migration and rollback procedures.
- Policy-as-code guardrails.
- Delivery metrics.

## Completion Criteria

- [ ] Build once, promote by digest; artifacts signed and verified.
- [ ] CI gates required and fast; flaky tests not retried silently.
- [ ] GitOps pull-based deployment with reviewed desired state.
- [ ] Sync policy deliberate (prune/self-heal understood).
- [ ] Secrets via external store; none in git.
- [ ] Environment promotion with approvals and canary analysis.
- [ ] Expand/contract migrations with tested compatibility.
- [ ] Rollback drilled and timed.
- [ ] Admission policies and branch protections enforce standards.
- [ ] Least-privilege credentials (OIDC), actions pinned.
- [ ] Delivery metrics tracked.
