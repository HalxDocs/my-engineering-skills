---
name: go-errors
description: Design, wrap, classify, and test Go errors - sentinel vs typed errors, boundaries, retries, and HTTP mapping.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, errors, error-handling, observability, retries]
    last_reviewed: "2026-12-16"
    references:
      - https://go.dev/blog/error-handling-and-go
      - https://go.dev/ref/spec#Errors
      - https://pkg.go.dev/errors
---

# Go Error Design

## Mission and Scope

Design errors that carry enough meaning to be handled, retried, mapped to user-facing responses, and debugged: stable identities, wrapped context, clear boundaries, and tests that assert behaviour rather than strings.

Covers application and library error design. Retry mechanics in distributed systems have their own skill; this one defines the classification they rely on.

## When to Use

Use when:

- Defining error types for a package or service.
- Deciding sentinel vs. typed vs. opaque errors.
- Mapping domain errors to HTTP/gRPC responses.
- Classifying errors for retry/timeout/circuit-breaking.
- Reviewing error handling in Go code.

When not to use:

- A trivial script where `log.Fatal` is honest.
- The question is about concurrency cancellation - see `go-concurrency` (context errors still apply here).

## Required Inputs

- The package's public API and its callers.
- Boundary types: HTTP, gRPC, CLI, queue consumer.
- Retry policy and idempotency guarantees of downstream operations.
- Observability requirements (what must be logged, what must never be).

## Workflow

### 1. Decide the error strategy per layer

| Layer | Strategy |
| --- | --- |
| Domain | Typed/sentinel errors expressing invariants (`ErrInsufficientFunds`, `ValidationError`) |
| Application | Wrap with context (`fmt.Errorf("place order %s: %w", id, err)`) |
| Adapter (DB, HTTP client) | Translate driver errors into domain-relevant ones; keep the cause with `%w` |
| Transport | Map to status codes / problem details; do not leak internals |
| main | Log once, decide exit code |

### 2. Choose the mechanism

```go
// Sentinel: callers compare identity.
var ErrNotFound = errors.New("not found")

// Typed error: callers need structured data.
type ValidationError struct {
    Field  string
    Reason string
}
func (e *ValidationError) Error() string {
    return fmt.Sprintf("invalid %s: %s", e.Field, e.Reason)
}

// Opaque: callers only need the message (rare in libraries).
func parse(...) error { return errors.New("unexpected token at line 3") }
```

Rules:

- Sentinel for a small, stable set of conditions (`ErrNotFound`, `ErrConflict`).
- Typed for data-carrying errors (`*os.PathError`, `*ValidationError`, `*RateLimitError{RetryAfter}`).
- Include a stable identity even when using typed errors, so `errors.Is` works across wrapping.
- Do not export a struct's fields unless callers need them; prefer methods.

### 3. Wrap with useful context

```go
if err := store.Save(ctx, o); err != nil {
    return fmt.Errorf("save order %s: %w", o.ID, err)
}
```

Rules:

- `%w` preserves the chain (one wrapped error per message is enough; `%w` twice is allowed since Go 1.20 and joins both).
- Context describes **what you were doing**, not "failed to" noise. `"save order 42: connection refused"` beats `"error: failed to save"`.
- Do not wrap with the same information repeatedly (`"get user: get user: get user: ..."`).
- Never include secrets, whole request bodies, or PII in error strings.

### 4. Classify for behaviour

```go
type Class int
const (
    ClassUnknown Class = iota
    ClassInvalid
    ClassNotFound
    ClassConflict
    ClassPermission
    ClassTransient
    ClassExhausted
)

func Classify(err error) Class {
    var ve *ValidationError
    switch {
    case errors.Is(err, context.DeadlineExceeded):
        return ClassTransient
    case errors.Is(err, ErrNotFound):
        return ClassNotFound
    case errors.As(err, &ve):
        return ClassInvalid
    default:
        return ClassUnknown
    }
}
```

Then retries/HTTP/alerting consume the class, not the string.

### 5. Handle at the right boundary

```go
// handler: map, do not log the same error again
if err != nil {
    switch Classify(err) {
    case ClassNotFound:
        writeProblem(w, http.StatusNotFound, "not found")
    case ClassInvalid:
        writeProblem(w, http.StatusUnprocessableEntity, err.Error())
    default:
        log.Error("request failed", "err", err, "request_id", reqID)
        writeProblem(w, http.StatusInternalServerError, "internal error")
    }
    return
}
```

Rules: log once at the boundary that has the full context (request id, operation); lower layers wrap and return; never log-and-return the same error twice; never expose internal errors to untrusted callers.

### 6. Panic policy

- `panic` for programmer errors and impossible states only (broken invariant, nil required dependency at startup).
- Recover only at goroutine boundaries where you can report and continue (e.g., HTTP server middleware that converts panic to 500), and log the stack.
- Never use panic as an error return path across packages.
- Library code should not recover panics it does not own.

### 7. Test error behaviour

```go
func TestPlaceOrder_InsufficientFunds(t *testing.T) {
    _, err := svc.Place(ctx, order(150), accountWith(100))
    if !errors.Is(err, ErrInsufficientFunds) {
        t.Fatalf("want ErrInsufficientFunds, got %v", err)
    }
    var ve *ValidationError
    if errors.As(err, &ve) { t.Fatalf("unexpected validation error: %v", ve) }
}
```

Test: the identity survives wrapping, the class is correct, the message contains the context (not secrets), and the HTTP mapping returns the expected status.

## Decision Guide

| Question | Rule |
| --- | --- |
| Sentinel or type? | Compare identity only -> sentinel. Need fields -> typed. |
| Wrap or replace? | Wrap (`%w`) when the cause matters; replace when leaking it is unsafe or meaningless. |
| Log here? | Only at the boundary that owns the request/operation. |
| Retry? | Only `ClassTransient` + idempotent operation + bounded attempts with backoff/jitter. |
| Expose message to users? | Only validation-style errors; internal errors get a generic message + correlation id. |
| `errors.Join`? | Multiple independent failures (validation of several fields, cleanup errors). |
| Panic? | Startup misconfiguration or impossible state; never for request-level failure. |

## Verification

- `errors.Is/As` tests pass through every wrapping layer.
- HTTP/gRPC mapping table tested for each class.
- No double logging: search for `log.*err` followed by `return err`.
- Error strings contain no secrets/PII (grep test fixtures).
- Retry logic tested with a fake that fails N times.
- `go vet ./...` clean; staticcheck flags no ignored errors.

## Common Mistakes

- **String matching** (`strings.Contains(err.Error(), "not found")`) instead of `errors.Is/As`.
- **Log-and-return**: duplicated noise and lost structure.
- **Losing the cause**: `fmt.Errorf("failed")` or `errors.New(err.Error())` destroys the chain.
- **One giant error type** with a `Code string` and no types.
- **Exposing `err.Error()`** from a database or upstream service to API clients.
- **Wrapping at every line** producing "get user: find user: query user: ...".
- **Ignoring errors** (`_ = f.Close()`) where data loss is possible.
- **Retrying non-idempotent operations** on transient errors - duplicate side effects.
- **Sentinel errors compared with `==`** through a wrapped chain.
- **Panic/recover as control flow.**

## Security Considerations

- Error messages can leak schema names, file paths, stack traces, dependency versions, and secrets. Return generic messages to untrusted clients; log details with a correlation id.
- Distinguish authentication failure from authorization failure carefully; do not reveal whether a resource exists to unauthorized callers (return 404 instead of 403 where appropriate).
- Do not include user input verbatim in error strings that are rendered to other users (XSS) or logged (log injection - sanitize newlines).
- Retries can amplify load and duplicate effects: enforce idempotency keys.
- Keep the full cause in logs but redact tokens, passwords, and PII.

## Deliverables

- Error taxonomy (sentinels/types) documented in the package.
- Classification function with tests.
- Boundary mapping (HTTP/gRPC/CLI) with tests.
- Logging policy (where, what fields, what is redacted).
- Retry policy for transient classes.

## Completion Criteria

- [ ] Every public error has stable identity (`errors.Is`/`errors.As` works).
- [ ] Wrapping preserves cause and adds operation context.
- [ ] No double logging; boundary logs with request context.
- [ ] Mapping table tested for all classes.
- [ ] Retries only for idempotent, transient failures with backoff.
- [ ] No secrets/PII in messages; redaction verified.
- [ ] Panic policy documented and followed.

## References

- Go Blog, "Error handling and Go": <https://go.dev/blog/error-handling-and-go>
- `errors` package: <https://pkg.go.dev/errors>
- Go specification, Errors: <https://go.dev/ref/spec#Errors>
