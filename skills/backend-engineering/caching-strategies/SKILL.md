---
name: caching-strategies
description: Cache with a correctness story - layers, patterns, invalidation, stampedes, hot keys, tenant isolation, and metrics.
license: MIT
metadata:
  halx:
    category: backend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [backend, caching, redis, cdn, invalidation, consistency, performance]
    last_reviewed: "2026-12-16"
    references:
      - https://martin.kleppmann.com/2017/02/28/how-to-do-distributed-consistency.html
      - https://redis.io/docs/latest/develop/reference/eviction/
      - https://web.dev/articles/http-cache
---

# Caching Strategies

## Mission and Scope

Add caches that improve latency and capacity without introducing stale-data bugs or outages: choose the layer, the pattern, the key, the TTL, the invalidation strategy, and the metrics that prove it works.

## When to Use

Use when:

- A read path is hot, expensive, or fans out to slow dependencies.
- Adding Redis/Memcached, an in-process cache, CDN, or HTTP caching.
- Debugging stale data, cache stampedes, or memory blowups.
- Reviewing code that caches tenant or user data.

When not to use:

- The query is already fast and cheap - measure first.
- Data must always be fresh and consistency is more valuable than latency (money, permissions).
- You have no invalidation story and cannot bound staleness.

## Required Inputs

- Read/write ratio and latency budget.
- Staleness tolerance per data type (seconds? forever?).
- Data sensitivity and tenancy.
- Working-set size and growth.
- Failure behaviour when the cache is down.

## Where Caches Live

| Layer | Example | Consistency risk |
| --- | --- | --- |
| Browser | `Cache-Control`, ETag | Old UI after deploy; user data leakage if misconfigured |
| CDN | Static assets, public pages | Long TTL after change; purge lag |
| Reverse proxy | Varnish, nginx | Key mistakes |
| In-process | `sync.Map`, LRU, `groupcache` | Per-instance divergence |
| Distributed | Redis, Memcached | Serialization, hot keys, eviction |
| Database | Buffer cache, materialized views, read replicas | Replica lag |
| Application-level read model | Projection tables | Projection lag |

Caching is about ownership: know which layer is authoritative and how each layer learns about changes.

## Patterns

| Pattern | How | Good | Bad |
| --- | --- | --- | --- |
| Cache-aside (lazy) | App reads cache; miss -> DB -> set | Simple, only caches what is used | Race on invalidation, first-hit latency |
| Read-through | Cache library loads on miss | Clean app code | Library lock-in |
| Write-through | Write DB + cache synchronously | Fresh cache | Write latency, wasted entries |
| Write-behind | Write cache, flush later | Fast writes | Data loss on crash - only with durability |
| Refresh-ahead | Refresh before expiry | No latency cliff | Extra load, prediction |
| Stale-while-revalidate | Serve stale while refreshing | Smooth | Bounded staleness required |

Default: cache-aside with TTL + explicit invalidation, for read-heavy, non-critical data.

## Workflow

### 1. Decide what may be cached

```text
Cache:   product catalog, rendered pages for anonymous users, expensive computations,
         reference data, rate-limit counters (with care), session data.
Do not:  account balances without a source-of-truth read, permission decisions without
         invalidation, anything where a stale value causes an unauthorized action.
```

Write the staleness bound: "catalog may be up to 60 s old", "permissions must be immediate".

### 2. Design the key

```text
<Product v2>:<tenant>:<id>:<locale>    # namespaced, versioned, tenant-scoped
```

Rules: include every input that changes the value (locale, currency, tenant, user class); include a schema version so a deploy invalidates old shapes; keep keys bounded (hash long query strings); never put secrets or PII in keys (they show up in logs and metrics).

### 3. Set TTLs deliberately

- Base TTL on staleness tolerance, not habit.
- Add jitter (e.g. TTL * (0.8-1.2)) to avoid synchronized expiry.
- Negative caching for misses (short TTL) to avoid penetration.
- TTL is a safety net, not the invalidation strategy.

### 4. Invalidate on writes

Options, in order of preference:

1. **Versioned keys**: write bumps `entity.version`; cache key includes it. Old entries expire naturally. No delete races.
2. **Delete after commit** (not before): write DB -> commit -> delete cache. Delayed double-delete or a short TTL covers the race where a concurrent reader re-populates stale data.
3. **Write-through/update** where ordering is guaranteed.
4. **CDC-driven invalidation** (Debezium -> cache purge) for cross-service caches.

Never invalidate before commit (a rollback leaves the cache empty-of-truth), and never update the cache with a value that may be stale after a concurrent write.

### 5. Handle stampedes and hot keys

- **Stampede** (many misses at expiry): request coalescing (`singleflight`), a short lock with stale-while-revalidate, probabilistic early expiration.
- **Penetration** (misses for nonexistent keys): negative cache, input validation, Bloom filter.
- **Hot key**: in-process L1 cache in front of Redis, key sharding, or read replicas.
- **Cache outage**: what happens? Fail to DB with circuit breaker and load shedding, or serve stale. Never let a cache outage take down the service (unbounded DB load).

### 6. Isolation

- Tenant and user data: keys scoped by tenant/user; never share an entry across identities.
- Sensitive data: short TTL, encryption at rest if required, no PII in keys/metrics.
- Shared caches need explicit access control (Redis AUTH/ACLs, network isolation).

### 7. Operate

Metrics: hit ratio per cache/key class, latency p50/p99, evictions, memory used, errors, DB load when the cache fails. Alert on hit-ratio collapse, eviction storms, and cache-down.

Eviction policy: set `maxmemory` and a policy (`allkeys-lru` or `volatile-lru`); an unbounded cache is an OOM waiting to happen. Watch big keys (`--bigkeys`) and hot keys.

### 8. Test

- Invalidation test: write, then read - never stale beyond the bound.
- Stampede test: expire a hot key under concurrency, assert one DB load (or bounded).
- Tenant isolation test: two tenants, same entity id, different values.
- Cache-down test: service degrades, does not collapse.
- Serialization compatibility across deploys (versioned keys).

## Decision Guide

| Data | Cache? | Strategy |
| --- | --- | --- |
| Product catalog | Yes | Cache-aside, TTL 60 s, purge on update |
| User profile (own) | Careful | Read-your-writes: bypass/update after write |
| Permissions/roles | Only with immediate invalidation | Versioned keys or no cache |
| Account balance | No for display of truth; maybe short TTL with source check | Read primary |
| Static assets | Yes | CDN, immutable filenames, long TTL |
| Session | Yes (it is the store) | Redis with TTL, no PII |
| Expensive report | Yes | Key by params, TTL, explicit refresh |
| Rate-limit counters | Yes | Atomic operations, see rate-limiting skill |

## Verification

- Hit ratio measured and acceptable.
- Staleness never exceeds the documented bound (test).
- Invalidation on write tested, including concurrent read/write races.
- Stampede test: bounded DB load on expiry.
- Tenant isolation test passes.
- Cache failure degrades gracefully (load test with cache down).
- Memory bounded with eviction policy; big/hot keys inspected.
- Key versioning makes deploys safe.

## Common Mistakes

- **Caching without an invalidation story.**
- **No TTL** - permanent stale data.
- **Cache used as the database** (data disappears on eviction).
- **Invalidating before commit.**
- **Key missing an input** (locale, tenant, user) - wrong data served.
- **Shared key across tenants/users.**
- **Synchronized expiry** - stampede.
- **No jitter, no coalescing.**
- **Unbounded memory** - eviction/OOM.
- **Ignoring cache-down behaviour** - outage amplification.
- **No metrics** - you cannot tell whether it helps.
- **Caching errors or empty results forever.**
- **Assuming Redis is fast because it is Redis** - hot keys and network still matter.
- **Forgetting CDN/browser caches** when the app cache is correct.

## Security Considerations

- **Tenant isolation in keys** is mandatory; a missing tenant component is a data breach.
- **Cache poisoning**: never include unkeyed attacker-controlled inputs in keys; beware CDN cache deception (attacker-controlled paths cached with another user's auth), `Vary` headers, and header injection.
- **Sensitive data**: avoid caching PII/tokens; if required, encrypt, restrict access, set short TTL, and ensure deletion covers caches.
- **Auth bypass via shared cache**: never cache authenticated responses in a shared cache without proper `private`/`Vary`/key separation.
- **Redis exposure**: bind private, require auth/TLS, ACLs per service, no public access - an open Redis is a classic compromise.
- **Memory dumps** of caches contain secrets - protect the host.
- **Deserialization**: cache values are untrusted if the cache is shared - use safe formats (JSON, not pickle).

## Deliverables

- Cache inventory: layer, data, key, TTL, invalidation, staleness bound.
- Key naming convention and versioning.
- Invalidation implementation and tests.
- Failure-mode design (cache down, stampede, hot key).
- Metrics and alerts.

## Completion Criteria

- [ ] Each cache has a documented purpose and staleness bound.
- [ ] Keys complete, namespaced, versioned, tenant-scoped.
- [ ] TTL with jitter; eviction policy and memory limit set.
- [ ] Invalidation on writes with race considered.
- [ ] Stampede/penetration/hot-key handling.
- [ ] Graceful degradation when the cache is unavailable.
- [ ] Metrics for hit ratio, evictions, latency, errors.
- [ ] Tenant isolation and sensitive-data handling verified.
- [ ] Tests for staleness, invalidation, isolation, and failure.
