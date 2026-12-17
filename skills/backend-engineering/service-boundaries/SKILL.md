---
name: service-boundaries
description: Decide where to split code - modular monolith vs microservices, bounded contexts, data ownership, and migration.
license: MIT
metadata:
  halx:
    category: backend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [backend, architecture, microservices, modular-monolith, bounded-context, ownership, ddd]
    last_reviewed: "2026-12-16"
    references:
      - https://martinfowler.com/bliki/MonolithFirst.html
      - https://microservices.io/patterns/decomposition/decompose-by-business-capability.html
      - https://www.infoq.com/articles/seven-uservices-antipatterns/
---

# Service Boundaries

## Mission and Scope

Decide where to draw seams - module, service, or team boundary - based on ownership, change rate, data ownership, and failure isolation, instead of fashion. Covers modular monoliths, microservices, extraction sequencing, and the anti-patterns that reveal a wrong boundary.

## When to Use

Use when:

- Starting a new system and choosing its decomposition.
- A monolith is getting hard to change or deploy.
- Teams trip over each other in one repository.
- Services are chatty, coupled, or must deploy together ("distributed monolith").
- Merging services that should never have been split.

When not to use:

- A small system with one team - start with a modular monolith.
- Pure code-structure questions (see `clean-architecture`).
- The real problem is a bad database schema or missing tests.

## Required Inputs

- Domain capabilities and their language.
- Team structure and ownership (Conway's law is descriptive, not a mandate).
- Change rates per area (`git log --name-only` by directory).
- Scaling and availability differences between areas.
- Data ownership and transactional needs.
- Deployment and on-call maturity.

## Principles

1. **A boundary is an ownership boundary.** If one team owns both sides and they always change together, the split adds cost without independence.
2. **Data ownership is the real test.** Two services writing one table are one service with extra network hops.
3. **Transactions define hard boundaries.** Strong invariants across services are expensive (sagas, compensation). Keep them in one service.
4. **Deploy independence is the payoff.** If you cannot deploy one side without the other, you have a distributed monolith.
5. **Failure isolation must be designed.** A synchronous dependency chain makes availability multiplicative (0.999^5 ≈ 99.5%).
6. **Start monolithic, keep the seams clean.** Extraction is far cheaper than merging.

## Options

| Shape | Deploy | Pros | Cons |
| --- | --- | --- | --- |
| Layered monolith | One | Simple, transactions, fast iteration | Coupling, shared state, deploy risk |
| Modular monolith | One, modules enforced | Transactions + clear modules, cheap ops | Scaling per module limited; discipline required |
| Microservices | Independent | Independent scale/deploy/ownership | Network failures, ops cost, data consistency |
| Cell-based / sharded | Independent clusters | Blast-radius isolation | Routing, operations |
| Serverless functions | Per function | Elastic, low idle cost | Cold starts, limits, local testing |
| Event-driven services | Independent + async | Decoupling, buffers | Eventual consistency, schemas, DLQs |

Default for a new team: **modular monolith**. Split when you have evidence.

## Workflow

### 1. Discover candidate contexts

Sources of evidence:

- The language: distinct nouns/verbs that the business uses ("billing", "fulfilment", "catalog").
- Organizational ownership: who asks for changes.
- Change coupling: files/dirs that change together.
- Data clusters: tables with tight FKs and invariants.
- Scale/failure differences: search vs payments.
- External integrations: each has its own rate limits and failure modes.

```text
Candidate: Billing, Catalog, Orders, Fulfilment, Notifications, Search
```

Avoid decomposition by technical layer (UI service, DB service, "utils service") - it creates chatty coupling.

### 2. Map data ownership

```markdown
| Context | Owns tables | Reads others via |
| Orders | orders, order_items | Catalog API (snapshot at order time) |
| Billing | invoices, payments | Orders events |
| Catalog | products, prices | - |
```

Rules: exactly one writer per table; cross-context reads go through an API/event or a read model, never a shared table; copy the data you need at the time of the transaction (order stores the price snapshot) instead of joining live.

### 3. Find the transaction invariant

"What must be atomic?" If order state and payment state must be updated together atomically, they belong together - or you need a saga (with its visibility window) and you must accept that. Do not split first and discover this later.

### 4. Score the split

Split only when most of these are true:

- [ ] Different teams or clearly different ownership.
- [ ] Different scaling/availability/security needs.
- [ ] Different change cadence.
- [ ] Clear data ownership with no shared-table writes.
- [ ] Can deploy independently (contract-tested).
- [ ] Failure isolation is valuable (a down search must not stop checkout).
- [ ] Operational maturity exists (observability, on-call, CI/CD per service).

If fewer than ~4 are true, keep it a module.

### 5. Design the module (modular monolith mechanics)

```text
internal/
├── orders/        # public.go (the only exported surface), internal/*
├── billing/
└── catalog/
```

- Each module exposes a small public API (types + interfaces), keeps the rest internal.
- No cross-module access to another module's database tables - enforce with separate schemas (`orders.*`, `billing.*`) and grants, or lint rules.
- Modules communicate via in-process interfaces today; the same interface can become an HTTP/gRPC client later (design it like a remote contract: explicit DTOs, errors, idempotency).
- Transactions inside a module are local; across modules use domain events (in-process dispatcher now, broker later).
- Enforce imports (`depguard`, `import-linter`, ArchUnit).
- Test each module independently.

### 6. Extract a service (strangler)

1. Write contract tests for the module's public API.
2. Create the service with the same contract, backed by its own data store.
3. Dual-write or CDC-sync data during migration; verify parity.
4. Route a small percentage of traffic (or one caller) to the service.
5. Compare behaviour and latency; increase.
6. Remove the module from the monolith after the cutover, eliminate dual writes.
7. Add the service to observability, on-call, and deployment.

Extraction is a data migration more than a code move - plan it like one.

### 7. Communication style

| Interaction | Prefer |
| --- | --- |
| User waits for the result | Sync API with deadline, no retry chain |
| Side effect can be deferred | Async event/queue |
| Cross-service query | API composition or a read model (CQRS) |
| Long workflow | Saga / durable execution |
| Notification of a fact | Event (past tense) |

Synchronous chains are the enemy of availability - default to async for non-user-facing work.

### 8. Signs of a wrong boundary

- Chatty synchronous calls to render one page.
- Distributed transactions or sagas for routine CRUD.
- Shared database tables.
- Must deploy together.
- One team owns five services; one service needs five teams.
- A single feature touches all services.
- Cascading failures across services.
- Duplicate data that disagrees.

If several of these hold, merge or re-cut.

## Worked Example: E-commerce

```text
Start: modular monolith (orders, catalog, billing, fulfilment modules, one DB, separate schemas)
After evidence:
  - Search extracted (different scale, separate team, no shared tables) -> search service
  - Notifications extracted (async, external providers, different failure model) -> worker service
  - Orders + Billing stay together (shared transaction invariant: order state + payment)
```

Not "20 microservices on day one".

## Decision Guide

| Question | Rule |
| --- | --- |
| Monolith or services? | Monolith first; split with evidence and ownership. |
| Sync or async between services? | Sync only when the user needs the result; otherwise async. |
| Shared database? | No across services; yes as one schema per module in a monolith. |
| How big is a service? | One team can own it; it has one reason to deploy. |
| SaaS multi-tenant? | Cell/shard boundary may matter more than the service boundary. |
| When to merge? | Deploy coupling, chatty calls, one team owning both anyway. |
| Serverless? | Spiky/event-driven workloads, accepting cold starts and vendor limits. |

## Verification

- Each service/module can be deployed and tested independently.
- Contract tests between consumers and providers.
- No cross-boundary table access (linters/grants prove it).
- One writer per table.
- Failure isolation demonstrated (dependency down -> degraded, not down).
- One feature's blast radius known.
- Module public API is small and stable.

## Common Mistakes

- **Microservices by default** for a small team.
- **Distributed monolith** (shared DB, lock-step deploys).
- **Layer-based decomposition** (UI/API/DB services).
- **Sharing database tables** between services.
- **Ignoring transaction boundaries**, then building a saga for a CRUD endpoint.
- **Split by technology/framework**, not capability.
- **No contract testing** - independent deploys break silently.
- **Splitting before the domain is understood.**
- **Synchronous chains** with no bulkhead/timeouts.
- **Module boundaries that exist only in folder names** - no enforcement.
- **Extraction without data migration planning.**
- **Ops cost ignored**: 5 services means 5 pipelines, 5 dashboards, 5 on-call rotations.

## Security Considerations

- Each service authenticates callers (mTLS/workload identity) and authorizes per operation - internal network is not trust.
- Least-privilege credentials per service; a compromised service should not read every tenant.
- Data boundaries are security boundaries: PII stays where it is needed, with retention policies per service.
- Network policies between services; public ingress only at the edge.
- Shared modules must not become privilege-escalation paths (e.g. an admin module reachable from a public one).
- Contract changes can break authorization - review interface changes for security impact.
- Multi-tenancy: tenant context must flow through every service and be verified, not trusted from the payload.

## Deliverables

- Context map with ownership and data ownership.
- Decision (module/service, sync/async) with rationale and ADR.
- Module public APIs or service contracts.
- Extraction/migration plan with parity checks.
- Failure-isolation and observability plan.

## Completion Criteria

- [ ] Decomposition evidence-based (ownership, change rate, scaling).
- [ ] One writer per table; no cross-boundary table access.
- [ ] Transaction invariants respected (kept together or explicit saga).
- [ ] Independent deploy and test demonstrated.
- [ ] Contracts versioned and contract-tested.
- [ ] Failure isolation with timeouts/bulkheads.
- [ ] Security identity and authorization per service.
- [ ] Ops cost (CI/CD, on-call, observability) accounted for.
