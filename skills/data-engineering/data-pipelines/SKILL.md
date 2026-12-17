---
name: data-pipelines
description: Build batch and streaming data pipelines - ingestion, idempotent transforms, orchestration, data quality, backfills, lineage, and PII.
license: MIT
metadata:
  halx:
    category: data-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [data-engineering, etl, elt, airflow, dbt, kafka, data-quality, lineage, warehouse]
    last_reviewed: "2026-12-16"
    references:
      - https://www.getdbt.com/analytics-engineering/
      - https://airflow.apache.org/docs/
      - https://docs.databricks.com/
---

# Data Pipelines

## Mission and Scope

Move data from sources to trustworthy datasets: reliable ingestion, idempotent transformations, orchestration with retries and backfills, quality checks that fail loudly, schema evolution, lineage, retention, and cost control.

This covers the engineering of pipelines. Analytics modelling conventions belong with your warehouse tooling; database internals are in the database skills.

## When to Use

Use when:

- Building a warehouse/lake ingestion, transformation, or export pipeline.
- A dashboard is wrong, stale, or duplicated.
- Migrating from batch to streaming (or deciding not to).
- Adding a data source, a data contract, or a PII data flow.
- Debugging a backfill or a partially failed run.

When not to use:

- A one-off ad-hoc query.
- OLTP application work - the database skills apply.
- ML model training loops (related, different discipline).

## Required Inputs

- Consumers and their SLAs: freshness, completeness, accuracy, latency.
- Sources: systems, owners, access, contracts, volume.
- Key columns, grain of each dataset, and update patterns (full snapshot vs incremental).
- Data classification (PII, financial, health) and retention.
- Warehouse/platform and orchestration tooling.

## Concepts

| Term | Meaning |
| --- | --- |
| ETL vs ELT | Transform before vs after loading into the warehouse; ELT dominates with modern warehouses |
| Batch vs streaming | Periodic bulk vs continuous processing; streaming costs more operationally |
| Landing/raw | Immutable copy of source data, as close to the source as possible |
| Staging | Cleaned, typed, deduplicated |
| Marts | Business-ready tables consumed by dashboards/analysts |
| Grain | What one row means - state it explicitly for every model |
| Idempotency | Re-running a task for the same interval produces the same result |
| Watermark | Progress marker for incremental ingestion |
| Late data | Events arriving after their time window |
| Data contract | Producer-owned schema + semantics + quality expectations |
| SLI for data | Freshness, volume, schema validity, quality test pass rate |

## Workflow

### 1. Write the requirements as data SLIs

```markdown
- orders_mart: freshness <= 1 h, complete (no missing day), unique order_id, p99 query < 5 s
- PII: customer email tokenized; retention 90 days in raw, 1 year in mart
```

### 2. Design ingestion

- Land raw data immutably (append-only), partitioned by ingestion date.
- Incremental with a stable cursor: `(updated_at, id)` - not just `updated_at` (ties and clock skew drop rows).
- Handle deletes: soft-delete flags, CDC with tombstones, or periodic full reconciliation.
- Deduplicate by primary key on read, keep the latest by source timestamp + sequence.
- Record source metadata: extraction time, schema version, source host, row count.
- Never transform in the landing layer - keep the ability to replay.

### 3. Model in layers

```text
raw.<source>_<table>       -- immutable, typed loosely, PII present
staging.stg_orders        -- deduped, typed, renamed, no business logic
intermediate.int_order_items -- joins, enrichment
marts.fct_orders          -- grain: one row per order; business metrics
marts.dim_customers       -- SCD type 2 if history is needed
```

State the grain and primary key in the model header. Test uniqueness on the grain.

### 4. Transform idempotently

```sql
-- partition overwrite: safe to re-run for the same day
DELETE FROM marts.fct_orders WHERE order_date = '2026-12-16';
INSERT INTO marts.fct_orders
SELECT ... FROM staging.stg_orders WHERE order_date = '2026-12-16';
```

or `MERGE` on the key. Rules:

- Deterministic: no `now()` inside logic except a parameterized run timestamp; no random ordering; no unordered `LIMIT`.
- UTC everywhere; convert at presentation.
- Late-arriving data: either reprocess the affected window or maintain a lookback window (e.g. reprocess last 3 days daily).
- Never depend on the order of files or rows.

### 5. Orchestrate

```text
extract_orders -> stage_orders -> int_order_items -> fct_orders
                -> quality_check_orders -> refresh_dashboard_exports
```

- DAG with explicit dependencies; each task small and retryable.
- Retries must be safe (idempotent). Retry storm on a non-idempotent task duplicates data.
- Concurrency limits per source (never hammer an OLTP database).
- Parameterize the run interval for backfills (`--start --end`).
- Alert on SLA miss, task failure, and data-quality failure - not just "job crashed".
- Keep metadata (run id, interval, rows) for lineage and debugging.

### 6. Enforce data quality

```text
- not_null, unique (grain), accepted_values, relationships (FK), ranges
- freshness (max event time vs now)
- volume anomaly (row count vs trailing average, z-score or percentage)
- schema change detection
- cross-table reconciliation (sum of staging == sum of mart)
```

Fail loudly and quarantine bad partitions; never silently drop rows. Define what happens on failure: block downstream, alert, and who fixes it.

### 7. Evolve schemas safely

Additive changes with defaults; consumers tolerate unknown fields; version the contract; run old and new pipelines in parallel during migration; never rename/reuse a field in place.

### 8. Observe

Freshness, volume, schema changes, test failures, job duration trend, cost per pipeline, lineage (source -> mart -> dashboard). A dashboard with no freshness indicator is a liability.

### 9. Backfill procedure

```text
1. Confirm idempotency of every task in the range.
2. Estimate volume and cost; rate-limit against sources.
3. Run in a non-production schema/table first if possible.
4. Execute in bounded intervals with monitoring.
5. Reconcile row counts/checksums against the source.
6. Swap/verify downstream, then clean up.
```

### 10. Govern data

Classification, masking/tokenization of PII at the earliest safe layer, access control (row/column level if needed), retention/deletion automation, audit. Deletion must propagate to marts, exports, and backups per policy (`data-deletion-and-retention`).

## Decision Guide

| Question | Rule |
| --- | --- |
| Batch or streaming? | Batch unless the consumer needs seconds; streaming costs much more to operate. |
| ETL or ELT? | ELT unless data cannot leave the source untransformed (compliance) or volume demands pre-filtering. |
| Full snapshot or incremental? | Incremental with a stable cursor + periodic reconciliation; snapshots only for small tables. |
| Overwrite partition or MERGE? | Partition overwrite for periodic data; MERGE for slowly-changing keys. Both must be idempotent. |
| dbt/Airflow/Dagster/Prefect? | Use what the platform team supports; the principles are tool-independent. |
| Warehouse or lakehouse? | Based on query patterns, governance, and existing investment - not fashion. |
| Late data? | Lookback window + reprocessing, or streaming with watermarks and allowed lateness. |

## Verification

- Re-running a task for the same interval leaves the table unchanged (idempotency test).
- Row counts reconcile source -> staging -> mart.
- Quality tests run in CI/production and fail visibly.
- Backfill on a bounded range reproduces production numbers.
- Partition pruning works (`EXPLAIN` shows only relevant partitions).
- PII is masked in non-raw layers and absent from logs.
- Freshness alert fires when a source stalls (test by pausing).
- Schema change is detected before it corrupts.

## Common Mistakes

- Non-idempotent tasks retried -> duplicate rows.
- Incremental cursor on `updated_at` only -> dropped rows.
- `SELECT *` across layers -> schema drift breaks downstream.
- `now()` inside transformations -> non-reproducible results.
- Timezone mixing (local vs UTC, date vs timestamp).
- Ignoring deletes.
- Silent partial loads (a failed file skipped).
- No quality tests, or only row-count.
- Retrying forever on a deterministic error.
- Unbounded backfills hammering the source.
- Full refresh at scale because "it's simpler".
- PII flowing into marts and logs by default.
- No lineage - nobody can find the source of a wrong number.
- Dashboards without freshness/quality indicators.

## Security Considerations

- Least-privilege source credentials (read-only), separate roles per pipeline, secrets from a manager.
- Raw layers contain PII: restrict access, encrypt, mask in downstream layers, and automate retention/deletion.
- Data from external sources is untrusted: validate schema and sizes, avoid SQL injection through dynamic table/column names (allowlist).
- Orchestrator credentials are powerful: protect the UI/API and audit runs.
- Do not log row contents; log counts and keys.
- Multi-tenant data: enforce tenant filters in every model and test cross-tenant queries.
- Exports (CSV to email/S3) are a leak vector - access control and expiry.

## Deliverables

- Pipeline DAG with source, staging, mart layers.
- Data contracts and grain documentation.
- Idempotent tasks with parameterized intervals.
- Quality test suite with alerting.
- Backfill runbook.
- Lineage and freshness dashboards.
- PII handling and retention policy.

## Completion Criteria

- [ ] Data SLIs defined (freshness, completeness, accuracy).
- [ ] Raw layer immutable; replayable.
- [ ] Incremental ingestion with stable cursor and delete handling.
- [ ] Grain/keys documented and tested.
- [ ] Tasks idempotent; backfill tested.
- [ ] Quality tests fail loudly with owners.
- [ ] Schema evolution compatible.
- [ ] Lineage, freshness, and volume monitored.
- [ ] PII masked/governed with retention automation.
- [ ] Cost per pipeline tracked.
