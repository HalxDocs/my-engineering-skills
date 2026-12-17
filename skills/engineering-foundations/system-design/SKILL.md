---
name: system-design
description: Design a system from requirements and constraints - capacity, interfaces, data, failure modes, trade-offs, and rollout.
license: MIT
metadata:
  halx:
    category: engineering-foundations
    version: 0.1.0
    maturity: reviewed
    tags: [system-design, architecture, capacity-planning, trade-offs, design-review]
    last_reviewed: "2026-12-16"
    references:
      - https://aws.amazon.com/architecture/well-architected/
      - https://c4model.com/
      - https://www.cs.cornell.edu/courses/cs641/
---

# System Design

## Mission and Scope

Produce a defensible design for a software system or a significant change: requirements made explicit, capacity estimated, interfaces and data model defined, alternatives compared, failure modes addressed, and a rollout plan that can be reviewed.

This is the thinking-and-writing discipline. Implementation skills (backend, databases, distributed systems) supply the technical depth for each box.

## When to Use

Use when:

- Building a new service, subsystem, or major feature with cross-team impact.
- Changing a data model, consistency model, or public interface.
- Choosing between architectures (monolith vs. services, SQL vs. NoSQL, sync vs. async).
- Writing a design document, RFC, or architecture decision record.
- Reviewing someone else's design.

When not to use:

- A local refactor or bug fix with no architectural consequence.
- Purely aesthetic or naming decisions.
- When the decision is already made and irreversible - then document the constraints and move to implementation planning.

## Required Inputs

Ask for what you need; state assumptions for the rest.

1. **Problem statement** - who has what problem, and why now.
2. **Functional requirements** - what the system must do (with priorities: must/should/could).
3. **Non-functional requirements** - latency, throughput, availability, consistency, durability, security, privacy, cost, compliance, operability.
4. **Scale estimates** - users, requests, data volume, growth.
5. **Constraints** - existing stack, team size, deadline, budget, vendor policies.
6. **Out of scope** - explicitly.

## Workflow

### 1. Clarify requirements

Rewrite the ask as use cases and measurable quality attributes:

```markdown
- R1: Users can submit a payment and see a result in < 2 s p95.
- Q1: Availability 99.9% monthly; payments must never be lost (durability).
- Q2: p95 read latency < 200 ms at 10x current traffic.
```

Ambiguity rule: if a requirement would change the architecture, ask; otherwise assume and record.

### 2. Estimate capacity (order of magnitude, show the math)

```text
Assume: 1M monthly users, 10% DAU, 3 requests/user/day -> 300k req/day
       peak factor 10x average -> ~35 req/s peak
Payload 5 KB -> ~175 KB/s ingress; storage 300k * 5 KB * 365 ~ 550 GB/year
```

Rules: state assumptions, round aggressively, keep units, identify the dominant cost (reads? storage? fan-out?). Wrong by 10x is often fine; wrong by 1000x changes the design.

### 3. Define interfaces before internals

- API contracts (REST/gRPC/events) with request/response shapes and error semantics.
- Idempotency and retry semantics.
- Authn/authz requirements per operation.
- Versioning and compatibility policy.
- For events: schema, ordering key, delivery guarantee, consumer contract.

### 4. Model the data

- Entities, relationships, access patterns (list the top 5 queries first).
- Consistency requirements per access path.
- Retention, deletion, privacy classification.
- Growth and partitioning strategy.

Read-heavy vs write-heavy, and the consistency needed, usually decide the datastore more than "SQL vs NoSQL" debates do.

### 5. Sketch the architecture

Use a simple box diagram (C4 context/container level is enough):

```text
client -> API gateway -> service A -> postgres (primary)
                              └────> queue -> worker -> object storage
                              └────> cache (read-through)
```

Describe each component's responsibility in one sentence. A component that needs two sentences is two components or an unclear boundary.

### 6. Compare alternatives explicitly

```markdown
| Option | Pros | Cons | Reversibility |
| A: modular monolith | simple ops, transactions | scaling per module limited | high |
| B: microservices | independent scaling | network failures, ops cost | low |
```

Minimum: two viable options. State the decision and why, and what would cause you to revisit it.

### 7. Attack the design with failure scenarios

For each critical path: dependency down, slow, duplicated request, partial write, clock skew, queue backlog, poison message, region loss, deploy during traffic. For each: what happens? what does the user see? what recovers it?

```markdown
| Failure | Detection | Impact | Mitigation | Recovery |
| DB primary down | p99 errors, health check | writes fail | managed failover | automatic, verify data |
```

### 8. Operability and rollout

- SLIs/SLOs and the dashboards/alerts that support them.
- Deployment strategy (canary, blue-green), feature flags, rollback criteria.
- Migration plan for data and clients; backward compatibility window.
- Cost estimate and its dominant driver.
- Security review triggers: authn/authz, PII, external input, uploads, admin surfaces.

### 9. Write the design document

```markdown
# Design: <title>
- Status: draft / in review / accepted / superseded
- Author, reviewers, date
## Problem and goals / non-goals
## Requirements (functional, quality attributes)
## Capacity estimates and assumptions
## Proposed design (interfaces, data model, diagram, components)
## Alternatives considered and decision
## Failure modes and mitigations
## Security and privacy
## Observability and operations
## Rollout, migration, and rollback
## Open questions
## Appendix: research, benchmarks, references
```

## Decision Guide

| Pressure | Lean toward |
| --- | --- |
| Unclear requirements, tight deadline | Modular monolith, boring database, defer scale work |
| Transactions across entities | Single database, strong consistency |
| Independent team scaling | Service boundaries aligned to ownership |
| Extreme read scale | Caching, read replicas, CDN - measure before sharding |
| Extreme write scale | Partitioning, async pipelines, batching |
| Eventual consistency acceptable | Async events with idempotent consumers |
| Regulatory / audit needs | Stronger logging, retention, access control, not fancier tech |

Default bias: **the simplest design that meets the stated quality attributes**, with a documented path to scale.

## Verification

A design is ready for review when:

- Every requirement maps to a component or decision.
- Capacity math is shown with assumptions.
- At least two alternatives were compared and a decision recorded.
- Failure table covers the critical path.
- Interfaces, data model, and consistency semantics are unambiguous.
- Rollout and rollback are defined.
- Security/privacy triggers are identified.
- Open questions are listed, with owners.

## Common Mistakes

- **Resume-driven design**: choosing Kafka/K8s/microservices because they are interesting, then inventing requirements.
- **Skipping capacity math** and discovering the design is 100x off in production.
- **One option presented as inevitable** - no trade-off analysis.
- **Diagram without semantics**: boxes with no interfaces, ownership, or data flow.
- **Ignoring operations**: who pages at 3 a.m., what do they look at, how do they roll back?
- **Premature distribution**: network boundaries before the domain is understood.
- **Requirements as a feature list** with no quality attributes.
- **No non-goals**: scope grows silently.
- **Consistency hand-waving** ("eventually consistent" without stating what users observe).

## Security Considerations

- Classify data (public/internal/confidential/PII/regulated) and apply access control, encryption, retention, and audit accordingly.
- Threat-model trust boundaries early (`threat-model` template / security engineering skills).
- Never let a design doc contain real credentials or production data.
- Consider abuse cases: enumeration, scraping, resource exhaustion, multi-tenant leakage.
- Security review is cheaper at design time than after implementation.

## Deliverables

- Design document (above) or ADR for smaller decisions.
- Capacity estimate with assumptions.
- Interface and data-model definitions.
- Failure-mode table.
- Rollout/rollback plan.
- Open questions with owners.

## Completion Criteria

- [ ] Requirements and non-goals explicit and measurable.
- [ ] Capacity estimated with visible math.
- [ ] Interfaces, data model, and consistency semantics defined.
- [ ] At least two alternatives compared; decision recorded.
- [ ] Failure scenarios and mitigations enumerated for critical paths.
- [ ] Observability, rollout, rollback, and migration planned.
- [ ] Security/privacy classification and review triggers identified.
- [ ] Design reviewed by at least one engineer who did not write it.
