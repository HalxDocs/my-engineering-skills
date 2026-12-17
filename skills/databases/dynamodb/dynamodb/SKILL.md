---
name: dynamodb
description: Design DynamoDB around access patterns - partition/sort keys, GSIs, capacity modes, conditional writes, streams, TTL, and cost.
license: MIT
metadata:
  halx:
    category: databases
    subcategory: dynamodb
    version: 0.1.0
    maturity: reviewed
    language: null
    tags: [dynamodb, aws, nosql, key-value, single-table-design, capacity, gsi, streams]
    last_reviewed: "2026-12-17"
    references:
      - https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/
      - https://aws.amazon.com/blogs/compute/choosing-the-right-dynamodb-partition-key/
      - https://docs.aws.amazon.com/amazondynamodb/latest/developerguide/bp-general-nosql-design.html
---

# DynamoDB

## Mission and Scope

Use DynamoDB as a managed key-value/document store with a design driven by access patterns: key schema, indexes, capacity, consistency, conditional writes, and cost.

## When to Use

Use when:

- Already on AWS and need a serverless, low-ops, single-digit-millisecond store at scale.
- Access patterns are known and mostly key-based lookups.
- Workloads are spiky (on-demand capacity).
- Events/jobs/session state with TTL.

When not to use:

- Ad-hoc queries, analytics, reporting, or unknown access patterns - relational or a warehouse fits better.
- Complex multi-entity transactions as the norm (transactions exist but are limited and costly).
- You need relational joins or flexible querying.
- Data is small and a single RDBMS would do - DynamoDB is a deliberate trade-off.

## Required Inputs

- Complete access pattern list (entity, query shape, frequency, read/write size).
- Item sizes and growth.
- Consistency requirements per access.
- Traffic shape (steady vs spiky) for capacity mode.
- Tenancy model and IAM boundaries.

## Workflow

### 1. Write the access pattern list first

```text
P1 Get order by id                       (1000/s)
P2 List orders for customer, newest     (200/s)
P3 Get customer by email (unique)        (50/s)
P4 Idempotency key lookup, TTL 24h       (500/s)
```

Schema design in DynamoDB is designing for these - and only these.

### 2. Model keys

```text
PK (partition key)          SK (sort key)
CUSTOMER#123                PROFILE
CUSTOMER#123                ORDER#2026-12-16#oid-9
ORDER#oid-9                 ITEM#1
IDEMPOTENCY#key-abc         META
```

- Choose a high-cardinality partition key with even access distribution.
- Sort keys enable range queries (`begins_with`, `between`) within a partition.
- Single-table design packs entities together for one-request fetches - powerful but demands discipline and documentation.
- Item max size 400 KB: store blobs in S3, keep a reference.

### 3. Avoid hot partitions

A partition serves roughly 3,000 RCU / 1,000 WCU (and 10 GB). A single hot key (e.g. `PK=TENANT#big`, or a date-based key for today's writes) concentrates load and throttles regardless of table capacity.

Mitigations: high-cardinality keys, write sharding (`PK=ORDER#oid#shard-{n}`), better access patterns, DAX/read caching for hot reads.

### 4. Indexes

- GSI: different PK/SK for another access pattern; eventually consistent; own capacity; can be sparse.
- LSI: same PK, different SK; only at table creation; shares capacity; strongly consistent reads possible (still per-partition).
- Project only needed attributes (`KEYS_ONLY`, `INCLUDE`) to save cost.
- Every GSI is a copy of the data - each one costs writes and money.
- Design so each access pattern is one query/index.

### 5. Query, never scan

`Query` on a key (with sort conditions), `GetItem` by key, `BatchGetItem` for many. `Scan` reads the whole table - acceptable only for maintenance jobs, never in a request path.

Paginate with `LastEvaluatedKey`; never load a whole partition into memory.

### 6. Capacity and cost

- On-demand for spiky/unpredictable; provisioned + auto scaling for predictable, cost-sensitive.
- Watch throttles (`ThrottledRequests`, `ProvisionedThroughputExceeded`, `Max`) and consumed capacity.
- Cost drivers: reads (eventual half the cost of strongly consistent), item size (project only what you need), GSIs, storage, backups, streams, data transfer.
- Use `ReturnConsumedCapacity` while tuning.
- TTL deletes are free-ish but not immediate (can take days) - never rely on TTL for correctness.

### 7. Correctness

- Optimistic concurrency: `ConditionExpression: "attribute_not_exists(id) OR version = :v"` with `UpdateExpression SET version = version + 1`.
- Idempotency: conditional put with an idempotency key item.
- Transactions (`TransactWriteItems`, up to 100 items) for multi-item invariants - beware cost and contention.
- Read consistency: eventual by default; `ConsistentRead=true` for read-your-writes (costs double).
- Retry with backoff on throttling (the SDK does this; configure max attempts).

### 8. Operations

- AWS Backup / PITR enabled; restore tested.
- Streams for change propagation (with an outbox-like consumer and idempotency).
- Encryption at rest (AWS-managed or customer KMS), TLS in transit.
- IAM least privilege per table/index (resource ARNs), no wildcard.
- Monitoring: throttles, latency, consumed capacity, item count, errors, GSI backpressure.
- Capacity planning: table grows; on-demand has quotas per account/region.

## Decision Guide

| Question | Rule |
| --- | --- |
| DynamoDB or Aurora/Postgres? | Unknown/ad-hoc queries or joins -> relational. Known key access at scale -> DynamoDB. |
| On-demand or provisioned? | Spiky/unknown -> on-demand; steady/high volume -> provisioned + auto scaling after measuring. |
| Single-table or multi-table? | Single-table when entities are fetched together and the team can document it; multi-table is easier to reason about. |
| GSI or application-side join? | GSI when the pattern is frequent; otherwise fetch twice. |
| Transactions? | Only for invariants spanning items; prefer single-item atomicity. |
| DAX? | Read-heavy, latency-critical, and you understand the cache-consistency trade-off. |
| TTL for deletes? | Expiry only; hard deletion for compliance needs explicit deletes. |

## Verification

- Every access pattern implemented as `Query`/`GetItem` with a documented key.
- No `Scan` in request paths (grep the code).
- Load test shows no throttling at expected peak with headroom.
- Hot key analysis from consumed capacity (`ReturnConsumedCapacity`) or CloudWatch.
- Conditional writes tested for concurrency (two writers, one wins).
- Read-your-writes uses consistent read where needed (test).
- PITR enabled and a restore test completed.
- IAM policy reviewed (no `dynamodb:*` on `*`).
- Cost estimate at expected volume.

## Common Mistakes

- Designing the table before listing access patterns.
- Hot partition keys (big tenant, date, status enum).
- Using `Scan` for production queries.
- Too many GSIs ("just in case") - cost and write amplification.
- Ignoring item size (400 KB limit, large items cost more per read/write).
- Eventual consistency assumed to be strong (read-your-writes failures after writes).
- Relying on TTL for correctness.
- No conditional writes -> lost updates.
- Provisioned capacity without auto scaling.
- Wildcard IAM.
- No PITR.
- Using DynamoDB for analytics/reporting.

## Security Considerations

IAM is the security boundary: per-table/action least privilege, no long-lived access keys in apps (use instance/task roles), and separate roles per service. Encrypt with KMS (customer-managed keys when needed), enable PITR and protect backups, and restrict access to streams. Validate all input and enforce tenant authorization in code - DynamoDB does not enforce row-level policy for you. Avoid logging full items containing PII. Be careful with `ExpressionAttributeValues` built from user input (they are parameterized, but the key/attribute names in expressions must be allowlisted).

## Deliverables

- Access-pattern catalogue.
- Key schema and GSI design with justification.
- Query implementations with pagination and projections.
- Consistency/idempotency/conditional-write decisions.
- Capacity mode and cost model.
- IAM, encryption, backup, streams.
- Monitoring and load test results.

## Completion Criteria

- [ ] Access patterns documented and mapped to keys/indexes.
- [ ] Partition keys distributed; hot keys assessed.
- [ ] No scans in request paths; projections minimal.
- [ ] Conditional writes for concurrent updates.
- [ ] Consistency choice explicit per read.
- [ ] Capacity mode and cost reviewed.
- [ ] IAM least privilege, encryption, PITR tested.
- [ ] Streams/consumers idempotent (if used).
- [ ] Load test without throttling at expected peak.
