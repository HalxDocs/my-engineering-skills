---
name: partitioning-and-sharding
description: Split data across shards safely - choose keys, avoid hot spots, route requests, rebalance, and keep correctness during movement.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, sharding, partitioning, scaling, consistent-hashing, hot-spots, rebalancing, multi-tenant]
    last_reviewed: "2026-12-16"
    references:
      - https://martin.kleppmann.com/2017/02/28/how-to-do-distributed-consistency.html
      - https://redis.io/docs/latest/operate/oss_and_stack/reference/cluster-spec/
      - https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-partition-key-design.html
---

# Partitioning and Sharding

## Mission and Scope

Scale data and throughput beyond one node by partitioning it, without creating hot spots, cross-shard correctness bugs, or unsafe rebalancing. Covers key selection, strategies, routing, movement, and cross-partition operations.

## When to Use

Use when:

- A dataset or write rate outgrows one node (or one database's connection limit).
- Isolating tenants or regions for performance, compliance, or blast radius.
- Designing a queue or stream partition layout.
- Rebalancing or resharding an existing system.
- Debugging skew ("one shard is at 100% CPU, the others idle").

When not to use:

- The workload fits comfortably on one primary with replicas - sharding adds enormous complexity; scale vertically and optimize queries first.
- You need only read scaling - read replicas and caching come first.
- The data is small but the code is slow.

## Required Inputs

- Access patterns: the top queries and writes, with their keys.
- Data cardinality and skew (per tenant, per entity, per time bucket).
- Growth projection and rebalancing tolerance.
- Consistency requirements across keys (joins, unique constraints, transactions).
- Tenant/residency constraints.

## Strategies

| Strategy | How | Pros | Cons |
| --- | --- | --- | --- |
| Hash partitioning | `hash(key) % N` or slots | Even distribution | Range scans across all shards; resharding moves data unless slots/virtual nodes are used |
| Range partitioning | Ordered key ranges | Efficient range scans; natural for time/ID | Hot spots on monotonic keys |
| Directory / lookup | Explicit mapping key -> shard | Flexible placement, tenant moves | Lookup service is a dependency and can be stale |
| Composite (hash + range) | Hash tenant, range by time within | Isolation + locality | More complex routing |
| Geo partitioning | By region | Residency, latency | Cross-region operations |
| Fixed slots | Many logical slots mapped to nodes (Redis 16384, Kafka partitions) | Cheap rebalancing (move slots) | Slot count is a design constant |

Rules:

- Partition by the key you query by, or you get scatter-gather for every request.
- Prefer many logical partitions over `hash % nodeCount` so rebalancing moves slots, not recomputed keys.
- Never use auto-increment IDs or timestamps alone as hash keys - they concentrate new writes.

## Hot Spots

| Cause | Symptom | Mitigation |
| --- | --- | --- |
| Celebrity / huge tenant | One shard saturated | Dedicated shard for large tenants; sub-shard by another key |
| Monotonic key (time, sequence) | Latest shard gets all writes | Hash the key, add a salt/bucket, or range by time deliberately with pre-splitting |
| Skewed natural key | Uneven distribution | Composite key, virtual nodes |
| Queue partition key with one busy entity | One consumer lags | More partitions, or a key with higher cardinality |
| Rebalance without load awareness | New node overloaded | Rate-limited movement |

Measure skew: per-shard QPS, bytes, row counts, p99. Alert on max/median ratio, not just averages.

## Workflow

### 1. Decide if you must shard

Exhaust: query optimization, indexes, caching, read replicas, connection pooling, archiving, table partitioning (single node), vertical scaling. Sharding is a one-way door in complexity.

### 2. Model access first

```text
Top operations:
1. Get order by id                      -> key: order_id
2. List orders for a customer (page)     -> key: customer_id  (conflict!)
3. Admin report across all orders       -> scatter-gather or warehouse
```

If two hot access paths need different keys, choose the dominant one, co-locate by the other, or duplicate (read model / secondary index with its own shard key). Say which paths become expensive.

### 3. Choose the key

Checklist: high cardinality, even distribution, present in the dominant queries, stable (never changes), aligns with tenant isolation, no pathological hot keys.

```text
tenant_id        -> good isolation, bad if one tenant is huge
hash(tenant_id)  -> evens tenants, loses range locality
customer_id      -> good for customer queries, bad for global order lookup
order_id (hash)  -> even, but customer listing becomes scatter-gather
```

### 4. Choose the topology and slot count

- Fixed slots: e.g. 1024 logical partitions mapped to nodes. Rebalancing moves whole slots.
- Replication per shard (leader + followers) for durability and read scaling.
- Number of partitions >> nodes (e.g. 4-10x) so future growth can move without resplitting.

### 5. Route requests correctly

```text
client -> routing layer (consistent view of slot -> node map)
       -> shard leader for writes
       -> shard replica for reads (if stale reads are acceptable)
```

- The routing map is configuration: version it, cache it, and handle "wrong node" responses by refreshing and retrying (idempotently).
- Derive tenant from authenticated identity, never from a client-supplied header alone.
- Sticky sessions are not a routing strategy - shard by data key.

### 6. Handle cross-shard operations

| Operation | Approach |
| --- | --- |
| Query by another key | Secondary index (its own sharded index), search engine, or scatter-gather with a tight timeout |
| Global unique constraint | Dedupe service/consensus or hash-based placement; uniqueness across shards is hard |
| Multi-row transaction | Avoid; use saga or co-locate related entities by the same key |
| Aggregation/reporting | Stream to a warehouse; do not query all shards per request |
| Fan-out | Bound concurrency and tolerate partial results (report which shards failed) |

### 7. Rebalance safely

```text
1. Add the new node to the map (no data yet, or a small set of slots).
2. Move slots one at a time: snapshot + catch-up replication, then atomic ownership switch (epoch/version).
3. During movement: writes go to the old owner until the switch; reads depend on the strategy.
4. Verify counts/checksums per slot; then delete the old copy after a grace period.
5. Rate-limit movement so client traffic is not starved.
```

Two owners must never accept writes for the same slot: use an epoch/version in the routing map and fence stale owners (same fencing idea as leader election).

### 8. Worked Scenario: Multi-Tenant SaaS

```text
Small/medium tenants -> shared shards keyed by hash(tenant_id)
Very large tenant   -> dedicated shard (move it when it outgrows a threshold)
Residency-bound     -> region-specific shard group
```

Trade-off: shared shards maximise utilisation but let one tenant degrade others; dedicated shards isolate but waste capacity. Decide thresholds from measured per-tenant load, and make tenant relocation a supported operation.

### 9. Operate and observe

Per-shard metrics (QPS, latency, storage, replication lag, slot ownership), skew ratio, rebalance progress, cross-shard query rate and latency, failed routing retries. Runbooks for slot movement, node loss, and hot-tenant relocation.

## Decision Guide

| Question | Rule |
| --- | --- |
| Shard now? | Only after single-node optimizations are exhausted and growth is measured. |
| Key? | The dominant access path, high cardinality, even, immutable, tenant-aware. |
| Hash or range? | Hash for even load; range for scan-heavy/time-series with pre-splitting. |
| How many partitions? | Many logical slots (4-10x nodes) mapped to physical nodes. |
| Tenant isolation? | Large tenants dedicated, small tenants shared with limits. |
| Cross-shard transaction? | Co-locate or saga; avoid distributed locks. |
| Global index? | Search/warehouse/own sharded index - accept the consistency lag. |

## Verification

- Skew measured under realistic load (max/median shard CPU, QPS, bytes).
- Resharding test: move a slot under load; no lost writes, no double writes (epoch check), bounded latency.
- Routing map change handled by clients (stale map -> redirect -> retry).
- Cross-shard operations have timeouts and partial-failure behaviour.
- Tenant isolation test: tenant A cannot route to tenant B's data.
- Rebalancing rate-limited; rebalance does not cause an outage.
- Hot-tenant test: one heavy tenant does not starve the shared shard (or the trade-off is documented).

## Common Mistakes

- **Sharding prematurely** - complexity that the workload did not require.
- **Choosing a key that does not match query patterns** - every request becomes scatter-gather.
- **Monotonic keys** - all writes hit one shard.
- **`hash % N`** - resharding rewrites everything.
- **Two owners during movement** - double writes.
- **Assuming even distribution** - measure skew.
- **Cross-shard joins per request**.
- **Rebalancing without rate limits** - outage during migration.
- **Tenant derived from a client header** - isolation bypass.
- **No plan for the huge tenant** - one shard melts.
- **Secondary index treated as strongly consistent** without saying so.

## Security Considerations

- Tenant identity comes from authenticated claims; the shard key must be derived server-side.
- Per-shard credentials with least privilege; a compromised shard should not read all tenants.
- Data residency: shard placement must respect legal constraints, and deletion must cover all copies (replicas, backups, indexes, caches).
- Hot-tenant DoS: per-tenant quotas and isolation are availability controls.
- Routing maps and directory services are high-value targets - protect and audit changes.
- Decommissioning a shard requires secure deletion of its data.

## Deliverables

- Access-pattern analysis and chosen shard key with trade-offs.
- Topology and slot map.
- Routing design (authoritative map, epoch, client behaviour).
- Rebalancing procedure and rollback.
- Cross-shard operation strategy.
- Skew and health metrics.

## Completion Criteria

- [ ] Single-node optimizations exhausted before sharding.
- [ ] Key chosen from measured access patterns; skew estimated.
- [ ] Fixed logical slots mapped to physical nodes.
- [ ] Routing uses authenticated tenant identity and an epoch/version.
- [ ] Rebalancing is rate-limited, fenced, and tested under load.
- [ ] Cross-shard operations bounded with partial-failure semantics.
- [ ] Hot-tenant strategy exists.
- [ ] Per-shard observability and runbooks.
