---
name: clean-architecture
description: Structure code around boundaries and dependencies that stay testable and cheap to change - without ceremonial layers.
license: MIT
metadata:
  halx:
    category: engineering-foundations
    version: 0.1.0
    maturity: reviewed
    tags: [architecture, boundaries, dependency-rule, hexagonal, modular-monolith, refactoring]
    last_reviewed: "2026-12-16"
    references:
      - https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html
      - https://alistair.cockburn.us/hexagonal-architecture/
      - https://martinfowler.com/bliki/StranglerFigApplication.html
---

# Clean Architecture

## Mission and Scope

Make a codebase cheap to change and to test by placing boundaries where they reduce coupling: business rules independent of delivery mechanisms, databases, and frameworks; dependencies pointing inward; modules with explicit contracts.

This skill is about *deciding and enforcing boundaries*. Detailed patterns for each layer live in backend, database, and language-specific skills.

## When to Use

Use when:

- Designing a new service or module with more than a few use cases.
- A change requires touching many unrelated files ("shotgun surgery").
- Business logic is entangled with HTTP handlers, ORM models, or a framework.
- Unit tests need a database or network to run.
- Splitting or merging modules/services.
- Reviewing a proposed layering.

When not to use:

- A script, CLI, or tiny service (< a few hundred lines) - ceremony will cost more than it saves.
- Pure infrastructure/configuration repos.
- Before you understand the domain - boundaries drawn too early calcify wrong.

## Required Inputs

- The codebase or design under consideration, with its build/test commands.
- The dominant change patterns (what changes often? what is stable?).
- Team structure and ownership if relevant.
- Constraints: framework, language, deadline, compatibility.

## Core Principles

1. **The Dependency Rule.** Source-code dependencies point toward stable, policy-rich code (domain), never from domain toward I/O, frameworks, or transport. Domain packages import nothing but the standard library and their own types.
2. **Boundaries follow change, not layers.** A boundary is justified when the two sides change for different reasons or at different rates. `controller/service/repository/entity` copied everywhere is a taxonomy, not an architecture.
3. **Ports at the consumer.** Define interfaces where they are used (the caller), not where they are implemented. In Go, that means `consumer` defines `interface { GetUser(ctx, id) (User, error) }` and the adapter satisfies it implicitly.
4. **Functional core, imperative shell.** Pure decision logic in the core; side effects (time, randomness, I/O) at the edge. This is what makes logic testable without mocks.
5. **Composition at the entry point.** `main` wires concrete adapters into the core; nothing else knows about the database driver or HTTP framework.
6. **Explicit over implicit.** Contracts are types and functions, not conventions hidden in framework magic.

## Workflow

### 1. Map the current reality

- List modules/packages and their imports (`go list -deps`, `madge`, `pydeps`, IDE graph).
- Identify cycles and "god" packages.
- Find the test seams: what is hard to test today, and why?
- Identify the change hotspots: `git log --name-only` on recent months.

### 2. Identify the domain

Extract the language of the business: entities, value objects, invariants, use cases. Use names from the domain, not from the database schema. Ask: what rules would remain true if the app were a CLI instead of HTTP?

```text
domain/         Order, Money, OrderID, ErrAlreadyPaid, pricing rules
application/    PlaceOrder, CancelOrder (orchestration + transactions via ports)
adapters/       http, postgres, stripe, kafka
```

3-5 top-level modules is usually right. More modules should be earned by distinct ownership or rate of change.

### 3. Draw boundaries by change and ownership

For each candidate boundary, answer:

- Does each side change for different reasons?
- Can each side be tested independently?
- Does the boundary reduce the number of files a typical change touches?
- Who owns each side?

If the answer is "no" or "unclear", do not create the boundary yet.

### 4. Define ports and contracts

```go
// application: consumer-owned port
type OrderStore interface {
    Save(ctx context.Context, o Order) error
    ByID(ctx context.Context, id OrderID) (Order, error)
}
type PaymentGateway interface {
    Charge(ctx context.Context, amount Money, idempotencyKey string) (PaymentID, error)
}
```

Rules: small interfaces (1-3 methods), domain types at the boundary, context/error semantics documented, no ORM types leaking through.

### 5. Keep the core pure

```go
func (s *OrderService) Place(ctx context.Context, cmd PlaceOrder) (OrderID, error) {
    o, err := Order.New(cmd.Items, s.clock.Now())   // pure rules
    if err != nil { return "", err }
    if err := s.orders.Save(ctx, o); err != nil { return "", fmt.Errorf("save order: %w", err) }
    return o.ID, nil
}
```

Inject time, IDs, and randomness as ports (`Clock`, `IDGenerator`) when behaviour depends on them; otherwise pass values in.

### 6. Refactor incrementally (strangler pattern)

1. Add characterization tests around current behaviour.
2. Introduce a seam (interface at the call site) without moving code.
3. Move one use case behind the seam; keep the old path available.
4. Switch callers one at a time; delete the old path when unused.
5. Repeat. No big-bang rewrite.

### 7. Enforce the rules mechanically

- Import-linter rules (Go: `go-arch-lint`, `depguard`; TS: `eslint-plugin-boundaries`, `dependency-cruiser`; Java: ArchUnit; Python: `import-linter`).
- CI fails on domain importing adapters.
- Package structure documented in `ARCHITECTURE.md` or ADRs.

### 8. Measure the result

- Test count that no longer needs a database.
- Files touched per typical change (before/after).
- Build/test time.
- Cyclomatic coupling / dependency cycles: zero.

## Decision Guide

| Situation | Recommendation |
| --- | --- |
| CRUD app over one table | Skip layers; handler + query is fine. |
| Rules-rich domain (pricing, workflow, permissions) | Isolate domain; ports for persistence and external systems. |
| Multiple delivery mechanisms (HTTP, CLI, consumer) | Application layer shared, adapters per mechanism. |
| Small team, one deployable | Modular monolith with enforced module boundaries. |
| Multiple teams need independent deploys | Service boundaries aligned with ownership - but only after domain boundaries are clear. |
| Legacy tangle | Strangler fig + characterization tests; do not rewrite. |
| Framework-driven (Django, Rails, NestJS) | Keep framework at the edge; put rules in plain modules. |

## Language Notes

- **Go**: interfaces are satisfied implicitly; define them in the consumer package. Avoid `internal/repository` interfaces with one implementation unless they create a test seam. `cmd/<binary>` + `internal/<domain>` is a solid baseline.
- **TypeScript/Node**: separate transport (Express/Fastify) from application; avoid `any` at boundaries; validate runtime input (zod/valibot) because types vanish at runtime.
- **Java/Kotlin**: Spring belongs in adapters; domain POJOs without annotations; ArchUnit to enforce.
- **Python**: framework-free domain modules; protocols/ABCs at the consumer; dependency injection over import-time globals.

## Verification

- Domain package has no imports of framework/database/transport (check with the linter, show output).
- A business rule test runs in milliseconds with no I/O mocks.
- Swapping an adapter (in-memory store) requires no domain change.
- No dependency cycles.
- Existing suite green after each step.
- The measured "files per typical change" decreased or stayed equal.

## Common Mistakes

- **Layer theater**: five folders per feature with pass-through classes and no behavioural boundary.
- **Interface per implementation** "for testability" when a fake struct would do.
- **ORM entities used as domain models** - persistence concerns leak into rules.
- **Anemic domain** where all logic lives in services, and the "repository" is a thin SQL wrapper.
- **Boundaries drawn from a diagram**, not from change patterns.
- **Big-bang rewrite** justified by "cleaner".
- **Dependency inversion for its own sake**: injecting everything makes the wiring unreadable.
- **Ignoring team ownership** - architecture that fights the org chart loses.
- **Premature microservices** splitting a domain that is not yet understood.

## Security Considerations

- Boundaries are trust boundaries: validate untrusted input at the adapter edge and re-check authorization in the application layer (never rely on the UI or the route).
- Keep authentication/authorization policy in one auditable place, not scattered across handlers.
- Do not let infrastructure details (raw SQL, file paths) constructed from user input cross into domain logic unchecked.
- Ports that cross process boundaries need timeouts, retries with idempotency, and error classification.
- Least privilege for adapters (DB user, service account) per module where feasible.

## Deliverables

- Boundary map and rationale (short doc/ADR).
- Port definitions and adapter implementations.
- Enforced import rules in CI.
- Characterization tests for migrated behaviour.
- Before/after metrics.

## Completion Criteria

- [ ] Domain core free of I/O and framework imports (verified by linter).
- [ ] Ports defined at consumers, small and domain-typed.
- [ ] Composition root wires adapters; no globals.
- [ ] Characterization tests cover migrated behaviour.
- [ ] No dependency cycles.
- [ ] Boundary rules enforced in CI.
- [ ] Migration done incrementally with the old path removed.
- [ ] Rationale documented and reviewed.

## References

- Robert C. Martin, "The Clean Architecture": <https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html>
- Alistair Cockburn, "Hexagonal Architecture": <https://alistair.cockburn.us/hexagonal-architecture/>
- Martin Fowler, "StranglerFigApplication": <https://martinfowler.com/bliki/StranglerFigApplication.html>
