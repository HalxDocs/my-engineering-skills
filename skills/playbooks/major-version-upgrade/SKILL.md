---
name: major-version-upgrade
description: Upgrade a runtime, framework, or database major version safely - breaking-change inventory, test hardening, staged rollout, rollback, and deprecation cleanup.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, upgrade, migration, dependencies, runtime, database, breaking-changes]
    last_reviewed: "2026-12-16"
    references:
      - https://endoflife.date/
      - https://kubernetes.io/releases/
---

# Major Version Upgrade Playbook

## Purpose

Move to a new major version of a runtime, framework, database, or platform with a tested plan - understanding breaking changes, hardening tests first, rolling out gradually, and keeping a rollback.

## When to Use

Use for:

- A runtime upgrade (Go, Node, Python, Java, .NET).
- A framework major upgrade (Django, Rails, React, Spring, Kubernetes).
- A database engine major version.
- An OS base image or platform component with breaking changes.

When not to use:

- Patch/minor upgrades within compatibility guarantees - normal dependency flow (still test).
- A rewrite/replacement (architecture review).

## Roles

| Role | Responsibility |
| --- | --- |
| Upgrade owner | Plan, execute, verify |
| Application owners | Fix breakages in their code |
| DBA/platform | Database/cluster upgrades |
| SRE | Rollout, monitoring, rollback |
| Security | Confirm support/CVE posture |

## Required Information

```text
- Current and target versions, support/EOL dates
- Release notes for EVERY skipped major (and intermediate minors if required)
- Official migration guide and removed/deprecated APIs
- Dependency compatibility matrix (libraries, drivers, plugins, extensions)
- Test suite status and coverage of risky areas
- Deployment topology and rollback capability
- Maintenance window and communication needs
```

## Procedure

### 1. Read before upgrading

- Read release notes and the migration guide end to end.
- List breaking changes that apply to your code, dependencies, configuration, CI images, and deployment manifests.
- Check EOL dates for the target and all dependencies.
- Determine upgrade path: some systems allow jumping majors, some require intermediate versions (databases, Kubernetes +/- one minor).

### 2. Harden the safety net first

- Ensure tests pass on the current version; fix pre-existing failures before upgrading (otherwise you cannot tell what the upgrade broke).
- Add tests around the risky areas identified from release notes.
- Check test coverage of configuration loading, serialization, and error handling - where upgrades usually bite.

### 3. Prepare the code

- Upgrade dependencies to versions supporting the target first.
- Fix deprecation warnings while still on the old version (small, reversible commits).
- Update CI images, Dockerfiles, manifests, and tooling versions.
- Update configuration for changed defaults (do not blindly accept new insecure defaults, but do not blindly keep old ones either - understand each).

### 4. Choose the rollout strategy

| Situation | Strategy |
| --- | --- |
| Application runtime | Canary one instance/one service, then fleet |
| Framework | Deploy a branch to staging, then one low-risk service |
| Database | Replica upgrade -> test reads -> controlled failover, or logical replication to a new cluster |
| Kubernetes | One minor at a time, control plane then nodes, with workload compatibility checks |
| OS/base image | Rebuild images, canary nodes |

Prefer a parallel environment (blue-green) when rollback in place is risky.

### 5. Rehearse

- Run on a staging/pilot environment with production-like data.
- Measure performance before/after (upgrades can regress latency or memory).
- Run the full functional suite plus load test.
- Record the exact commands and the rollback procedure.
- Test the rollback itself.

### 6. Execute

- Backup first (database, config, state).
- Announce and freeze unrelated changes.
- Upgrade in stages; verify after each.
- Watch error rate, latency, memory, CPU, logs, and business metrics.
- Stop conditions written: new error class, latency > X, data mismatch -> roll back.

### 7. Verify

- Full test suite (unit, integration, contract, e2e smoke).
- Performance comparison.
- Logs free of new warnings/errors.
- Data integrity (especially database upgrades: checksums, row counts, replication).
- All features smoke-tested by a human or agent.
- Security posture: no new insecure defaults, dependencies patched.

### 8. Rollback

Know it before you start: redeploy old version (compatible schema!), restore backup (data loss window!), or switch traffic back. Database upgrades are the hard case - often forward-only after the upgrade begins, so the decision point is before.

### 9. Clean up

- Remove compatibility shims and deprecation workarounds.
- Update docs, CI, and dependency pins.
- Close the tracking issue with the evidence.

## Decision Points

| Decision | Rule |
| --- | --- |
| Upgrade now or later? | Before EOL, with a buffer - not at the last minute. |
| Jump versions? | Follow the vendor's supported path. |
| In place or parallel? | Parallel when rollback in place is impossible or risky. |
| Maintenance window? | If downtime is unavoidable, communicate and rehearse it. |
| Blocking dependency not compatible? | Wait, patch it, or replace it - with owner and date. |
| Roll back? | On the written stop conditions, not on discomfort. |

## Safety Considerations

- Never upgrade production without a tested rollback or a forward-fix plan.
- Backup and verify restore.
- One change at a time: do not upgrade the runtime, the framework, and the database in the same window.
- Avoid Friday/holiday windows.
- Keep the old environment warm until verification completes.
- Watch for silent behaviour changes (default timeouts, stricter validation, changed sort collation, TLS defaults).

## Escalation

Escalate to the platform owner for compatibility blocks, to security for CVE-driven urgency, to the service owner for application fixes, and to the executive owner if EOL forces a cutover with risk.

## Deliverables

- Breaking-change inventory mapped to code/config.
- Test hardening commits.
- Rehearsal record with timings and performance data.
- Rollout and rollback runbook.
- Post-upgrade verification report.
- Cleanup of deprecated code.

## Completion Criteria

- [ ] Release notes and migration guide reviewed across all skipped versions.
- [ ] Dependency compatibility resolved.
- [ ] Deprecations fixed before the upgrade.
- [ ] Tests hardened and green pre-upgrade.
- [ ] Rehearsal completed with performance comparison.
- [ ] Backup verified; rollback tested.
- [ ] Staged rollout with stop conditions.
- [ ] Full verification (functional, performance, data, security).
- [ ] Rollback decision recorded.
- [ ] Deprecated paths and shims removed.
- [ ] Docs and CI updated.

## Failure Modes and Anti-Patterns

- Upgrading without reading all skipped release notes.
- Ignoring transitive dependency incompatibility.
- "It compiles, so it works."
- No rollback plan (or an untested one).
- Combining unrelated changes in the upgrade window.
- Accepting new defaults without understanding them.
- Keeping old insecure defaults to avoid fixing code.
- Postponing until EOL forces a rushed upgrade.
- Upgrading databases without checking replication and application compatibility.
- Not measuring performance.
- Not updating CI/deployment images (tests pass locally on a new runtime, production runs old).

## Security Considerations

Major upgrades are a security activity: they patch CVEs and drop unsupported versions. Verify downloads by checksum/signature from official sources; do not disable new security defaults (TLS verification, sandboxing, stricter parsing) to make the upgrade pass - fix the code instead. Check for newly removed crypto algorithms and rotate as needed. Review new permissions or features enabled by default. Coordinate with the security team when the current version has a known exploited vulnerability (emergency path).

## Follow-Up Actions

- Schedule the next upgrade before EOL approaches.
- Add the version to a dependency dashboard.
- Update the runbook with what broke this time.
