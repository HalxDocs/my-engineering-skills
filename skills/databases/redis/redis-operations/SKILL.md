---
name: redis-operations
description: Operate Redis correctly - data structures, TTLs, eviction, persistence, replication, cluster, locks with fencing, and memory limits.
license: MIT
metadata:
  halx:
    category: databases
    subcategory: redis
    version: 0.1.0
    maturity: reviewed
    language: null
    tags: [redis, cache, data-structures, persistence, replication, cluster, rate-limiting, locks]
    last_reviewed: "2026-12-16"
    references:
      - https://redis.io/docs/latest/
      - https://redis.io/docs/latest/develop/use/keyspace/
      - https://raft.github.io/
---

# Redis Operations

## Mission and Scope

Use Redis as what it is - an in-memory data-structure server - with correct key design, expiry, memory limits, persistence choices, and HA topology. Includes caching, counters, rate limiting, queues/streams, sessions, and distributed locks (with their limits).

Redis for caching strategy is covered in `caching-strategies`; this skill is the Redis-specific mechanics.

## When to Use

Use when:

- Adding or reviewing Redis usage (cache, session, rate limiter, queue, leaderboard).
- Redis memory grows, latency spikes, or keys disappear unexpectedly.
- Choosing persistence, eviction policy, Sentinel vs Cluster.
- Implementing a distributed lock or idempotency store.

When not to use:

- You need a durable primary database - use PostgreSQL or similar (Redis is not a system of record for critical data without a durability design).
- The problem is cache invalidation strategy - `caching-strategies`.

## Required Inputs

- Redis version and topology (standalone, Sentinel, Cluster, managed service).
- Durability requirements (can you lose the last N seconds? everything?).
- Memory budget and eviction expectations.
- Access pattern (read/write ratio, key sizes, hot keys).
- Multi-tenancy and security requirements.

## Core Model

- Single-threaded command execution (per node) - a slow command (`KEYS *`, large `SMEMBERS`, big Lua) blocks everything.
- In-memory with optional persistence: RDB snapshots, AOF (appendfsync everysec loses up to ~1 s), or none.
- Replication is asynchronous by default: a failover can lose recent writes; `WAIT` reduces but does not eliminate the window.
- Cluster: 16384 hash slots; multi-key operations need hash tags (`{user:1}:profile`) to land in one slot.
- Eviction under `maxmemory`: policy decides what dies - including data you assumed was permanent.

## Workflow

### 1. Choose the data structure

| Need | Structure | Notes |
| --- | --- | --- |
| Cache value / counter | String (`GET/SET EX`, `INCR`) | Always set TTL |
| Object fields | Hash | `HSET user:1 name ...`; avoid huge hashes |
| Queue | List (`LPUSH/BRPOP`) or Streams | List loses messages on crash without care; Streams have acks |
| Event log / consumer groups | Streams (`XADD`, `XREADGROUP`, `XACK`, pending list) | Inspect pending entries for stuck consumers |
| Leaderboard / ranking | Sorted set | `ZADD`, `ZRANGE` |
| Sliding-window rate limit | Sorted set or Lua token bucket | Atomic in Lua |
| Dedupe / set membership | Set / Bloom (module) | Large sets cost memory |
| Geo | Geo commands | |
| Session | Hash + TTL | Rotate and expire |

### 2. Design keys and expiry

```text
<app>:<entity>:<id>:<version-or-field>
halx:orders:42:status      -> "paid"
halx:session:<sid>        -> hash, TTL = session lifetime
```

Rules: prefix by app/tenant; always TTL for cached data; jitter TTLs; keep values small (KB, not MB); avoid one giant hash; never store unbounded lists/streams without trimming (`XADD MAXLEN ~`). Use `SCAN` in operations, never `KEYS`.

### 3. Make multi-command operations atomic

- `MULTI/EXEC` queues commands but cannot branch on results (use `WATCH` for optimistic concurrency).
- Lua scripts run atomically - good for token buckets and compare-and-set, bad for long loops (they block the server).
- `SET key value NX PX 5000` is the atomic primitive for "acquire if absent with expiry".

### 4. Configure memory and eviction deliberately

```conf
maxmemory 8gb
maxmemory-policy allkeys-lru     # cache instance: evict anything
# volatile-lru for mixed instances where persistent keys must survive
# noeviction for queues/rate-limit instances: fail writes instead of losing data
```

Monitor: `used_memory`, `mem_fragmentation_ratio`, evicted keys, expired keys, maxmemory hits.

### 5. Choose persistence by data class

| Data | Persistence |
| --- | --- |
| Cache (regenerable) | None is fine; RDB for warm restart speed |
| Sessions | AOF everysec + replicas; accept ~1 s loss or use a durable store |
| Rate limits / locks | Ephemeral by nature |
| Queues | AOF + Streams; check durability expectations |
| Anything critical | Do not make Redis the only copy |

AOF rewrite and RDB save fork the process - watch memory (copy-on-write can double).

### 6. Topology and HA

- Sentinel: automatic failover for non-cluster; configure quorum and client support.
- Cluster: data sharding + failover; requires hash tags for multi-key ops; resharding via `redis-cli --cluster reshard`.
- Managed services handle most HA - understand their durability guarantees anyway.
- Test failover: data loss window, client reconnection, split brain (min-replicas-to-write).

### 7. Distributed locks - only with fencing

```text
SET lock:job42 <token> NX PX 10000   # acquire
# do the work with a fencing token (monotonically increasing) checked by the resource
# release: compare token then delete (Lua), never plain DEL
```

A lock alone is unsafe: a GC pause can expire it while the holder still works (see `consensus-and-leader-election`). Use Redis locks for efficiency, and fence the actual resource.

### 8. Rate limiting

Use an atomic Lua token bucket or a sorted set sliding window (`ZADD` + `ZREMRANGEBYSCORE` + `ZCARD` + `PEXPIRE`). Beware hot keys at high QPS - shard by identity if needed.

### 9. Security

- `requirepass` / ACL users with least privilege per app; TLS.
- Bind to private interfaces; never expose Redis to the internet (a classic compromise).
- Rename/disable dangerous commands (`FLUSHALL`, `CONFIG`, `KEYS`) for app users where possible.
- Separate instances or logical DBs by trust level; do not share a cache between tenants without key scoping.
- Encrypt sensitive values or don't store them; Redis dumps are readable.

### 10. Operate

`SLOWLOG GET`, `LATENCY DOCTOR`, `INFO everything`, `--bigkeys`, `--hotkeys`, `MONITOR` (short, in debug only), memory usage per key. Alert on evictions, rejected connections, replication lag, persistence errors, and fork time.

## Decision Guide

| Question | Rule |
| --- | --- |
| Redis as primary DB? | No, unless durability and failover semantics are explicitly acceptable. |
| Eviction policy? | Cache: allkeys-lru; queues/counters: noeviction; mixed: volatile-* with TTL discipline. |
| Persistence? | Match the data class; test the restore. |
| Lock? | SET NX PX + token + fencing at the resource. |
| Queue? | Streams with consumer groups for reliability; lists for simple ephemeral work. |
| Cluster? | When data/throughput exceeds one node; otherwise Sentinel is simpler. |
| Multi-key atomic? | Same hash tag or Lua on one slot. |

## Verification

- Every cached key has a TTL (audit with `SCAN` + `TTL`).
- `maxmemory` and policy set; eviction metrics understood.
- No `KEYS` in application code.
- Persistence restore tested (stop, restart, data check).
- Failover test: measure data loss, client reconnection.
- Lock test: paused holder cannot corrupt data (fencing).
- Slowlog clean; no commands over the latency budget.
- Big/hot keys inspected.
- ACLs restrict each app; no public exposure.
- Backups of persistent data exist if the data matters.

## Common Mistakes

- No TTL (memory leak).
- `KEYS *` in production.
- Storing megabytes in one value.
- Using Redis as a database and losing data on failover.
- Lock without fencing.
- Shared instance across environments/tenants with no key namespacing.
- Unbounded lists/streams.
- Blocking commands on a shared connection pool.
- Ignoring `maxmemory` (OOM or evictions).
- Eviction policy silently deleting queue data.
- Not handling reconnect after failover.
- Storing PII unencrypted.
- Blind `FLUSHALL`/`FLUSHDB`.
- RDB-only persistence assumed to be zero-loss.

## Security Considerations

An exposed Redis is a common ransomware/backdoor vector: require auth, bind privately, use TLS, least-privilege ACLs, and network policy. Treat values as sensitive (memory dumps, RDB files), avoid PII, and audit configuration changes. Lua scripts and modules are code execution - only from trusted sources.

## Deliverables

- Key naming and TTL conventions.
- Data-structure choices per use case.
- Memory/eviction configuration.
- Persistence and HA design with tested failover.
- Lock/rate-limit implementations with their guarantees documented.
- ACL/TLS/network configuration.
- Monitoring and slowlog review.

## Completion Criteria

- [ ] TTLs on all cache keys; eviction policy matched to data class.
- [ ] No blocking commands; slowlog clean.
- [ ] Persistence and restore tested where data matters.
- [ ] HA failover tested with measured data-loss window.
- [ ] Locks fenced at the resource.
- [ ] Cluster multi-key operations respect hash tags.
- [ ] Auth/TLS/private binding/ACLs.
- [ ] Memory, evictions, and hot keys monitored.
- [ ] No critical data solely in Redis.
