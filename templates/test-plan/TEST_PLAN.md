# Test Plan: <feature / change>

- **Owner:**
- **Date:**
- **Related design:**

## Scope

What is tested, and what is explicitly not (with reason).

## Risk Analysis

| Failure mode | Impact | Level | Test |
| --- | --- | --- | --- |
| Duplicate charge on retry | Money | Integration | Retried webhook -> one charge |
| Negative balance from rounding | Money | Unit/property | Sum invariant over random inputs |
| Cross-tenant read | Security | Integration | Tenant B id with tenant A session -> 404 |
| Slow dependency | Availability | Component | Fake with 5 s latency -> timeout path |

## Test Levels

- **Unit:** pure logic, edge cases, table-driven.
- **Component:** handler + service with fakes.
- **Integration:** real database/broker.
- **Contract:** producer/consumer schemas.
- **End-to-end:** critical user journeys only.
- **Non-functional:** load (target RPS), soak (leak detection), fuzz (parsers), chaos (dependency failure).

## Test Data

Synthetic only - no production PII. Factories with explicit overrides; per-test isolation (unique schema or transaction rollback).

## Environments

| Environment | Version | Purpose |
| --- | --- | --- |
| CI | same as prod | Unit/integration |
| Staging | production-like | Load/E2E |

## Entry / Exit Criteria

Entry: build green, design reviewed.
Exit: all P0 cases pass; no open critical defect; flaky rate 0; coverage of changed lines reviewed; performance within budget.

## Deliberately Not Tested

<!-- And why: framework behaviour, trivial getters, deleted code -->
