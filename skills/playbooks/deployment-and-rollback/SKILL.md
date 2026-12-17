---
name: deployment-and-rollback
description: Ship changes safely - pre-deploy checks, canary watch, written abort criteria, rollback vs fix-forward, and post-deploy verification.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, deployment, rollback, canary, blue-green, feature-flags, change-management]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/workbook/canarying-releases/
      - https://martinfowler.com/bliki/BlueGreenDeployment.html
---

# Deployment and Rollback Playbook

## Purpose

Change production without breaking it and, when it does break, return to a known-good state quickly and deliberately - with a record of what happened.

## When to Use

Use for every production change: code deploy, config change, feature flag, schema migration (paired with `database-migration`), infrastructure change, dependency upgrade.

When not to use:

- Local development changes.
- During an active incident, unless the change *is* the mitigation - then coordinate with the IC and keep it minimal.

## Roles

| Role | Responsibility |
| --- | --- |
| Change author | Prepares, tests, rolls back if needed |
| Reviewer | Approves the change and the rollback plan |
| Deployer | Executes the pipeline (often the author) |
| On-call | Watches, declares incident if impact |
| IC | If an incident is declared |

## Required Information

```text
- What changes and why (PR/ADR/ticket)
- Risk tier and blast radius (who is affected if it fails)
- Canary/rollout plan and watch metrics
- Abort criteria written BEFORE deploy
- Rollback procedure and its expected duration
- Migration compatibility (old and new app versions during rollout)
- Feature flag / kill switch
- Communication needs (user-visible changes?)
```

## Procedure

### 1. Pre-deploy checks

- [ ] CI green: tests, lint, security scans, contract tests
- [ ] Reviewed and approved
- [ ] Artifact immutable (digest), signed
- [ ] Migration state verified (expand done; not contract-only)
- [ ] Rollback tested or mechanically obvious
- [ ] Abort criteria written
- [ ] On-call aware; no change freeze / active incident
- [ ] Dashboards open

### 2. Choose the strategy

| Strategy | Use when |
| --- | --- |
| Rolling update | Default, healthy multi-replica service |
| Canary | Risky changes, need automated analysis |
| Blue-green | Instant switchback matters |
| Dark launch / shadow | New dependency or algorithm, compare without impact |
| Feature flag | Decouple deploy from release; kill switch needed |
| Maintenance window | Unavoidable downtime; communicated |

### 3. Deploy small

One logical change per deploy. Big-bang deploys hide which change broke what.

### 4. Watch

For the bake period (canary: 10-30 min minimum; rolling: until all replicas are new plus a soak):

```text
Golden signals: error rate, latency p95/p99, saturation (CPU, memory, connections),
                traffic.
Business:      orders/min, logins, queue depth, support tickets.
Data:          integrity checks, replication lag, deadlocks.
```

Compare against the baseline from before the deploy - not against an absolute threshold you invented.

### 5. Decide

| Observation | Action |
| --- | --- |
| Within baseline | Continue / announce success |
| Slightly worse | Pause, investigate, decide with data |
| Abort criterion hit | Roll back now; diagnose after |
| Data integrity issue | Roll back + incident immediately |
| Security signal | Roll back + security process |

### 6. Rollback (or fix forward)

Rollback paths, fastest first:

1. **Feature flag off** (seconds) - if the change is flag-gated.
2. **Redeploy previous digest** (minutes) - pipeline rollback.
3. **GitOps revert** (minutes) - desired state back.
4. **Database forward-fix** - when the migration is not backward compatible; this is why expand/contract is mandatory.

Do not roll back a destructive migration blindly - check the `database-migration` playbook.

After rollback: verify the metrics return to baseline, notify, and open a ticket to analyze. Do not leave the bad change half-applied (e.g. new config with old code).

### 7. Post-deploy verification

- SLIs at baseline for the bake period.
- Key user journeys smoke-tested.
- Logs clean of new error classes.
- Data integrity checked for writes.
- Cost/saturation normal.
- Record the deploy (version, digest, time, result) in the changelog/release notes.

## Decision Points

| Decision | Rule |
| --- | --- |
| Deploy now or wait? | No active incident, no freeze, people available. |
| Roll back or fix forward? | Roll back if the change is the likely cause and rollback is fast/safe. Fix forward if rollback is riskier (migration), documented. |
| Flag off or redeploy? | Flag is faster; redeploy if code is broken regardless of flag. |
| Canary percentage? | Start small (1-5%) for risky changes. |
| Extend the bake? | If the signal is ambiguous and traffic is low - collect more data instead of guessing. |
| Hotfix bypass? | Allowed for SEV1 with reviewer + rollback, never silently. |

## Safety Considerations

- One change at a time; no unrelated changes during an incident.
- Written abort criteria prevent rationalization under pressure.
- Rollback must be as tested as the deploy.
- Database compatibility across versions is non-negotiable for zero-downtime.
- Watch data integrity, not only 5xx.
- Deploying during peak traffic multiplies blast radius - choose the window deliberately.
- Keep the previous artifact available (registry retention).

## Escalation

Escalate to the IC when user impact persists after rollback, to the service owner when the cause is unclear, and to the release manager for pipeline failures. If rollback fails, treat it as an incident immediately (SEV accordingly).

## Deliverables

- Change record: version/digest, plan, metrics before/after, decision.
- Rollback executed (if needed) with verification.
- Updated changelog/release notes.
- Ticket for any regression analysis.

## Completion Criteria

- [ ] Pre-deploy checklist complete.
- [ ] Abort criteria defined before deploy.
- [ ] Canary/soak observed with baseline comparison.
- [ ] Rollback path known and tested.
- [ ] Post-deploy verification done.
- [ ] Record acknowledged in release notes.
- [ ] Regressions ticketed or rolled back.

## Failure Modes and Anti-Patterns

- **Deploying without a rollback plan** (or with an untested one).
- **Changing several things at once.**
- **Throwing the change over the wall** and not watching.
- **Ignoring warnings** because the deploy "succeeded" (pods ready is not user success).
- **Rollback that is not the previous state** (partial config, mixed versions).
- **Rolling back a migration** without checking compatibility.
- **Hotfix without review** and without a follow-up.
- **Deploying during an incident** without IC coordination.
- **Manual kubectl mutations** with no record.
- **Success declared without data-integrity checks.**

## Security Considerations

- Deploy only signed, verified artifacts from the trusted pipeline; no local builds to production.
- Pipeline credentials are least-privilege; no long-lived keys.
- Release notes and dashboards must not contain secrets or sensitive customer details.
- Rollback to an older image may reintroduce known vulnerabilities - check, and prefer fixing forward if the old version is unsafe.
- Feature flags are privileged: control and audit who can toggle them.
- Emergency access is break-glass, logged, and reviewed.
