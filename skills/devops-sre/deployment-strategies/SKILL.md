---
name: deployment-strategies
description: Choose how new versions get traffic - rolling, blue-green, canary, shadow, rings, flags - with compatibility, abort criteria, and rollback.
license: MIT
metadata:
  halx:
    category: devops-sre
    version: 0.1.0
    maturity: reviewed
    tags: [devops, deployment, canary, blue-green, rolling, feature-flags, progressive-delivery, rollback]
    last_reviewed: "2026-12-17"
    references:
      - https://sre.google/workbook/canarying-releases/
      - https://martinfowler.com/bliki/BlueGreenDeployment.html
      - https://martinfowler.com/articles/feature-toggles.html
---

# Deployment Strategies

## Mission and Scope

Choose and execute the mechanism by which a new version receives traffic - and the compatibility and analysis rules that make each mechanism safe. This is the pattern catalogue; the operational procedure is `deployment-and-rollback`.

## When to Use

Use when:

- Designing a release pipeline or choosing canary vs blue-green.
- Version skew exists during a rollout (old and new pods serve simultaneously).
- A rollout needs automated abort criteria.
- Feature flags are being considered for decoupling deploy from release.

When not to use:

- The actual deploy/rollback runbook (`deployment-and-rollback`).
- Launch planning (`service-launch`).

## Strategies

| Strategy | How | Rollback | Costs | Use when |
| --- | --- | --- | --- | --- |
| Recreate | Stop old, start new | Slow (downtime) | None extra | Dev, batch, acceptable downtime |
| Rolling | Replace instances gradually | Redeploy old (medium) | None extra | Default for stateless services |
| Blue-green | Two full environments, switch traffic | Instant (switch back) | 2x resources briefly | Need instant rollback and can pay |
| Canary | Small % traffic to new, analyze, promote | Fast (route back) | Small extra | Risky changes, automated analysis |
| Shadow / dark launch | Mirror traffic to new, compare, no user impact | N/A | Extra compute | New dependency/algorithm validation |
| A/B | Split by user cohort for product measurement | Fast | Analysis complexity | Product experiments, not deployments |
| Ring / progressive | Internal -> beta -> 1% -> 10% -> 50% -> 100% | Fast per ring | Process overhead | Mobile apps, global services |
| Feature flag | Deploy dark, enable per cohort | Instant (flag off) | Flag debt | Decoupling release from deploy, kill switches |

## Preconditions for Every Strategy

1. **Backward compatibility during skew.** Old and new versions run simultaneously: API fields must be additive, message schemas compatible, database changes expand/contract (`database-migration`).
2. **Stateless or compatible sessions.** Sessions shared or versioned; no in-memory state that disappears on instance replacement.
3. **Metrics and abort criteria written before rollout.** Error rate, latency, saturation, business KPI, and the exact thresholds.
4. **Rollback path known and tested.**
5. **Warm-up:** caches, connection pools, JIT - account for cold instances in canary metrics.
6. **Traffic shifting mechanism:** LB weights, service mesh, flags, DNS (slowest - avoid for fast rollback).

## Workflow

### 1. Classify the change risk

Low (docs, internal tool), medium (feature logic), high (schema, auth, money, infrastructure), critical (data migration). Higher risk -> canary or blue-green, smaller initial percentage.

### 2. Pick the strategy

```text
Stateless service, normal change -> rolling
Risky change, automated metrics -> canary
Must switch back instantly -> blue-green
New integration, unknown behaviour -> shadow
Long-lived clients (mobile) -> ring/progressive + forced upgrade policy
Behaviour toggle needed -> feature flag (and canary the code)
```

### 3. Define success metrics and analysis

- Technical: error rate, p95/p99 latency, saturation, restarts.
- Business: conversion, checkout success, signup completion.
- Compare against the baseline (same time of day, same traffic mix), not an absolute number.
- Statistical caution: low traffic + short window = noise; require a minimum sample or extend the canary.
- Automate analysis where possible (Argo Rollouts, Flagger) with a hard abort.

### 4. Execute

```text
deploy dark (no traffic) -> smoke test -> shift 1% -> hold -> analyze
-> 10% -> hold -> analyze -> 50% -> hold -> 100% -> soak -> declare
On abort: shift traffic back, keep instances warm, investigate.
```

### 5. Verify compatibility

- Old and new instances serving: check both versions' logs/errors.
- Database: old app works with new schema (expand phase).
- Messages: old consumers can read new events (versioned schema).
- API clients: no breaking change.

### 6. Finish and clean up

Remove the old environment, delete flags after full rollout (flag debt), update runbooks, record the rollout result.

## Decision Guide

| Question | Rule |
| --- | --- |
| Canary or blue-green? | Canary for gradual risk-limiting with metrics; blue-green for instant switchback.
| Flag or redeploy? | Flag for behaviour toggles and kill switches; redeploy for code fixes.
| How long to hold a canary? | Long enough for a meaningful sample - minutes at high traffic, longer (hours) at low.
| Roll back or fix forward? | Roll back if the cause is the release and rollback is fast; fix forward only if rollback is riskier (migration).
| Mobile releases? | Rings + server-driven compatibility; you cannot roll back an app store release.
| Shadow traffic with writes? | Never mirror writes without isolation - mirror reads only, or use a sandbox.

## Verification

- Abort criteria defined before the rollout and actually triggered in a test.
- Both versions compatible during skew (tests with old client/new server and vice versa).
- Rollback executed in staging and timed.
- Canary analysis sample size sufficient.
- Database migration compatible with rollback (expand/contract).
- Metrics/dashboards for canary vs baseline.
- Flags removed after rollout.

## Common Mistakes

- Canary without automated abort - someone must watch, and nobody does at 3 a.m.
- Canary judged on too little traffic.
- Breaking API/DB/message compatibility during skew.
- Rollback that does not actually restore the old state (half-applied migration).
- Shadow traffic duplicating writes.
- Blue-green with a shared database that the new version migrated in place.
- Flags left enabled forever (dead code and unclear state).
- Rolling deploy with `maxUnavailable` taking capacity below the SLO.
- No warm-up, so canary looks bad because of cold starts.
- Comparing canary to a different time of day.
- Rolling back to a version with a known vulnerability.

## Security Considerations

Deploy only signed, verified artifacts. Canary traffic still touches production data - use the same authz/isolation as the full version. Feature flags are privileged controls: audit who can change them. Shadow environments must not receive real write traffic or secrets beyond what they need. Rollback to an older image may reintroduce fixed vulnerabilities - check before rolling back. Canary analysis dashboards and deploy logs must not expose secrets. Traffic-shifting credentials (LB/mesh) are production access - protect them.

## Completion Criteria

- [ ] Change risk classified and strategy chosen accordingly.
- [ ] Abort criteria defined before rollout and proven in a test.
- [ ] Old and new versions compatible during skew (API, DB, messages).
- [ ] Rollback path tested and timed.
- [ ] Canary sample size sufficient for the analysis.
- [ ] Traffic shifting mechanism supports fast rollback.
- [ ] Flags removed after full rollout.
- [ ] Rollout result recorded and runbooks updated.
