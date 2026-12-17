# Technical Design: <Title>

- **Status:** draft | in review | accepted | superseded
- **Author(s):**
- **Reviewers:**
- **Date:**
- **Related:** <ADR, tickets, incident>

## Problem and Goals

What problem, for whom, and why now. One paragraph.

## Non-Goals

Explicitly out of scope.

## Requirements

### Functional
- R1: ...

### Quality attributes
- Q1: availability 99.9%, p95 read < 200 ms at 10x current traffic
- Q2: payments must never be lost or duplicated
- Q3: tenant data isolation, retention 30 days

## Capacity Estimates

Show assumptions and math.

```text
Assumed: 1M monthly users, 10% DAU, 3 req/user/day => 300k req/day
Peak factor 10x => ~35 req/s
Payload 5 KB => ~175 KB/s ingress; 550 GB/year storage
```

## Interfaces

```text
POST /v1/orders  -> 201 Order | 400 | 409 | 429
Event: order.created  { id, tenant_id, total, created_at }  at-least-once, keyed by order_id
```

Authn/authz per operation, idempotency, error semantics, versioning policy.

## Data Model

```text
orders(id, tenant_id, status, total_minor, currency, created_at)
index: (tenant_id, created_at desc)
```

Access patterns, consistency needs, retention, classification.

## Proposed Design

Diagram (C4 container level), components with one-sentence responsibilities, key flows (sequence or numbered).

## Alternatives Considered

| Option | Pros | Cons | Reversibility |
| --- | --- | --- | --- |

Decision and why. What evidence would change it.

## Failure Modes

| Failure | Detection | Impact | Mitigation | Recovery |
| --- | --- | --- | --- | --- |

## Security and Privacy

Data classification, trust boundaries, authn/authz, secrets, abuse cases, threat model link.

## Observability and Operations

SLIs/SLOs, dashboards, alerts, runbook, on-call owner.

## Rollout, Migration, and Rollback

Feature flag, canary, expand/contract migration, rollback criteria and procedure.

## Cost

Dominant cost driver and estimate.

## Open Questions

| Question | Owner | Needed by |
| --- | --- | --- |

## References

- Primary sources, benchmarks (with methodology), prior art.
