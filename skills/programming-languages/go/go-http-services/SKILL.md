---
name: go-http-services
description: Build production Go HTTP services - routing, middleware, timeouts, graceful shutdown, security, and tests.
license: MIT
metadata:
  halx:
    category: programming-languages
    subcategory: go
    version: 0.1.0
    maturity: reviewed
    language: go
    tags: [go, http, net-http, middleware, graceful-shutdown, security-headers, rest]
    last_reviewed: "2026-12-16"
    references:
      - https://pkg.go.dev/net/http
      - https://go.dev/blog/routing-enhancements
      - https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html
---

# Go HTTP Services

## Mission and Scope

Ship an HTTP service in Go that is correct under load, survives slow clients, shuts down cleanly, exposes only what it should, and is testable: explicit routing, ordered middleware, server timeouts, request context propagation, error mapping, and security defaults.

Covers `net/http`-based services (stdlib or a thin router). Deployment infrastructure is covered by DevOps/SRE skills.

## When to Use

Use when:

- Creating a new Go HTTP service or API.
- Hardening or reviewing an existing one (timeouts, shutdown, middleware, security).
- Debugging hangs, leaked connections, or 5xx spikes in a Go server.
- Writing handler tests.

When not to use:

- CLI tools or background workers (use `go-fundamentals`/`go-concurrency`).
- gRPC-only services (similar principles, different transport).
- Frontend/SPA concerns.

## Required Inputs

- API contract: routes, methods, status codes, error format, versioning.
- Authn/authz model: who calls it, how identity arrives (session, JWT, mTLS), what each route requires.
- Expected traffic and latency budget (for timeouts and limits).
- Deployment topology: TLS termination point, proxy, health-check paths.
- Storage/external dependencies and their timeouts.

## Workflow

### 1. Define the contract first

```text
GET  /v1/orders/{id}   -> 200 Order | 404 | 401/403 | 500
POST /v1/orders       -> 201 Order | 400/422 | 409 | 429 | 500
```

Rules: consistent error shape (`application/problem+json`), versioned prefix (`/v1`), resource-oriented paths, bounded input sizes, documented idempotency for writes.

### 2. Structure the service

```text
cmd/api/main.go          # wiring, config, server lifecycle
internal/httpapi/        # routes, middleware, handlers, DTOs
internal/orders/         # domain + service
internal/storage/        # adapters (postgres, ...)
migrations/
```

Handlers do: decode, validate, authorize, call the service, map errors, encode. Business logic lives in the service package. See `clean-architecture`.

### 3. Configure the server explicitly

```go
srv := &http.Server{
    Addr:              ":8080",
    Handler:           routes(),
    ReadHeaderTimeout: 5 * time.Second,  // slowloris protection - always set
    ReadTimeout:       10 * time.Second,
    WriteTimeout:      15 * time.Second, // must exceed the slowest handler budget
    IdleTimeout:       60 * time.Second,
    MaxHeaderBytes:    1 << 20,
}
```

Never use `http.ListenAndServe` with an `http.Server` default in production: `ReadHeaderTimeout` is zero by default, which allows a slow-header attack to pin connections.

### 4. Order middleware deliberately

```text
recoverer -> request id -> access log -> metrics/tracing -> security headers
          -> body limit -> rate limit -> authn -> authz -> handler
```

Rationale:

- **Recovery outermost** so panics are caught and logged, but note it cannot repair a response already partially written.
- **Request id early** so every later log line correlates.
- **Logging/metrics** wrap the handler to measure real latency and status.
- **Body limit before decoding**, rate limit before expensive work, auth before business logic.

Write your own small middleware (verified pattern in the example below) or use a maintained router; avoid a pile of third-party middleware with unclear ordering.

### 5. Handlers: validate, authorize, delegate, map

```go
func (s *server) createOrder(w http.ResponseWriter, r *http.Request) {
    var req createOrderRequest
    if err := json.NewDecoder(http.MaxBytesReader(w, r.Body, 1<<20)).Decode(&req); err != nil {
        writeProblem(w, http.StatusBadRequest, "invalid JSON body")
        return
    }
    if err := req.validate(); err != nil {
        writeProblem(w, http.StatusUnprocessableEntity, err.Error())
        return
    }
    // authorization is enforced here or in the service, never only in the UI/route
    order, err := s.orders.Create(r.Context(), req.toCommand())
    if err != nil {
        s.writeError(w, r, err) // domain error -> status mapping, logged once
        return
    }
    writeJSON(w, http.StatusCreated, order)
}
```

### 6. Propagate context and bound outbound calls

`r.Context()` is cancelled when the client disconnects. Pass it everywhere; give each outbound call its own timeout:

```go
ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
defer cancel()
```

Never use `context.Background()` inside a handler; never store the request context.

### 7. Use the complete server skeleton

This program is compiled, vetted, exercised with curl, and shut down with SIGTERM during the repository's validation:

```go
package main

import (
	"context"
	"encoding/json"
	"errors"
	"log/slog"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"
)

type server struct {
	log *slog.Logger
}

func (s *server) routes() http.Handler {
	mux := http.NewServeMux()
	mux.HandleFunc("GET /healthz", func(w http.ResponseWriter, _ *http.Request) {
		w.WriteHeader(http.StatusNoContent)
	})
	mux.HandleFunc("GET /v1/orders/{id}", s.getOrder)
	return s.recoverer(s.logRequests(mux))
}

func (s *server) getOrder(w http.ResponseWriter, r *http.Request) {
	id := r.PathValue("id")
	if id == "" {
		writeProblem(w, http.StatusBadRequest, "order id is required")
		return
	}
	// A real handler would load the order with r.Context() and enforce authorization.
	writeJSON(w, http.StatusOK, map[string]string{"id": id, "status": "confirmed"})
}

func (s *server) recoverer(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		defer func() {
			if rec := recover(); rec != nil {
				s.log.Error("panic recovered", "panic", rec, "path", r.URL.Path)
				writeProblem(w, http.StatusInternalServerError, "internal error")
			}
		}()
		next.ServeHTTP(w, r)
	})
}

func (s *server) logRequests(next http.Handler) http.Handler {
	return http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
		start := time.Now()
		next.ServeHTTP(w, r)
		s.log.Info("request", "method", r.Method, "path", r.URL.Path, "duration", time.Since(start))
	})
}

func writeJSON(w http.ResponseWriter, status int, v any) {
	w.Header().Set("Content-Type", "application/json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(v)
}

func writeProblem(w http.ResponseWriter, status int, detail string) {
	w.Header().Set("Content-Type", "application/problem+json")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(map[string]any{"status": status, "detail": detail})
}

func main() {
	logger := slog.New(slog.NewJSONHandler(os.Stdout, nil))
	srv := &http.Server{
		Addr:              ":8080",
		Handler:           (&server{log: logger}).routes(),
		ReadHeaderTimeout: 5 * time.Second,
		ReadTimeout:       10 * time.Second,
		WriteTimeout:      15 * time.Second,
		IdleTimeout:       60 * time.Second,
	}

	ctx, stop := signal.NotifyContext(context.Background(), os.Interrupt, syscall.SIGTERM)
	defer stop()

	errCh := make(chan error, 1)
	go func() {
		logger.Info("listening", "addr", srv.Addr)
		if err := srv.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			errCh <- err
		}
	}()

	select {
	case err := <-errCh:
		logger.Error("server failed", "err", err)
		os.Exit(1)
	case <-ctx.Done():
	}

	shutdownCtx, cancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer cancel()
	if err := srv.Shutdown(shutdownCtx); err != nil {
		logger.Error("shutdown", "err", err)
		os.Exit(1)
	}
	logger.Info("stopped cleanly")
}
```

Known limits of this skeleton, on purpose: it does not record the response status in the access log (wrap `ResponseWriter` for that), and `writeJSON` cannot change the status if encoding fails after `WriteHeader`. Add both for real services; the structure stays the same.

### 8. Security defaults

- **TLS**: terminate at a proxy you control, or `srv.ListenAndServeTLS`. Never disable certificate verification for outbound calls.
- **Headers** for browser-facing responses: `Content-Security-Policy`, `X-Content-Type-Options: nosniff`, `Referrer-Policy`, `Strict-Transport-Security` (HTTPS only), frame restrictions. Do not set `Access-Control-Allow-Origin: *` together with credentials.
- **CORS**: explicit allowlist, not wildcard, for credentialed APIs.
- **Body limits** on every endpoint (`http.MaxBytesReader`), plus `MaxHeaderBytes`.
- **Authz on every operation**, server-side, checked against the authenticated identity - not just "is logged in" at the route.
- **No pprof/admin on the public mux**: serve them on a separate loopback listener or an admin port.
- **Trust proxy headers only from known proxies**; `X-Forwarded-For` is spoofable otherwise.
- **Files**: never concatenate user input into file paths; resolve against a base and verify containment.
- **Logs**: no tokens, cookies, passwords, or PII; redact query strings where needed.

### 9. Observability

- Structured logs (`slog`): request id, method, route template (not raw path), status, duration, error class. Never log the raw query string by default.
- Metrics (RED): rate, errors by status, duration histogram by route.
- Tracing: propagate `traceparent`, span per request and per dependency.
- Health: `/healthz` (liveness, cheap) and `/readyz` (dependencies, can fail). Keep them off the auth path but not public beyond your infra if they leak detail.

### 10. Test it

```go
func TestGetOrder(t *testing.T) {
    srv := httptest.NewServer((&server{log: slog.New(slog.DiscardHandler)}).routes())
    t.Cleanup(srv.Close)

    resp, err := http.Get(srv.URL + "/v1/orders/42")
    if err != nil {
        t.Fatal(err)
    }
    defer resp.Body.Close()
    if resp.StatusCode != http.StatusOK {
        t.Fatalf("status = %d, want 200", resp.StatusCode)
    }
}
```

Cover: status matrix per route, malformed JSON, oversized body, missing/invalid auth, tenant isolation, timeout behaviour (inject a slow fake service), and shutdown. Use `httptest` for handlers and a real HTTP client for middleware.

## Decision Guide

| Question | Rule |
| --- | --- |
| stdlib mux vs router library? | Go 1.22+ stdlib handles method+path patterns; use chi/gin/echo when you need grouped middleware or their ecosystem - then keep handlers framework-agnostic. |
| REST vs gRPC? | Public/browser clients: HTTP+JSON. Internal high-throughput typed: gRPC. Often both (gRPC internally, REST gateway). |
| JSON error shape? | RFC 9457 problem details for consistency. |
| Timeouts? | Always: server, handler budget, outbound client. Retries only idempotent operations. |
| Pagination? | Cursor for large/real-time data, offset for small admin lists; always cap page size. |
| Auth middleware or per-handler? | Both: middleware authenticates, handler/service authorizes the specific resource. |
| Rate limiting where? | At the edge before expensive work; per identity + per IP; return 429 with `Retry-After`. |
| Health check? | Separate liveness/readiness; readiness checks dependencies with a short timeout. |

## Verification

```bash
gofmt -l . && go vet ./... && go test -race ./...
# behavioural matrix
curl -i localhost:8080/healthz
curl -i localhost:8080/v1/orders/42
curl -i -X POST --data 'not-json' localhost:8080/v1/orders
# shutdown (PID is the server process id)
kill -TERM "$PID"   # exits 0 within the shutdown deadline
```

- Slow-client test: open a connection, send partial headers, confirm it is cut off by `ReadHeaderTimeout`.
- Load test with a latency budget (see performance skills).
- Check that logs contain no secrets and do contain request ids.

## Common Mistakes

- **No server timeouts** (Slowloris, hung connections).
- **Using `http.DefaultServeMux` and `http.DefaultClient`** in libraries/services (global state, no limits).
- **`WriteHeader` twice**, or writing the body before setting headers.
- **Not closing `resp.Body`** for outbound calls, leaking connections; not reusing a configured client.
- **No body size limit**, decoding unbounded JSON.
- **Business logic in handlers**, making it untestable.
- **Trusting client input** for IDs, roles, tenant, prices.
- **Goroutine per request with no bounds** for fan-out.
- **Logging full requests** (cookies, auth headers, bodies).
- **Health endpoint that hits the database** on every liveness probe.
- **Shutdown without a timeout**, hanging forever on in-flight requests.
- **pprof on the public port.**
- **Inconsistent error shapes** across handlers.
- **Middleware order accidents** (auth after handler, logging before recovery).

## Security Considerations

See step 8 for the full list. The non-negotiables: body and header limits, server timeouts, authorization per operation, parameterized queries in the storage layer, explicit CORS, no secrets in logs, TLS for anything non-loopback, and admin endpoints isolated from the public mux.

## Deliverables

- Service with routes, ordered middleware, explicit timeouts, graceful shutdown.
- Handler tests plus an integration smoke test.
- Error contract documented.
- Security header and CORS policy documented.
- Health/readiness endpoints and observability hooks.
- Deployment notes (TLS termination, proxy trust, resource limits).

## Completion Criteria

- [ ] All server timeouts set; slow-client behaviour verified.
- [ ] Graceful shutdown tested (SIGTERM -> clean exit within the deadline).
- [ ] Middleware order documented and correct.
- [ ] Handlers thin; authorization enforced server-side per operation.
- [ ] Body/header limits in place.
- [ ] Error responses consistent and not leaking internals.
- [ ] No secrets in logs; request ids correlate.
- [ ] Tests cover the route/status matrix, malformed input, auth, and timeouts.
- [ ] `gofmt`, `go vet`, `go test -race` clean.
- [ ] Admin/pprof endpoints isolated.

## References

- `net/http`: <https://pkg.go.dev/net/http>
- Go Blog, "Routing Enhancements for Go 1.22": <https://go.dev/blog/routing-enhancements>
- OWASP HTTP Headers Cheat Sheet: <https://cheatsheetseries.owasp.org/cheatsheets/HTTP_Headers_Cheat_Sheet.html>
