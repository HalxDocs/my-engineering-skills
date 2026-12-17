---
name: go-fundamentals
description: Write and review idiomatic, production-grade Go - modules, types, interfaces, slices, generics, and tooling.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, fundamentals, idioms, modules, interfaces, generics]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/doc/effective_go
      - https://go.dev/blog/
      - https://github.com/uber-go/guide
---

# Go Fundamentals

## Mission and Scope

Write Go that another Go engineer would recognize as idiomatic and that behaves correctly under production load: clear package boundaries, small interfaces, explicit errors, safe slice/map handling, and a toolchain-backed workflow.

Covers language and project fundamentals. Concurrency, errors, testing, HTTP, and databases have dedicated skills.

## When to Use

Use when:

- Starting a Go module, package, or CLI.
- Reviewing Go for idiom, correctness, or structure.
- Onboarding to Go, or translating patterns from another language.
- Debugging surprising behaviour (nil interfaces, slice aliasing, map iteration, loop capture).

When not to use:

- The problem is concurrency-specific - use `go-concurrency`.
- The problem is error design - use `go-errors`.
- You need HTTP service production hardening - use `go-http-services`.

## Required Inputs

- Go version (`go version`); language behaviour differs across releases.
- Module path and repository layout (`go.mod`).
- Target platform(s) and whether cgo is allowed.
- Existing conventions and lint configuration.

## Workflow

### 1. Establish the module and layout

```bash
go mod init example.com/service
go mod tidy
go vet ./...
```

Layout heuristics:

```text
cmd/<binary>/main.go     # composition root only
internal/<domain>/       # private application code
pkg/                     # only if you truly publish a library API
migrations/, deploy/, docs/
```

Rules: `internal/` by default; `main` packages contain wiring, not logic; avoid `util`/`common` packages - name the concern.

### 2. Model with structs and small interfaces

```go
type Order struct {
    ID     OrderID
    Items  []Item
    Status Status
}

// Define interfaces where they are consumed, not where implemented.
type OrderStore interface {
    Save(ctx context.Context, o Order) error
    ByID(ctx context.Context, id OrderID) (Order, error)
}
```

Rules:

- Accept interfaces, return concrete types.
- Small interfaces (1-3 methods); compose larger ones from small ones.
- Embedding for composition, not inheritance emulation.
- Zero values should be useful where practical (`var buf bytes.Buffer`).
- Constructor `NewX` validates and returns `(X, error)`; keep invariants in constructors.

### 3. Handle slices, maps, and strings deliberately

Known traps:

```go
// 1. nil interface vs nil pointer: err != nil even when the pointer is nil
var p *MyError
var err error = p
fmt.Println(err == nil) // false - the interface holds a typed nil

// 2. slices share backing arrays
a := []int{1, 2, 3}
b := a[:2]
b[0] = 99 // a[0] is now 99
// use slices.Clone(a) when you need independence

// 3. maps must be initialized before writing
var m map[string]int
// m["x"] = 1  // panic: assignment to entry in nil map
m = make(map[string]int)

// 4. map iteration order is random by design
for k := range m { _ = k }
// sort keys if order matters

// 5. strings are immutable, string(b) and []byte(s) copy
// use strings.Builder for concatenation in loops
```

Use the stdlib helpers: `slices.Clone`, `slices.Sort`, `maps.Clone`, `strings.Builder`, `strconv`.

### 4. Use generics where they reduce duplication

```go
func Map[T, U any](in []T, f func(T) U) []U {
    out := make([]U, 0, len(in))
    for _, v := range in {
        out = append(out, f(v))
    }
    return out
}
```

Rules: generics for data structures and genuinely reusable algorithms; constraints should be narrow; do not genericize to avoid an interface when interfaces suffice; no premature abstraction.

### 5. Handle resources with defer (carefully)

```go
f, err := os.Open(path)
if err != nil { return err }
defer f.Close() // ignore error for reads; handle for writers
```

Rules: check the error from `Close` when it can lose data (writers, files, network); `defer` in a loop delays cleanup until function exit - wrap iterations in a function; order is LIFO.

### 6. Use the toolchain as a gate

```bash
gofmt -l .            # formatting
go vet ./...          # correctness smells
go test ./...         # behaviour
go test -race ./...   # concurrency (see go-testing)
staticcheck ./...     # if installed - strong extra checks
govulncheck ./...     # dependency vulnerabilities (if installed)
```

### 7. Review the diff like a Go reviewer

- Errors handled or explicitly ignored with a reason.
- No `panic` for expected failures.
- Context is the first parameter when I/O is involved; never stored in structs.
- No goroutine started without an ownership/lifetime story.
- Exported names documented (`// Foo does ...`).
- Package names short, lowercase, no stutter (`user.New`, not `user.NewUser`).
- No init() side effects beyond registration.
- Dependency direction respects `internal/` boundaries.

## Decision Guide

| Choice | Rule |
| --- | --- |
| Pointer vs value receiver | Consistent per type; pointers for mutation/large structs. |
| `[]T` vs `map[string]T` | Ordered/duplicates: slice. Lookup by key: map. |
| Interface vs generic | Behaviour polymorphism: interface. Algorithm over many types: generic. |
| Embedding vs named field | Embed for true "is-a capability"; otherwise named. |
| `errors.New` vs custom type | See `go-errors`. |
| `any` | Only at true boundaries (serialization); convert to concrete types quickly. |
| cgo | Only with a measured need; it complicates builds and cross-compilation. |

## Verification

- `gofmt -l .` empty; `go vet ./...` clean.
- Tests pass with `-race` where concurrency exists.
- `go build ./...` for all target platforms (`GOOS=linux go build ./...`).
- No `TODO` placeholders, debug prints, or commented code in the diff.
- Public API has doc comments; examples compile (`go test` runs `Example_*`).
- Benchmarks added if a performance claim is made.

## Common Mistakes

- Using `panic` for ordinary errors, or recovering to hide them.
- Ignoring `err` (especially from `Close`, `Write`, `Scan`).
- Storing `context.Context` in a struct.
- Starting goroutines without a way to stop them.
- Loop variable capture (fixed in Go 1.22+ per-loop variables, but older modules/`go` directives still bite - know your `go` directive).
- `time.Sleep` in tests or production logic instead of contexts/timers.
- Premature interfaces with one implementation and no test seam.
- Package-level mutable state and `init()` magic.
- Copying a `sync.Mutex` or a large struct containing one.
- Shadowing `err` and losing the original cause.
- `fmt.Sprintf` in hot paths; string concatenation in loops.

## Security Considerations

- Validate and bound untrusted input (length, type, format) at the boundary.
- Use `crypto/rand` for security randomness, never `math/rand`.
- Never log secrets or PII; redact structured fields.
- Use parameterized SQL (`database/sql` placeholders), not string concatenation.
- Path handling: `filepath.Clean` is not a sandbox - resolve and verify against a base directory (see path traversal guidance in security skills).
- Keep dependencies minimal; `govulncheck ./...` in CI.

## Deliverables

- Idiomatic package with documented exported API.
- Tests for behaviour (see `go-testing`).
- `go.mod`/`go.sum` tidied.
- Lint/vet clean, formatted.
- README or doc comment for the package's purpose.

## Completion Criteria

- [ ] `go build ./...`, `go vet ./...`, `gofmt -l .` clean.
- [ ] Tests pass, including `-race` if concurrency is involved.
- [ ] Exported API documented and minimal.
- [ ] No ignored errors, panics for expected failures, or leaked goroutines.
- [ ] Dependencies justified and audited.
- [ ] Package boundaries respect `internal/`.

## References

- Effective Go: <https://go.dev/doc/effective_go>
- The Go Blog: <https://go.dev/blog/>
- Uber Go Style Guide: <https://github.com/uber-go/guide>
