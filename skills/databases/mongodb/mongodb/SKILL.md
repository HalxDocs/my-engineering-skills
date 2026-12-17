---
name: mongodb
description: Use MongoDB deliberately - document modelling for access patterns, compound indexes, aggregation, transactions, replica sets, sharding, and RBAC.
license: MIT
metadata:
  halx:
    category: databases
    subcategory: mongodb
    version: 0.1.0
    maturity: reviewed
    language: null
    tags: [mongodb, document-database, nosql, indexes, aggregation, sharding, replica-set, security]
    last_reviewed: "2026-12-17"
    references:
      - https://www.mongodb.com/docs/manual/
      - https://www.mongodb.com/docs/manual/data-modeling/
      - https://www.mongodb.com/docs/manual/core/data-model-design/
---

# MongoDB

## Mission and Scope

Use MongoDB as a document database with a modelled schema and indexed access patterns - not as a place to dump JSON. Covers document design, indexes, aggregation, transactions, replication, sharding, security, and operations.

## When to Use

Use when:

- The platform already runs MongoDB (managed Atlas or self-hosted).
- Data is naturally document-shaped (user profiles, content, catalogues) with a clear aggregate boundary.
- Rapid schema evolution is genuinely needed and relational migrations are the bottleneck.
- You are reviewing an existing MongoDB deployment for hot queries or bad indexes.

When not to use:

- You need multi-entity transactions and strict relational integrity as the default - PostgreSQL is usually the better choice.
- The data is mostly tabular analytics.
- Your team does not know the operational model (replica sets, sharding).

## Required Inputs

- Version and deployment (Atlas, replica set, sharded cluster).
- Access patterns: the exact queries and their frequency, before schema design.
- Data volume, growth, and document size distribution.
- Consistency requirements per read.
- Tenancy model and sensitivity.

## Workflow

### 1. Design from access patterns

```text
List the top 5 queries with shape and frequency:
1. Get user by id (1M/day)
2. List orders for a user, newest first, paginated (200k/day)
3. Admin search by email (100/day)
```

Then model:

- **Embed** when the child is always read with the parent, bounded, and updated together (order line items up to a limit).
- **Reference** when the child is shared, large, independently queried, or unbounded (log entries, events).
- **Never** create unbounded arrays in a document: they hit the 16 MB document limit and cause rewrite churn. Use a separate collection or the bucket pattern.
- Duplicate data deliberately to serve a query, and document how it is kept consistent.
- Include the tenant id in every document and every query for multi-tenant isolation.

### 2. Index for the queries you actually run

- Compound indexes follow **ESR**: Equality fields, then Sort, then Range.
- `db.orders.createIndex({ tenantId: 1, userId: 1, createdAt: -1 })` for query 2.
- Unique indexes for natural keys (`email` per tenant).
- TTL index for expiry (`expireAt`).
- Partial indexes for sparse conditions.
- Text indexes or Atlas Search for full-text (text index has limits and one per collection).
- Confirm with `explain("executionStats")`: `IXSCAN`, `totalKeysExamined` vs `nReturned`, `docsExamined`.
- Every collection with production queries needs indexes - a `COLLSCAN` on a large collection is an outage.

### 3. Query correctly

- Match on indexed fields; avoid negation (`$ne`, `$nin`) and unanchored regex on unindexed fields.
- Project only the fields needed (`{ name: 1 }`), especially for large documents.
- Paginate with a range on an indexed sort key (keyset), not `skip(100000)`.
- Avoid `$where` and arbitrary JS (slow and dangerous).
- Understand `readPreference`: primary reads are strongly consistent; secondary reads may be stale.
- Use `readConcern: "majority"` where you need committed data.

### 4. Aggregation

```javascript
db.orders.aggregate([
  { $match: { tenantId: ObjectId("..."), createdAt: { $gte: ISODate("2026-01-01T00:00:00Z") } } },
  { $group: { _id: "$status", count: { $sum: 1 }, total: { $sum: "$totalCents" } } },
  { $sort: { count: -1 } }
])
```

Put `$match` first (uses indexes), project early, and avoid `$lookup` in hot paths (application join may be better with the right indexes). Inspect with `explain`.

### 5. Transactions - only when needed

Multi-document transactions exist on replica sets (4.0+) with session-based API. Prefer a single-document atomic update (`$set`, `$inc`, `findOneAndUpdate`) or a schema that keeps the invariant in one document. When transactions are needed: short, with retries on `TransientTransactionError`, and not for high-throughput hot paths.

### 6. Replication and reads

- Replica set (3+ members) for HA; one primary, secondaries.
- Write concern: `majority` for critical writes (durability), `1` for speed.
- Read preference: `primary` for read-your-writes; `secondaryPreferred` only for staleness-tolerant work.
- Monitor replication lag (`rs.printSecondaryReplicationInfo()`), oplog size.

### 7. Sharding (only when needed)

- Choose a shard key with high cardinality, low frequency, and non-monotonic distribution; it must be in every common query (hashed or compound).
- Wrong shard key = hot shard or scatter-gather forever; it is hard to change.
- Use a mongos router; zone sharding for data locality.
- Most deployments never need sharding - exhaust indexes and scale-up first.

### 8. Security

- Enable authentication (SCRAM), create per-app users with least-privilege built-in roles (`readWrite` on one database), admin accounts separate.
- TLS for all connections; bind to private interfaces; no public exposure.
- Field-level encryption (CSFLE/Queryable Encryption) for sensitive fields, or app-level encryption.
- Encrypt backups; audit access.
- Keep the server patched; Atlas manages most of this.

### 9. Operations

Backups (`mongodump`/Atlas snapshots), restore drills, monitoring (opcounters, query targeting, replication lag, connections, disk, WiredTiger cache), slow query profiler (`db.setProfilingLevel(1, { slowms: 100 })`), compact/repair only with care, index usage stats (`$indexStats`) and dropping unused indexes.

## Decision Guide

| Question | Rule |
| --- | --- |
| Embed or reference? | Embed bounded, read-together data; reference shared/unbounded.
| Shard? | Only after indexing and vertical scaling are exhausted.
| Transaction? | Prefer single-document atomicity; transactions for genuine multi-doc invariants.
| Read from secondary? | Only when staleness is acceptable; know the lag.
| Atlas or self-hosted? | Atlas for most teams (managed backups, upgrades, security); self-hosted only with operational capacity.
| Relational or document? | Relational integrity and multi-entity transactions -> PostgreSQL.

## Verification

- `explain("executionStats")` shows `IXSCAN` and acceptable keys/docs examined for top queries.
- No collection scans on large collections in production paths.
- Document sizes bounded (p99 well under 16 MB; arrays bounded).
- Tenant filter present in every query (tested cross-tenant).
- Write concern `majority` for critical writes; read preference justified.
- Backups restored successfully.
- Auth enabled, TLS, least-privilege users, private network.
- Replication lag monitored.

## Common Mistakes

- Schema-by-accident (no model, just inserted documents).
- Unbounded embedded arrays.
- Missing indexes; ignoring `explain`.
- Index on low-cardinality or wrong order (no ESR).
- `skip` pagination at scale.
- `$lookup` in hot paths.
- Secondary reads for read-your-writes.
- Transactions for everything (or ignoring atomic operators).
- Monotonic shard keys (hot shard).
- Public exposure without auth (historic ransom attacks).
- Storing large blobs in documents (use GridFS/object storage).
- No backup restore test.
- Ignoring disk/WiredTiger cache sizing.

## Security Considerations

Never expose MongoDB publicly without auth. Enforce auth + TLS + network isolation, least privilege per service, field-level encryption for sensitive data, and encrypted backups. Treat query input as untrusted (operator injection: reject objects where strings are expected - e.g. `{$ne: null}` from JSON body; validate and cast). Avoid `$where`. Audit administrative access. Tenant isolation must be enforced in every query and ideally by role.

## Deliverables

- Document model derived from access patterns.
- Index set with `explain` evidence.
- Query and aggregation code with projections and keyset pagination.
- Transaction/atomic-update decisions.
- Replica set configuration and read/write concerns.
- Sharding decision (usually "no").
- RBAC/TLS/encryption configuration.
- Backup/restore and monitoring.

## Completion Criteria

- [ ] Schema modelled from documented access patterns.
- [ ] Bounded documents; no unbounded arrays.
- [ ] Indexes match queries (ESR), verified by explain.
- [ ] Keyset pagination; projections used.
- [ ] Atomic updates preferred; transactions justified.
- [ ] Read preference/write concern explicit.
- [ ] Sharding decision documented.
- [ ] Auth, TLS, least privilege, private network, encryption.
- [ ] Backups tested; replication lag monitored.
