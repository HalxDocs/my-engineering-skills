---
name: rate-limiting-and-backpressure
description: Protect services and fairness - token bucket, sliding windows, distributed limits, 429 feedback, bounded queues, and load shedding.
license: MIT
metadata:
  halx:
    category: backend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [backend, rate-limiting, backpressure, load-shedding, token-bucket, throttling, resilience, fairness]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/sre-book/handling-overload/
      - https://stripe.com/blog/rate-limiters
      - https://blog.cloudflare.com/how-to-drop-requests-early/
---

# Rate Limiting and Backpressure

## Mission and Scope

Keep a service inside its capacity and fair across callers: limit requests by the right dimension, choose an algorithm that matches the traffic shape, communicate limits to clients, bound queues, and shed load deliberately instead of collapsing.

Rate limiting protects *against too much input*. Backpressure protects *when downstream is too slow*. Production systems need both.

## When to Use

Use when:

- Exposing a public API or accepting untrusted traffic.
- Protecting a dependency (DB, third-party API) from your own fan-out.
- Enforcing per-tenant quotas or plan tiers.
- Login, password reset, OTP, or any brute-forceable endpoint.
- Queues grow without bound or latency spikes under load.

When not to use:

- Internal single-consumer pipelines with no contention.
- As a substitute for fixing an inefficient query - limit protects capacity, it does not create it.

## Required Inputs

- Capacity: RPS the service/dependency can sustain (measured).
- Traffic shape: steady, bursty, adversarial.
- Dimensions: per IP, user, tenant, API key, endpoint, or global.
- Fairness requirements across tenants.
- Behaviour when the limiter itself is unavailable.

## Algorithms

| Algorithm | Burst | Memory | Accuracy | Use |
| --- | --- | --- | --- | --- |
| Fixed window | Boundary bursts (2x) | Tiny | Coarse | Simple quotas where bursts are fine |
| Sliding window log | Exact | O(requests) | Exact | Low volume, precise limits |
| Sliding window counter | Approx | Tiny | Good | General purpose |
| Token bucket | Configurable burst | Tiny | Good | APIs: steady rate + burst |
| Leaky bucket | None (smoothed) | Tiny | Exact | Constant outflow, queues |
| GCRA (leaky bucket as meter) | Configurable | Tiny | Exact | Redis implementations, efficient |

Rule of thumb: token bucket for APIs (allows bursts up to bucket size), sliding window for strict fairness, fixed window only when 2x bursts at boundaries are acceptable.

## Workflow

### 1. Identify what you are protecting

```text
- The service's own CPU/connections     -> global concurrency limit
- The database                         -> per-pod DB concurrency, statement timeouts
- A third-party API                    -> client-side limiter matching their quota
- Fairness across customers            -> per-tenant limits
- Abuse / brute force                  -> per IP + per account on sensitive endpoints
```

### 2. Choose dimensions and weights

- Authenticated: per identity (API key/user/tenant).
- Unauthenticated: per IP - but IP is unreliable behind NAT/proxies; trust `X-Forwarded-For` only from your own proxies.
- Expensive endpoints: weighted cost (a search costs 10, a read costs 1).
- Layered: per-tenant limit AND a global limit (a single tenant must not consume everything).

### 3. Set the numbers from evidence

- Capacity from load tests: the RPS where p99 stays within SLO.
- Limit = a fraction of capacity (leave headroom for bursts/retries).
- Burst = what a legitimate client needs in a second, not "1000 because round".
- Quotas per plan tier, agreed with the business.
- Login: e.g. 5-10 attempts per account per 15 min plus per-IP limits.

### 4. Implement atomically

Single instance: a token bucket in memory is fine.

Distributed: the counter must be atomic across instances:

```lua
-- Redis token bucket sketch (Lua executes atomically)
local tokens = tonumber(redis.call('HGET', KEYS[1], 'tokens') or ARGV[1])
local last = tonumber(redis.call('HGET', KEYS[1], 'ts') or '0')
local now = tonumber(ARGV[3])
local elapsed = math.max(0, now - last)
tokens = math.min(tonumber(ARGV[1]), tokens + elapsed * tonumber(ARGV[2]))
if tokens < 1 then return 0 end
redis.call('HSET', KEYS[1], 'tokens', tokens - 1, 'ts', now)
redis.call('PEXPIRE', KEYS[1], ARGV[4])
return 1
```

Pitfalls: the limiter adds latency and a failure domain. Decide fail-open (availability) vs fail-closed (protection) explicitly and monitor. Hybrid: local token bucket for cheap pre-checks + global Redis for correctness.

Clock: use the limiter's server time or monotonic counters; client timestamps are attacker-controlled.

### 5. Communicate limits

Response on rejection:

```http
HTTP/1.1 429 Too Many Requests
Retry-After: 17
RateLimit-Limit: 100
RateLimit-Remaining: 0
RateLimit-Reset: 17
```

Also return limits on success where useful. Document them. Never reject with 500, never silently drop.

### 6. Backpressure when downstream is slow

- Bounded queues (`make(chan T, N)` with a policy when full).
- On full: reject (fast), drop oldest (lossy), or block (only where the caller can wait).
- Concurrency limits: semaphores, worker pools, adaptive limits (AIMD based on latency).
- Queue timeouts: a request that waited too long is worthless - drop it.
- Deadline propagation: no work after the caller has given up.
- Retry budget + circuit breakers so retries do not amplify the overload.
- Load shedding: reject low-priority work first (tiers), keep health checks and critical paths.

Little's law for sizing: `concurrency = throughput × latency`. If a dependency handles 500 RPS at 20 ms, ~10 concurrent calls saturate it.

### 7. Worked Scenario: Public API

```text
Edge:     per-API-key 100 rps (burst 200), per-IP 20 rps for anonymous, global 20k rps cap
Service:  per-tenant concurrency 50; DB pool 20 per pod; search endpoint weight 10
Client:   retries only on 429/503 with Retry-After + jitter, max 3, within deadline
Overload: shed anonymous first, then low-tier tenants; never shed health checks
Login:    5 failures/account/15 min, 20/IP/hour, CAPTCHA after threshold
```

Measure: 429 ratio per tenant, limiter latency, Redis availability, queue depth, shed counts.

### 8. Test

- Burst test: N concurrent requests, assert exactly the allowed count passes.
- Fairness: two tenants, one abusive - the other keeps its share.
- Distributed correctness: two instances, total rate is the limit, not 2x.
- Limiter failure: Redis down - documented behaviour (open/closed), service stays healthy.
- Backpressure: slow downstream, queue bounded, latency does not grow unboundedly, shed happens.
- Retry storm: clients with Retry-After do not amplify.

## Decision Guide

| Need | Mechanism |
| --- | --- |
| API quota | Token bucket per key, distributed |
| Strict fairness | Sliding window per tenant + global |
| Protect DB | Per-pod DB pool + statement timeout + concurrency limit |
| Handle bursts | Token bucket with a justified burst size |
| Downstream slow | Bounded queue + timeout + load shedding |
| Brute force | Per-account + per-IP counters with exponential delay |
| Costly endpoint | Weighted cost per request |
| Limiter down | Fail-open for availability or fail-closed for protection - document and alert |

## Verification

- Limits enforced across instances (not per instance).
- Burst behaviour matches the algorithm's contract.
- Fairness test passes.
- 429 includes `Retry-After` and rate headers.
- Queue bounded; shedding observable; latency bounded under overload.
- Limiter outage behaviour tested and documented.
- Metrics: allowed/rejected by dimension, limiter latency, queue depth, shed count.
- No bypass via header spoofing or alternate paths (e.g. WebSocket, gRPC).

## Common Mistakes

- **Per-instance limiter** with N replicas -> N× the limit.
- **IP-only limiting** behind NAT - one user blocks thousands, or spoofed XFF bypasses it.
- **Fixed window** boundary bursts.
- **No `Retry-After`** - clients hammer immediately.
- **Limiting after the expensive work** - no protection.
- **Unbounded queue** - latency grows until OOM.
- **Fail-open without monitoring** - the limiter silently stops protecting.
- **Unweighted expensive endpoints**.
- **No global cap** - one tenant consumes the service.
- **Rate limit as a substitute for fixing N+1 queries.**
- **Trusting client-provided identity or timestamps.**
- **429 counted as 5xx in SLOs/retries** (it should be its own class).
- **Retrying 429 without backoff.**

## Security Considerations

- Login/OTP/reset endpoints need per-account *and* per-IP limits (credential stuffing distributes IPs).
- Do not reveal whether an account exists via different limits/messages.
- Spoofable headers (`X-Forwarded-For`, `X-Real-IP`) must only be trusted from your own edge.
- The limiter store (Redis) is a single point of failure - protect it, and decide fail-open/closed for security paths explicitly (auth should fail closed or degrade to strict local limits).
- Tenant quotas are isolation controls: one tenant's abuse must not degrade others.
- Denial-of-service through unique keys: bound the key space (hash long keys, cap cardinality) or an attacker exhausts memory.
- 429 responses must not leak internal limits/stack traces beyond what you document.
- Log the key class, not the raw key if it contains secrets.

## Deliverables

- Limit specification: dimensions, algorithm, rates, bursts, per endpoint.
- Distributed limiter implementation (atomic) or vetted library config.
- 429 contract with headers and documentation.
- Backpressure design: queues, concurrency, shedding priorities.
- Failure-mode decision (fail open/closed) with monitoring.
- Tests and metrics.

## Completion Criteria

- [ ] Protected resources identified and limits derived from capacity.
- [ ] Dimensions layered (identity, IP, tenant, global) and weighted where needed.
- [ ] Atomic distributed enforcement (not per instance).
- [ ] 429 with `Retry-After` and rate headers documented.
- [ ] Bounded queues, concurrency limits, timeouts, and shedding priorities.
- [ ] Limiter failure behaviour explicit and monitored.
- [ ] Brute-force endpoints protected per account + IP.
- [ ] Fairness across tenants tested.
- [ ] Metrics and alerts for rejections, queue depth, limiter health.
