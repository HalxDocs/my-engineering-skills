---
name: multi-region-architecture
description: Run across regions with explicit trade-offs - active-passive vs active-active, replication lag, conflict resolution, residency, and tested failover.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, multi-region, replication, failover, data-residency, active-active, consistency]
    last_reviewed: "2026-12-17"
    references:
      - https://aws.amazon.com/builders-library/timeouts-retries-and-backoff-with-jitter/
      - https://docs.aws.amazon.com/whitepapers/latest/disaster-recovery-workloads-on-aws/disaster-recovery-workloads-on-aws.html
      - https://www.allthingsdistributed.com/2022/07/patterns-for-building-multi-region-applications.html
---

# Multi-Region Architecture

## Mission and Scope

Design systems that run in more than one region with explicit choices per data set: latency, availability, consistency, durability, data residency, and conflict handling - plus a failover you have actually tested.

Multi-region is a data-consistency problem wearing an infrastructure costume.

## When to Use

Use when:

- Users are global and latency matters.
- Regulatory or contractual data residency requires regional handling.
- Availability must survive a region outage.
- You are asked to "go multi-region" and need to price the complexity honestly.

When not to use:

- Single-region with good backups and a tested restore meets the RTO - much cheaper.
- The business need is only read latency - CDN/edge caching may suffice.
- You have not tested single-region DR yet (`disaster-recovery` first).

## Required Inputs

- Per-data-set requirements: consistency, RPO/RTO, residency, write locality.
- User distribution and latency targets.
- Budget (egress, duplication, operations).
- Regulatory constraints and counsel input.
- Current single-region DR capability.

## Patterns

| Pattern | Writes | Reads | RPO | Complexity | Use |
| --- | --- | --- | --- | --- | --- |
| Backup/restore (cross-region) | One region | One region | Hours | Low | Baseline DR |
| Pilot light / warm standby | One region | One region (standby idle) | Minutes | Medium | Faster recovery |
| Active-passive (failover) | One region | Local reads possible | Seconds-minutes | Medium | Most businesses |
| Active-active reads | One region | All regions | Depends on replication | Medium | Global read latency |
| Active-active writes | All regions | All regions | Seconds (async) or zero (sync, slow) | Very high | Only with conflict-free data |
| Cell / home-region per tenant | Tenant's region | Tenant's region | Bounded | High but tractable | Residency + blast radius |
| Global service + regional data | Global control plane | Regional data | Per data set | High | Enterprise SaaS |

Default recommendation: **active-passive or cell-based**, not multi-writer active-active.

## Workflow

### 1. Classify every data set

```markdown
| Data | Residency | Consistency needed | Write locality | RPO | Strategy |
| Payments ledger | Region-bound | Strong (linearizable) | Home region | 0 | Single writer per tenant, synchronous within region |
| User profile | Region-bound | Read-your-writes | Home | 1 min | Home region primary |
| Product catalog | Global | Eventual | Any | 1 h | Replicate read-only |
| Audit log | Region-bound | Append-only | Home | 0 | Durable before ack |
```

### 2. Decide consistency per operation

- Synchronous cross-region replication: strong but pays cross-region latency and loses availability when a region is unreachable.
- Asynchronous: fast, but RPO = replication lag and conflicts on multi-writer.
- Quorum across regions: 3 regions tolerate 1 failure; 2 regions tolerate 0 without losing consistency or availability (majority of 2 is 2).

A two-region active-active setup is a trap: a partition leaves neither side with a quorum, or both accept writes and diverge.

### 3. Choose the topology per tenant or data set

Cell-based (each tenant homed to a region) gives residency, blast-radius isolation, and avoids write conflicts. Global directories route by tenant. It is usually the best complexity/value trade-off for SaaS.

### 4. Traffic management

GeoDNS/anycast to the right region, health checks, and deterministic failover. Avoid routing based on client-supplied headers alone. Consider latency-based routing with explicit failover.

### 5. Write-conflict policy (if multi-writer)

Name the policy before designing: server-authoritative home region (no true multi-writer), last-write-wins (loses data - say so), domain merge rules, or CRDTs (where semantics exist). Test concurrent writes from two regions.

### 6. Failover design

- Fencing: the old primary must stop writing before the new one starts (split-brain is the classic disaster).
- DNS/LB switch is not instant - clients cache; use short TTLs or an anycast/global LB.
- Data loss window (RPO) stated and accepted by the data owner.
- Failback plan - often harder than failover.
- Quorum: if the surviving region has a minority, the system must refuse rather than diverge.

### 7. Operations

- Deploy in order with compatibility (expand/contract across regions).
- Schema migrations region by region, backward compatible.
- Config consistency via version-controlled deploy.
- Secrets replicated to every region (or you cannot recover).
- Test region failure regularly (game day): measure actual RTO/RPO.

## Decision Guide

| Question | Rule |
| --- | --- |
| Multi-region now? | Only with a stated requirement (latency, residency, availability) and a tested single-region DR first. |
| Active-active writes? | Almost never for transactional data; consider CRDTs only for data that tolerates merge semantics. |
| Sync or async replication? | Sync for zero RPO within a latency budget; async otherwise, with a stated RPO.
| Two regions? | For DR only (active-passive). For HA quorum you need 3 (or a witness).
| Tenant homing? | Best for residency and isolation in SaaS.
| Who decides failures? | Automated failover with fencing + manual confirmation for data loss decisions. |

## Verification

- Region failure simulated: traffic fails over, RTO/RPO measured and within contract.
- Split-brain impossible (fencing tested: old primary cannot write).
- Conflict policy tested with concurrent regional writes (if multi-writer).
- Data residency verified: tenant data stays in its region (audit query).
- Latency per user region measured.
- Backups/keys/secrets available in the surviving region.
- Deploy and migration across regions tested.
- Failback tested.
- Cost measured (egress, duplication).

## Common Mistakes

- Two-region active-active writes with no conflict policy.
- Assuming failover is instant (DNS caching).
- No fencing -> split brain and divergent data.
- Backups or KMS keys only in the primary region.
- Quorum math ignored (2-region cluster cannot tolerate one region down while staying consistent).
- Cross-region synchronous calls in the request path for every operation.
- Residency assumed rather than proven.
- Failover never tested; RTO is a wish.
- Failback forgotten.
- Region-specific config drift.
- Clock-based conflict resolution across regions.

## Security Considerations

Data residency is a legal constraint: enforce and prove regional placement, restrict cross-region access, and involve counsel for transfer mechanisms. Replicate *access credentials* safely (KMS keys, secrets) - losing them in a failover is an outage. Audit cross-region data access. Identity providers and control planes are single points of failure - ensure they have regional resilience or documented failure behaviour. Failover must not accidentally route a tenant's data to a disallowed region.

## Deliverables

- Data classification table with residency/consistency/RPO per data set.
- Topology decision (active-passive, cell, active-active) with rationale.
- Traffic and failover design with fencing.
- Replication strategy and conflict policy.
- Migration/deploy sequencing across regions.
- Tested failover and failback results.
- Cost estimate.

## Completion Criteria

- [ ] Every data set classified (residency, consistency, RPO/RTO).
- [ ] Topology justified per data set.
- [ ] Quorum and split-brain analysis documented.
- [ ] Fencing verified.
- [ ] Conflict policy defined and tested if multi-writer.
- [ ] Residency enforced and verified.
- [ ] Keys/secrets/backups available in every region.
- [ ] Failover and failback drilled with measured RTO/RPO.
- [ ] Cross-region latency and cost measured.
- [ ] Deploy/migration sequencing documented.
