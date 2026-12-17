---
name: dimensional-modelling
description: Model analytical data for clarity and speed - grain, facts and dimensions, star schemas, SCDs, conformed dimensions, and data contracts.
license: MIT
metadata:
  halx:
    category: data-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [data-engineering, dimensional-modelling, star-schema, kimball, scd, data-warehouse, analytics]
    last_reviewed: "2026-12-17"
    references:
      - https://www.kimballgroup.com/data-warehouse-business-intelligence-resources/
      - https://www.getdbt.com/analytics-engineering/
      - https://dataintensive.net/
---

# Dimensional Modelling

## Mission and Scope

Design analytical tables that answer business questions correctly and quickly: declare the grain, separate facts from dimensions, use conformed dimensions, model history (SCD), and enforce contracts with tests.

This is the modelling layer; pipeline mechanics are in `data-pipelines`.

## When to Use

Use when:

- Designing warehouse marts or semantic layers.
- A dashboard's numbers are ambiguous or disagree between teams.
- Deciding between star schema, wide tables, or data vault.
- Adding history (type 2) or slowly changing attributes.
- Reviewing a dbt model.

When not to use:

- OLTP schema design (database skills).
- Ad-hoc analysis on raw data.

## Required Inputs

- The business questions and the metrics they need.
- Source systems and their keys.
- The event/transaction grain available.
- History and audit requirements.
- Query patterns and performance constraints.
- Access-control requirements (row/column level).

## Workflow

### 1. Declare the grain first

```text
"One row per order line per day" - not "orders joined to items".
```

Write it at the top of the model. Every column must describe exactly that grain. If two rows can exist for the same business event, the grain is wrong or the metric will double count.

### 2. Identify facts and dimensions

- **Facts**: the measurable event (order placed, payment captured), with numeric measures (amount, quantity, duration) and foreign keys to dimensions.
- **Dimensions**: the descriptive context - who (customer), what (product), where (region), when (date), how (channel).
- **Measures**: additive (sum over all dimensions), semi-additive (balance - not over time), non-additive (ratio - store numerator and denominator).

Do not store a ratio as a fact; store its components.

### 3. Star schema by default

```text
        dim_date
           |
dim_customer - fct_orders - dim_product
           |
        dim_channel
```

- One fact table surrounded by dimensions.
- Snowflaking (dimensions normalized into sub-dimensions) only when a dimension is large, shared, or changing independently - it costs joins.
- Conformed dimensions (the same `dim_customer` across marts) are what make numbers comparable across dashboards. This is the most valuable part of the model.

### 4. Surrogate keys and history

- Use surrogate keys (integer or hash) in the warehouse, keeping natural keys as attributes.
- **SCD Type 1**: overwrite (no history) - for corrections only.
- **SCD Type 2**: new row per change with `valid_from`, `valid_to`, `is_current`, version - for attributes that change and matter historically (customer tier, price).
- **SCD Type 3**: previous value column - rare.
- Handle late-arriving dimensions with inferred members (`unknown` row) and update later.
- Facts join to the dimension version valid at event time (event time, not load time).

### 5. Date and time

- A `dim_date` with attributes (week, month, quarter, fiscal period, holidays, is_weekend).
- Store event timestamps in UTC; convert at presentation or provide timezone-aware date keys.
- Distinguish event time (occurred) from processing time (loaded) - late data depends on it.

### 6. Many-to-many and bridges

Use a bridge table for genuine many-to-many relationships (order ↔ promotion) with an allocation factor, or you fan out and double-count.

### 7. Raw -> staging -> marts layering

- Raw (immutable), staging (typed, deduped, one source), intermediate (business logic), marts (facts/dims optimized for consumers).
- Presentation layer (star schema) separate from integration layer (normalized/vault) if both are needed.
- Wide tables are fine for a single consumer with a clear grain; they become unmaintainable when shared.

### 8. Contracts and tests

```text
- unique(order_line_id) on the fact
- not_null on every dimension FK and the grain
- relationships(fact.product_key -> dim_product.product_key)
- accepted_values(status)
- metric reconciliation: mart revenue == source sum for the period
- freshness on each source
```

A model without a uniqueness test on its grain is not trustworthy.

### 9. Document

Data dictionary per model: grain, columns, lineage, owner, refresh, PII flags, known caveats. Column descriptions generated or hand-written but kept current.

## Decision Guide

| Question | Rule |
| --- | --- |
| Star or snowflake? | Star by default; snowflake for large shared dimensions with a join budget. |
| SCD type? | 1 for corrections, 2 for history that matters (price, plan), 3 rarely. |
| One wide table or star? | Wide for one consumer; star for reuse and clarity. |
| Data vault? | Large, many-source integration with audit needs - accept the complexity. |
| Aggregate table or query the fact? | Pre-aggregate when query cost/latency demands it, and keep it consistent with the detail. |
| Natural or surrogate keys? | Surrogate in the warehouse; natural as attributes for traceability. |
| Late-arriving events? | Reprocess the window or maintain a lookback; document the cutoff. |

## Verification

- Grain uniqueness test passes.
- Fact rows reconcile to source counts and sums.
- Dimension history correct (a changed attribute creates a new version with correct validity).
- Facts join to the version valid at event time.
- Conformed dimensions are actually shared (same keys and meaning).
- Accepted values, relationships, freshness tests pass.
- No fan-out (count before/after join).
- Dashboard numbers match the model's documented definitions.

## Common Mistakes

- No grain statement, or mixed grains in one table.
- Joining on natural keys with duplicates (fan-out, inflated sums).
- Ratios stored as facts.
- SCD Type 1 where history was needed (silent data loss).
- Fact joined to the current dimension instead of the historical one.
- Timezone mixing (day boundaries wrong).
- Snowflaking by default.
- Aggregates that disagree with detail.
- No conformed dimensions - each mart defines "customer" differently.
- Tests only on raw data, none on marts.
- Undocumented PII and no access control.
- Over-normalizing for BI, or wide tables nobody owns.

## Security Considerations

Classify columns (PII, financial, health), apply masking at the earliest safe layer, and enforce row/column-level access in marts and the semantic layer. Customers' data in dimensions requires tenant isolation (tenant column + policies + tests). Retention and deletion must propagate to models and aggregates (`data-deletion-and-retention`). Document who can query what, and do not put sensitive values in model descriptions or test fixtures.

## Deliverables

- Model map (sources -> staging -> facts/dims -> marts).
- Grain and key documentation per model.
- Conformed dimension inventory.
- SCD policy per attribute.
- Test suite (uniqueness, relationships, values, reconciliation, freshness).
- Data dictionary and lineage.
- Access control and PII classification.

## Completion Criteria

- [ ] Grain stated and tested for every model.
- [ ] Facts and dimensions separated; measures correct (additive vs ratio).
- [ ] Conformed dimensions shared across marts.
- [ ] SCD policy explicit and validated.
- [ ] Event-time joins to historical dimension versions.
- [ ] UTC storage and documented date semantics.
- [ ] Fan-out checked.
- [ ] Contracts and tests in CI.
- [ ] Metrics reconciled to source.
- [ ] Documentation and PII access controls in place.
