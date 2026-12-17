---
name: go-grpc
description: Build Go gRPC services - contract-first protos, interceptors, deadlines, status mapping, streaming, mTLS, and bufconn tests.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, grpc, protobuf, api, interceptors, streaming, mtls, bufconn]
    last_reviewed: "2026-12-17"
    references:
      - https://grpc.io/docs/languages/go/
      - https://protobuf.dev/programming-guides/
      - https://connectrpc.com/docs/go/getting-started/
---

# Go gRPC

## Mission and Scope

Build and operate gRPC services in Go with a versioned contract, correct deadlines and status codes, ordered interceptors, bounded streaming, mutual TLS, and tests that run without a network. Covers both `grpc-go` and the compatible Connect/gRPC-Gateway ecosystem.

## When to Use

Use when:

- Internal service-to-service calls need typed contracts, streaming, or high throughput.
- You already have protobuf and want low-overhead RPC.
- Reviewing gRPC for timeouts, authz, or error handling.

When not to use:

- Public browser-facing APIs where REST/JSON or Connect is simpler.
- A single-process app - a function call is enough.
- You need webhooks or file downloads (HTTP is the natural fit).

## Required Inputs

- Protobuf contract and versioning policy.
- Auth model (mTLS, JWT metadata, workload identity).
- Latency budgets per method.
- Streaming needs (unary, server, client, bidi).
- Deployment topology and load balancing.

## Workflow

### 1. Contract first

```protobuf
syntax = "proto3";
package orders.v1;

message GetOrderRequest { string order_id = 1; }
message Order { string id = 1; int64 total_cents = 2; string currency = 3; }
message GetOrderResponse { Order order = 1; }

service OrderService {
  rpc GetOrder(GetOrderRequest) returns (GetOrderResponse);
}
```

Rules:

- Version in the package (`orders.v1`); never change field numbers or types in place - remove fields with `reserved`.
- Additive changes only within a version; breaking changes get `v2`.
- Use `buf` with `buf breaking --against '.git#branch=main'` in CI, and pinned codegen (`buf generate`).
- Validate requests (protovalidate or explicit checks) - generated types are not validation.
- Commit generated code or generate in CI deterministically; pin protoc plugins.

### 2. Server wiring

```go
srv := grpc.NewServer(
    grpc.ChainUnaryInterceptor(
        recoveryInterceptor,      // outermost: panic -> Internal
        requestIDInterceptor,
        loggingInterceptor,
        authInterceptor,          // authenticate, put identity in context
        metricsInterceptor,
        validationInterceptor,
    ),
    grpc.MaxRecvMsgSize(4<<20),
)
ordersv1.RegisterOrderServiceServer(srv, &orderServer{})
```

- Interceptor order matters: recovery outside logging outside auth.
- Enforce authorization per method and per object inside the handler (the interceptor authenticates; it does not authorize resources).
- Set server keepalive and limits deliberately; the defaults are conservative.
- Reflection (`grpc/reflection`) only in development - it exposes your full API surface.

### 3. Deadlines and cancellation

```go
ctx, cancel := context.WithTimeout(ctx, 500*time.Millisecond)
defer cancel()
```

- Clients set deadlines; servers respect `ctx.Done()` in every blocking operation.
- A deadline propagates through the chain - do not replace it with `context.Background()`.
- On cancellation return `status.FromContextError(ctx.Err())` (`DeadlineExceeded`/`Canceled`).

### 4. Status codes

| Situation | Code |
| --- | --- |
| Invalid argument / validation | `InvalidArgument` |
| Missing/invalid credentials | `Unauthenticated` |
| Authenticated but not allowed | `PermissionDenied` |
| Not found | `NotFound` |
| Already exists / state conflict | `AlreadyExists` / `FailedPrecondition` / `Aborted` |
| Quota | `ResourceExhausted` |
| Timeout | `DeadlineExceeded` |
| Unavailable dependency | `Unavailable` |
| Bug | `Internal` (log the detail; do not return internals to the client) |

```go
return nil, status.Errorf(codes.NotFound, "order %s not found", id)
// classify domain errors in one place, like HTTP mapping
```

Do not return raw Go errors across the wire - they become `Unknown` with leaked text.

### 5. Streaming

- Bound message sizes, rate, and duration; honor `ctx.Done()` and flow control.
- Server-streaming: send errors via `stream.Send` failure/status at the end.
- Client-streaming: cap total items/bytes.
- Bidi: define who closes, and handle half-close.
- Never block forever on a slow client - use deadlines and send timeouts.

### 6. Client configuration

```go
conn, err := grpc.NewClient("dns:///orders:443",
    grpc.WithTransportCredentials(credentials.NewTLS(&tls.Config{MinVersion: tls.VersionTLS12})),
    grpc.WithDefaultServiceConfig(`{"loadBalancingPolicy":"round_robin"}`),
)
```

- Reuse connections; never dial per request.
- TLS required (mTLS for service-to-service); never disable verification.
- Retries: only idempotent methods, bounded, with backoff - preferably via service config with a retry throttle.
- Per-call deadlines and circuit breaking around calls.
- Metadata: propagate request ids and auth tokens (short-lived), never secrets in metadata that get logged.

### 7. Testing without a network

```go
lis := bufconn.Listen(1 << 20)
srv := grpc.NewServer()
ordersv1.RegisterOrderServiceServer(srv, &orderServer{})
go func() { _ = srv.Serve(lis) }()
t.Cleanup(srv.Stop)

conn, err := grpc.NewClient("passthrough:///bufnet",
    grpc.WithContextDialer(func(ctx context.Context, _ string) (net.Conn, error) { return lis.DialContext(ctx) }),
    grpc.WithTransportCredentials(insecure.NewCredentials()),
)
```

Test: success, each error code, deadline exceeded (handler sleeps past the deadline), authz per method, malformed messages, max size. Contract tests against the proto in CI.

### 8. Observability

Metrics per method: count, error by code, latency histogram. Traces with metadata propagation. Structured logs with method, code, duration, request id - not request payloads.

## Decision Guide

| Question | Rule |
| --- | --- |
| gRPC or REST? | Internal typed/high-throughput/streaming: gRPC. Browser/public/integration: REST or Connect. |
| grpc-go or Connect? | Connect if you need HTTP/JSON compatibility without a gateway; grpc-go for the standard stack. |
| Proto or JSON schema? | Proto when you control both sides and want codegen + streaming. |
| Retry where? | Client with service config; never retry non-idempotent calls. |
| Interceptor or handler logic? | Cross-cutting (authn, logging, metrics) in interceptors; authz and domain logic in handlers. |
| Streaming or pagination? | Pagination for lists over slow clients; streaming for large transfers/live feeds with bounds. |

## Verification

- `buf lint` and `buf breaking` pass; codegen reproducible.
- Deadline propagation tested (handler respects cancellation).
- Every error path maps to a sensible code (tested).
- Authz per method tested with a non-owner identity.
- Message size limits enforced (oversized request rejected).
- TLS/mTLS configured; reflection disabled in prod.
- Metrics/traces show method, code, latency.
- Bufconn tests pass in CI.

## Common Mistakes

- Returning raw errors (`Unknown` with internals).
- No deadlines (hung calls, goroutine buildup).
- Dialing per request.
- Authorization only at the interceptor level, not per object.
- Reflection exposed publicly.
- Unbounded streaming or huge messages.
- Retrying non-idempotent methods.
- Changing proto field numbers/types.
- Generated code drift / unpinned plugins.
- Logging full requests with PII.
- Ignoring `ctx.Done()` in database calls inside handlers.

## Security Considerations

Use mTLS or verified tokens for service identity, authorize every method and object, validate and bound messages, disable reflection in production, keep the API surface private behind network policy, and rotate credentials. Protobuf payloads are untrusted input - the same injection/path/SSRF controls as HTTP apply. Metadata can carry sensitive tokens: do not log it. Keep grpc-go and protobuf dependencies patched.

## Deliverables

- Versioned proto contract with lint/breaking checks.
- Server with ordered interceptors, validation, authz, and limits.
- Client with TLS, deadlines, and bounded retries.
- Bufconn tests covering success, errors, deadlines, and authz.
- Metrics, traces, and structured logs.
- Deployment notes (ports, TLS, reflection).

## Completion Criteria

- [ ] Proto versioned, linted, breaking-checked, codegen pinned.
- [ ] Interceptor order documented; authz per object.
- [ ] Deadlines propagated and cancellation honored.
- [ ] Status codes mapped and tested.
- [ ] Streaming bounded.
- [ ] Client reuses connections, uses TLS, retries safely.
- [ ] Message size limits set.
- [ ] Reflection off in production.
- [ ] Bufconn tests cover the error matrix.
- [ ] Observability per method.
