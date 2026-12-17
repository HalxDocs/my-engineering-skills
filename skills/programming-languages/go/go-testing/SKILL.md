---
name: go-testing
description: Test Go properly - table tests, fakes, integration, fuzzing, benchmarks, race detection, and CI gates.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, testing, table-driven, fuzzing, benchmarks, race-detector, integration-tests]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/doc/testing
      - https://go.dev/doc/fuzz/
      - https://go.dev/blog/subtests
      - https://pkg.go.dev/testing
---

# Go Testing

## Mission and Scope

Build a Go test suite that catches real regressions, runs deterministically, and stays fast enough to run on every change: table-driven behaviour tests, honest fakes, integration tests against real dependencies, fuzzing for parsers, benchmarks with allocation data, and `-race` in CI.

Strategy (which tests, at what level) is covered by `testing-strategy`; this skill is the Go mechanics.

## When to Use

Use when:

- Adding tests to a Go package or service.
- Reviewing a test suite for weakness or flakiness.
- Setting up CI gates for a Go module.
- Debugging a flaky or slow test.
- Deciding between mocks, fakes, and real dependencies.

When not to use:

- You need the overall test plan for a feature - use `testing-strategy`.
- The problem is concurrency correctness itself - use `go-concurrency` (then test here).

## Required Inputs

- Go version and module setup.
- Package under test and its external dependencies.
- CI time budget.
- Whether Docker/containers are available for integration tests.

## Workflow

### 1. Decide the test level per behaviour

| Behaviour | Level | Tooling |
| --- | --- | --- |
| Pure logic, parsing, validation | Unit | `testing`, table tests |
| Handler + service wiring | Component | `httptest`, fakes |
| SQL, transactions, migrations | Integration | real database (container or service) |
| External API contract | Contract | recorded contracts or sandbox |
| Parser/decoder robustness | Fuzz | `testing.F` |
| Performance claim | Benchmark | `testing.B` + `-benchmem` |
| Concurrency | Unit/integration with `-race` | `go test -race` |

Prefer the real dependency when it is cheap (SQLite for SQL dialects it matches, `httptest` for HTTP); fake at your own port boundaries with small hand-written fakes.

### 2. Write table-driven behaviour tests

Verified example (compiles and runs in this repository's validation):

```go
package config

import (
	"errors"
	"testing"
)

func TestParsePort(t *testing.T) {
	t.Parallel()
	tests := []struct {
		name    string
		input   string
		want    int
		wantErr bool
	}{
		{name: "valid", input: "8080", want: 8080},
		{name: "not a number", input: "http", wantErr: true},
		{name: "zero", input: "0", wantErr: true},
		{name: "too large", input: "65536", wantErr: true},
	}
	for _, tt := range tests {
		t.Run(tt.name, func(t *testing.T) {
			t.Parallel()
			got, err := ParsePort(tt.input)
			if tt.wantErr {
				if !errors.Is(err, ErrInvalidPort) {
					t.Fatalf("want ErrInvalidPort, got %v", err)
				}
				return
			}
			if err != nil {
				t.Fatalf("unexpected error: %v", err)
			}
			if got != tt.want {
				t.Fatalf("ParsePort(%q) = %d, want %d", tt.input, got, tt.want)
			}
		})
	}
}
```

Rules:

- Names describe the scenario (`"zero"`, `"too large"`), not `"case 1"`.
- Assert behaviour, not private calls.
- `t.Fatalf` with expected vs. actual and the inputs.
- `t.Parallel()` at top and subtest level when state is isolated.
- Use `t.Cleanup` for teardown; `t.TempDir()` for files; `t.Setenv` for env (cannot be used with `t.Parallel`).
- Helpers call `t.Helper()` so failures report the caller line.

### 3. Choose doubles honestly

| Double | Use when | Risk |
| --- | --- | --- |
| Hand-written fake | You need behaviour (in-memory store) | Diverges from real implementation |
| Stub | Fixed responses | Tests nothing real |
| Mock with expectations | Verifying interactions at a boundary | Brittle, tests implementation |
| Real dependency | Correctness of SQL/serialization | Slower, needs environment |

Rule: fake at the port you own; use the real thing for things you cannot faithfully fake (SQL semantics, JSON encoding, TLS). Never mock the type under test.

### 4. Integration tests

- Gate with a build tag or `testing.Short()`: `go test -short ./...` skips them.
- Start the real dependency per test package: `testcontainers-go`, docker compose, or a service container in CI.
- Isolate state: unique schema/database per run, transaction-per-test rollback, or truncate between tests.
- Migrate with the real migration tool, not a hand-written schema.
- Skip with a clear message when Docker is absent locally - but require it in CI.

```go
if testing.Short() {
    t.Skip("integration test: requires database")
}
db := startPostgres(t) // t.Cleanup closes it
```

### 5. Fuzz parsers and decoders

```go
func FuzzParsePort(f *testing.F) {
    f.Add("8080")
    f.Add("")
    f.Fuzz(func(t *testing.T, input string) {
        port, err := ParsePort(input)
        if err == nil && (port < 1 || port > 65535) {
            t.Fatalf("out-of-range port accepted: %d for %q", port, input)
        }
    })
}
```

```bash
go test -fuzz=FuzzParsePort -fuzztime=30s ./...
# commit interesting corpus entries under testdata/fuzz/FuzzParsePort/
```

Invariants to assert: no panic, no invalid state accepted, parse->format->parse round-trips.

### 6. Benchmarks with evidence

```go
func BenchmarkParsePort(b *testing.B) {
    b.ReportAllocs()
    for i := 0; i < b.N; i++ {
        if _, err := ParsePort("8080"); err != nil {
            b.Fatal(err)
        }
    }
}
```

```bash
go test -bench=. -benchmem -count=5 ./...
benchstat old.txt new.txt   # statistical comparison, not eyeballing
```

Never claim a performance improvement without `-benchmem` numbers and a comparison.

### 7. Race detection and leak checks

```bash
go test -race -count=10 ./...
```

- `-race` in CI for every package that touches concurrency.
- `goleak` in `TestMain` for packages that spawn goroutines.
- Repeat runs (`-count`) and shuffle (`-shuffle=on`) to expose order dependence.

### 8. Golden files for complex output

```go
golden := filepath.Join("testdata", t.Name()+".golden")
if *update {
    os.WriteFile(golden, got, 0o644)
}
want, _ := os.ReadFile(golden)
if diff := cmp.Diff(string(want), string(got)); diff != "" {
    t.Fatalf("mismatch (-want +got):\n%s", diff)
}
```

Review golden diffs in PRs; never auto-accept without reading.

### 9. CI gates

```bash
gofmt -l . | tee /tmp/fmt && test ! -s /tmp/fmt
go vet ./...
go test -short -race ./...
go test -run '^$' -bench . -benchmem ./...   # benchmarks compile
go test -fuzz=Fuzz -fuzztime=10s ./...        # short fuzz smoke on PRs (nightly longer)
```

Coverage: `go test -coverprofile=cover.out ./...` - report it, and use `-coverpkg` for cross-package truth. Do not gate on overall percentage alone; review uncovered changed lines.

## Decision Guide

| Question | Rule |
| --- | --- |
| Table test or separate tests? | Table when the shape is identical; separate functions when setup differs materially. |
| `t.Fatal` or `t.Error`? | Fatal when continuing is meaningless; Error to collect several failures. |
| Mock or fake? | Fake for behaviour, mock only to assert a required interaction (e.g. "payment charged once"). |
| Parallel? | Yes with isolated state; never with `t.Setenv` or shared mutable fixtures. |
| Build tags or `testing.Short`? | `testing.Short` for simple suites; build tags for heavy deps. |
| Test private functions? | Prefer the public API; private only for complex internals with no public path. |
| Golden files? | Large, structured output; always reviewed. |

## Verification

- `go test -race -count=10 ./...` passes.
- `-shuffle=on` passes.
- Tests fail when the implementation is broken (try a mutation).
- Integration tests use the real dependency and real migrations.
- Benchmarks compile and show `allocs/op` where relevant.
- Fuzz targets run 30s without a crash and the corpus is committed.
- Coverage of changed lines is reviewed.

## Common Mistakes

- **Testing implementation, not behaviour** (private methods, call order).
- **Assertions that cannot fail** (`if err != nil { t.Log(err) }`).
- **Ignoring errors in tests** or using `t.Skip` to hide failure.
- **Shared mutable fixtures** between parallel tests.
- **Sleep-based synchronization** (`time.Sleep` before asserting).
- **Mock overload**: every dependency mocked, nothing real tested.
- **No integration test** for SQL/serialization that only breaks in the real engine.
- **Flaky tests retried silently** instead of quarantined and fixed.
- **Benchmarks without `-benchmem` or comparison**.
- **Golden files updated blindly**.
- **Coverage as a target** rather than a diagnostic.
- **Not closing resources** in tests (leaking connections).

## Security Considerations

- Never commit real credentials, tokens, or production data in fixtures; use `t.Setenv` with fake values and synthetic data.
- Add negative tests for authz, tenant isolation, injection, oversized bodies, and malformed input.
- Fuzz untrusted-input parsers; assert no panic and no impossible state.
- Integration tests may spin real containers - do not point them at production data sources.
- CI running fork PRs must not receive secrets; tests must not require them.
- Race detector findings in security-sensitive code are release blockers.

## Deliverables

- Unit/component/integration tests mapped to behaviour.
- Fuzz targets with committed corpus where relevant.
- Benchmarks for performance claims.
- CI commands and gates.
- Notes on deliberately untested code paths.

## Completion Criteria

- [ ] Behaviour-level tests with meaningful assertions.
- [ ] `-race` clean, repeated and shuffled runs pass.
- [ ] Integration tests against real dependencies where fakes would lie.
- [ ] Fuzz targets for parsers; benchmarks for perf claims.
- [ ] Deterministic suite: no sleeps, no shared state, no network dependence.
- [ ] CI gates configured and fast enough.
- [ ] Flaky tests tracked, not retried.

## References

- Go testing documentation: <https://go.dev/doc/testing>
- Go fuzzing: <https://go.dev/doc/fuzz/>
- Go Blog, "Using Subtests and Sub-benchmarks": <https://go.dev/blog/subtests>
- `testing` package: <https://pkg.go.dev/testing>
