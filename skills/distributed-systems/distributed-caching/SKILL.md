---
name: distributed-caching
description: Cache across many nodes - L1/L2 topologies, invalidation races, stampedes, hot keys, cluster failover, and cache-down behaviour.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, caching, redis, invalidation, stampede, hot-key, consistency]
    last_reviewed: "2026-12-17"
    references:
      - https://martin.kleppmann.com/2017/02/28/how-to-do-distributed-consistency.html
      - https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
      - https://github.com/dgraph-io/ristretto
---

# Distributed Caching

## Mission and Scope

Add caches across multiple instances and services without creating stale-data bugs, stampedes, hot-key collapses, or a cache outage that becomes a database outage. Covers L1 (in-process) + L2 (shared) topologies, invalidation, failure behaviour, and multi-tenant isolation.

Single-node caching patterns are in `caching-strategies`; this skill is the distributed-system view.

## When to Use

Use when:

- More than one instance serves reads and caches data.
- A Redis/Memcached cluster sits in front of a database.
- Invalidation must reach every instance.
- A hot key or cache failover has caused an incident.
- You are adding a CDN or edge cache with tenant data.

When not to use:

- Single-process cache (`caching-strategies`).
- The data must always be fresh (do not cache it).
- The bottleneck is the cache client library's connection pool, not the topology.

## Required Inputs

- Read/write ratio, key space, working-set size and growth.
- Staleness tolerance per data class.
- Number of instances and their lifetime (ephemeral pods).
- Cache technology and consistency/during-failover semantics.
- Tenant isolation requirements.
- Failure budget of the backing store (how much extra load it can take when the cache dies).

## Topologies

| Topology | Consistency | Latency | Use |
| --- | --- | --- | --- |
| L2 only (shared Redis) | Shared view, network hop | ~1 ms | Default for many instances |
| L1 local + L2 shared | L1 can be stale per instance | ~100 ns L1 | Very hot keys, read-heavy |
| L1 with pub/sub invalidation | Near-real-time invalidation | Low | When staleness must be tight |
| CDN/edge | Stale until purge/TTL | Lowest | Public content only |
| Read replica as cache | Database-consistent-ish | DB latency | Not a cache substitute |

L1 is a consistency decision, not just a performance one: every instance can hold a different value. Bound the staleness (short TTL, invalidation channel, versioned keys).

## Workflow

### 1. Decide what may be cached and for how long

Write the staleness bound per data class:

```text
product catalog: 60 s
user session: session lifetime (authoritative in the cache store)
permissions: only with invalidation on change or no cache
account balance: don't cache
```

### 2. Design keys

`<app>:<tenant>:<entity>:<id>:<version>` - tenant-scoped always, schema-versioned, bounded length (hash long inputs). Never put PII or secrets in keys (they appear in metrics and logs).

### 3. Handle the cache-aside race

```text
Reader misses -> reads DB (old value) 
Writer updates DB -> invalidates cache
Reader sets the old value  <-- stale until TTL
```

Mitigations: versioned keys (writer bumps `entity.version`; old entries become unreachable), delete-after-write with a short TTL, or write-through with ordering. Never set the cache before the DB commit.

### 4. Prevent stampedes

- Request coalescing per key in-process (`singleflight`).
- Distributed lock with short TTL for cross-instance rebuilds (or probabilistic early expiration).
- Serve stale while revalidating (bounded).
- Jitter TTLs so keys do not expire together.

### 5. Bound hot keys

A single key can exceed one Redis node's throughput. Mitigations: L1 cache in front, key sharding (`key:shard-N` with a random read fan-in), or precomputed/replicated values. Measure per-key QPS.

### 6. Plan for cache failure

```text
Cache down -> all traffic hits the DB -> DB overload -> outage.
Controls: circuit breaker around the cache, bounded DB concurrency, load shedding,
          stale-serving from L1, negative caching, and a load test with the cache off.
```

Never let a cache outage cascade. Decide fail-open (serve from DB with limits) vs fail-closed (degrade) per feature.

### 7. Understand the cache's own failure semantics

Redis Cluster failover can lose recent writes (async replication); eviction can drop "permanent" keys; a network partition can split clients between nodes. Design for loss: caches are not sources of truth.

### 8. Multi-tenant isolation

Keys scoped by tenant, per-tenant quotas for memory/QPS, and access control on the cache instance. A shared cache with unscoped keys is a data-leak vector. Consider separate namespaces or instances for high-trust tenants.

### 9. Observe

Hit ratio per key class, latency, evictions, memory, errors, hot-key and big-key reports, DB load correlation, stampede events, L1/L2 divergence.

### 10. Test

Hit/miss paths, invalidation race (concurrent read/write), stampede under expiry, cache-down load test, failover during traffic, tenant isolation, serialization compatibility after deploy.

## Decision Guide

| Question | Rule |
| --- | --- |
| Add L1? | Only for measured hot keys, with a staleness bound and invalidation plan. |
| Invalidate by delete or version? | Version keys when you need race-free invalidation; delete for simple cases with short TTL. |
| Cache-down behaviour? | Circuit breaker + bounded DB concurrency + load shedding; tested. |
| TTL? | From staleness tolerance, with jitter; TTL is a safety net, not the strategy. |
| Share cache between services? | Only with strict key namespacing and ownership; otherwise separate. |
| Serve stale? | Yes with a bound if the alternative is an outage, and only if the product accepts it. |

## Verification

- Hit ratio measured and acceptable.
- Invalidation race tested (no stale set after write).
- Stampede test shows bounded DB load.
- Cache-down load test: service degrades, does not collapse.
- Cluster failover: client reconnects, data loss bounded and acceptable.
- Cross-tenant key isolation tested.
- TTLs present and jittered.
- Hot keys identified and mitigated.
- Eviction policy understood.

## Common Mistakes

- Caching without an invalidation or versioning story.
- Setting the cache before the DB commit.
- Assuming TTL means "fresh" (it means "eventually").
- Unbounded L1 without invalidation.
- Cache as source of truth for sessions with no durability plan.
- No jitter / synchronized expiry.
- Cache-down with no circuit breaker.
- Shared keys across tenants.
- Eviction policy silently deleting queue or rate-limit data.
- Ignoring failover data loss.
- Hot key killing one node while average metrics look fine.
- Serialization changes breaking old entries after a deploy (version the keys).
- No metrics, so nobody knows the hit ratio.

## Security Considerations

Keys must be tenant-scoped and derived from authenticated identity; a missing tenant component is a breach. Protect the cache store (auth, TLS, private network, ACLs); an exposed Redis is a common compromise. Avoid PII in keys/metrics, and encrypt sensitive values. Treat cache content as untrusted if the store is shared - deserialize safely (JSON, not unsafe formats). Invalidation channels (pub/sub) need authorization; a forged invalidation is a cache-poisoning vector. Ensure deletion requests propagate to caches.

## Deliverables

- Cache inventory: data, key, TTL, invalidation, staleness bound, failure behaviour.
- Key convention with tenant and version.
- Stampede and hot-key mitigations.
- Cache-down design and load test.
- Failover/consistency expectations documented.
- Metrics and alerts.
- Isolation and security controls.

## Completion Criteria

- [ ] Staleness bound per data class documented.
- [ ] Keys tenant-scoped, versioned, bounded.
- [ ] Invalidation race addressed and tested.
- [ ] Stampede and hot-key handling implemented.
- [ ] Cache-down behaviour bounded and load-tested.
- [ ] Failover data-loss window understood.
- [ ] L1 staleness bounded and invalidated (if used).
- [ ] Tenant isolation and safe deserialization verified.
- [ ] Metrics for hit ratio, evictions, errors, hot keys.
- [ ] TTLs jittered; eviction policy matched to data.
