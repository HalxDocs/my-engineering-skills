# Testing Standard

## Required by Change Type

| Change | Minimum |
| --- | --- |
| Bug fix | Regression test that fails before and passes after |
| Business logic | Unit tests: happy path, boundaries, errors |
| HTTP/API endpoint | Handler tests: status/error matrix, authn/authz, malformed input |
| SQL/data access | Integration test against the real engine |
| Queue consumer | Duplicate delivery, retry classification, poison message |
| Concurrency | `-race` (Go) or equivalent, repeated and shuffled |
| Migration | Up/down on a production-like snapshot; compatibility with old and new app versions |
| Parser/decoder | Table tests + fuzz target |
| Performance claim | Benchmark with allocation data, before/after comparison |
| Security control | Negative tests (unauthorized, cross-tenant, injection payloads) |

## Rules

- Test **behaviour**, not implementation details.
- Every test must be able to fail: a test that passes with the code deleted is worthless.
- Deterministic: no sleeps for synchronization, no real network in unit tests, fixed time/randomness, isolated data.
- Meaningful assertions with expected vs. actual in the failure message.
- Test names describe the scenario.
- Use fakes at your own boundaries; mock only to assert required interactions.
- No production data or secrets in fixtures.
- Coverage is a diagnostic: changed and critical lines reviewed, not a percentage target.
- Flaky test policy: quarantine with owner and deadline, retry never silently. A suite that retries to green is not a suite.

## CI Gates

```text
unit + component (fast)         on every PR
integration (real deps)        on every PR or merge queue within the time budget
race / strict modes            on every PR where applicable
contract tests                 on every PR
fuzz smoke (short)             on every PR; long fuzz nightly
load/soak/chaos                release candidate or scheduled
coverage report                informational; changed-line review
```

## Evidence in Review

A PR that changes behaviour includes: the test(s), the command run, and the result. "Tests pass" without output is a claim, not evidence.
