---
name: testing-strategy
description: Choose and design the right tests for a change - risk-based levels, determinism, test data, and CI gates.
license: MIT
metadata:
  halx:
    category: engineering-foundations
    version: 0.1.0
    maturity: reviewed
    tags: [testing, quality, unit-tests, integration-tests, property-based, fuzzing, flaky-tests]
    last_reviewed: "2026-12-16"
    references:
      - https://martinfowler.com/articles/practical-test-pyramid.html
      - https://kentcdodds.com/blog/write-tests
      - https://go.dev/doc/fuzz/
---

# Testing Strategy

## Mission and Scope

Decide *what* to test, at *which level*, with *which technique*, so that the suite catches real regressions at a cost the team can sustain. Testing is risk management, not a quota.

This skill covers strategy and design. Language-specific mechanics live in `go-testing`, TypeScript testing, and related skills.

## When to Use

Use when:

- Adding a feature or fixing a defect and deciding what to test.
- Designing a test suite for a new service/module.
- Diagnosing flaky tests or slow CI.
- Reviewing a PR whose tests look weak or excessive.
- Deciding whether property-based, fuzz, contract, load, or chaos testing is justified.

When not to use:

- You just need to run an existing test - run it.
- A throwaway spike where the code will be deleted (still test manually).
- The behaviour is purely visual and better verified by a human/screenshot - use the appropriate tooling.

## Required Inputs

- The change or system under test, and its failure modes.
- Existing test suite, coverage reports (with skepticism), and CI time budget.
- Risk profile: what happens if this breaks (data loss? money? security? annoyance?).
- Supported platforms/versions.

## Core Model

The "pyramid vs trophy" debate is less useful than a risk matrix:

1. **Test behaviour, not implementation.** Assert what callers observe. If a test breaks on every refactor, it is testing structure.
2. **Use the lowest level that can catch the failure** - but not so low that it mocks away the thing that can actually break (integration points, serialization, SQL, timezones).
3. **The shape follows the risk**: a payment service needs integration and contract tests; a pure function needs unit and property tests; a UI needs a few end-to-end journeys.
4. **Every test must be able to fail.** A test that passes when the code is deleted is worthless (check with mutation or by reasoning).
5. **Determinism is non-negotiable.** A flaky suite trains people to ignore failures.

Levels and their job:

| Level | Catches | Cost | Use for |
| --- | --- | --- | --- |
| Unit | Logic errors, edge cases, invariants | Low | Pure rules, parsing, state machines |
| Component/module | Wiring inside a boundary | Low-Med | Handler + service with fake I/O |
| Integration | SQL, serialization, transactions, config, adapters | Medium | Repository, queue, external contract |
| Contract | Producer/consumer drift | Medium | APIs, events, webhooks |
| End-to-end | Critical user journeys | High, flaky | A handful of money paths |
| Property-based | Invariants across inputs | Medium | Serializers, parsers, pricing, state machines |
| Fuzz | Crashes/panics on malformed input | Medium | Parsers, decoders, protocol handlers |
| Mutation | Test strength | High | Core libraries, safety-critical logic |
| Load/soak | Capacity, leaks, latency | High | Services before launch |
| Chaos | Resilience assumptions | Very high | Mature systems with SLOs |

## Workflow

### 1. Enumerate failure modes

For the change, list what can go wrong: wrong result, crash, data loss, partial write, duplicate, unauthorized access, timeout, ordering, resource leak, timezone, overflow, empty input, huge input, retry, concurrent access.

```markdown
- Duplicate payment on retry -> idempotency test at integration level
- Negative total from rounding -> unit property test
- Tenant A reads tenant B data -> integration test with two tenants
```

### 2. Map each failure to the cheapest catching level

Prefer one test that would actually fail over ten that cannot. For each failure mode: level, technique, and why lower levels cannot catch it.

### 3. Design the tests

Arrange-Act-Assert with meaningful names:

```go
func TestTransfer_RejectsOverdraft(t *testing.T) {
    from := account(t, 100)
    to := account(t, 0)
    _, err := transfer(from, to, 150)
    if !errors.Is(err, ErrInsufficientFunds) { t.Fatalf("got %v", err) }
    if from.Balance != 100 { t.Fatalf("balance changed on failure: %d", from.Balance) }
}
```

Rules:

- One behaviour per test; multiple assertions are fine if they describe that behaviour.
- Failure message must show expected vs. actual and enough context.
- No sleeps for synchronization; use deterministic clocks, channels, or wait helpers.
- Test data in factories/builders with explicit overrides, not shared mutable fixtures.
- Happy path + boundaries + error path + security-relevant path.

### 4. Make it deterministic

- Inject time (`Clock`), randomness (seed), IDs.
- Isolate network/filesystem/database (container per package, transaction rollback, unique schemas).
- Avoid order dependence (`t.Parallel` with isolated state).
- Pin versions and timezone (`TZ=UTC`).
- No real external services in unit/integration tests; use contract tests or sandboxes.

### 5. Decide what *not* to test

- Framework/library behaviour.
- Trivial getters.
- Exact log strings or internal call sequences.
- Every permutation of a combinatorial input space - choose representatives or property tests.
- Code that is about to be deleted.

### 6. Wire the CI gates

| Gate | On every PR | Notes |
| --- | --- | --- |
| Unit + component | Yes | Fast, parallel |
| Integration | Yes if < 10 min | Containers or service deps |
| Race detector / strict modes | Yes where applicable | Go `-race`, TS strict, sanitizers |
| Contract | Yes | Against published contracts |
| E2E | Nightly or pre-merge for critical paths | Keep tiny |
| Fuzz | Short runs on PR, long runs nightly | Seed corpus committed |
| Load/soak/chaos | Release candidate / scheduled | Not per PR |
| Coverage | Report, not a hard vanity gate | Enforce on changed lines if at all |

### 7. Maintain the suite

- Quarantine flaky tests with an owner and a deadline; never "retry until green" silently.
- Delete tests that no longer map to behaviour.
- Keep total CI time within the team's tolerance; parallelize by package.
- Revisit after incidents: the missing test becomes the first regression test.

## Decision Guide

| Situation | Recommendation |
| --- | --- |
| Pure function with many inputs | Table-driven unit + property test |
| HTTP handler | `httptest` component test: status, body, headers, auth |
| SQL query / transaction | Integration test against the real database engine |
| Third-party API | Contract test + fake at the port; sandbox for a few smoke tests |
| Money / auth / PII | Multiple levels + adversarial cases; mutation testing if practical |
| Parser / decoder | Table + fuzz with committed corpus |
| UI flow | Few E2E journeys + component tests; visual tooling for layout |
| Legacy untested code | Characterization tests before refactor |
| Performance claim | Benchmark with allocation stats, not a stopwatch in a unit test |

## Verification

The test strategy is working when:

- A deliberately introduced bug in the changed code makes at least one test fail (demonstrate it).
- The suite is deterministic: repeated runs, shuffled order, and parallel execution pass.
- CI time is acceptable.
- Each major failure mode has a named catching test.
- Coverage of *changed, meaningful* lines is high; overall coverage is reported but not gamed.

## Common Mistakes

- **Ice-cream cone**: mostly manual/E2E, few unit tests - slow and flaky.
- **Mocking so much that the test only verifies mocks.**
- **Coverage chasing**: asserting trivial code to raise a number.
- **Testing implementation details**: private calls, exact log text, internal ordering.
- **Flaky tests tolerated** with retries, eroding trust.
- **Sleep-based synchronization.**
- **One giant fixture shared across tests**, coupling them.
- **No failure-path tests** - the happy path is the least likely to break.
- **Test-only code that diverges from production wiring** (different config, different DB).
- **Snapshot tests accepted blindly** - a snapshot diff must be read.
- **Load testing without a baseline or SLO.**

## Security Considerations

- Include negative tests: unauthorized access, tenant isolation, injection payloads, oversized input, malformed auth tokens.
- Never use real credentials or production data in tests; use ephemeral secrets and synthetic data.
- Treat test fixtures as committed code: no secrets, no PII.
- Fuzz untrusted-input parsers; test deserialization of hostile payloads.
- CI running untrusted PR code must not have secrets or write permissions.
- Test that security controls fail closed (deny by default).

## Deliverables

- Failure-mode to test-level mapping.
- New/updated tests with meaningful assertions.
- Deterministic, documented test data strategy.
- CI gate configuration.
- Notes on deliberately untested areas and why.

## Completion Criteria

- [ ] Failure modes enumerated and mapped to tests.
- [ ] Tests assert observable behaviour.
- [ ] At least one test demonstrably fails on the buggy version.
- [ ] Suite deterministic under repetition, shuffle, and parallelism.
- [ ] Boundaries, error paths, and security cases covered.
- [ ] CI gates configured within the time budget.
- [ ] Flaky/test-debt items tracked with owners.

## References

- Martin Fowler, "The Practical Test Pyramid": <https://martinfowler.com/articles/practical-test-pyramid.html>
- Kent C. Dodds, "Write tests. Not too many. Mostly integration.": <https://kentcdodds.com/blog/write-tests>
- Go fuzzing: <https://go.dev/doc/fuzz/>
