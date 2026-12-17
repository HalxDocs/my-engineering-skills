---
name: idempotency-and-exactly-once
description: Make effects happen once despite retries - idempotency keys, dedupe stores, inbox/outbox, and crash-point reasoning.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, idempotency, exactly-once, outbox, inbox, retries, deduplication]
    last_reviewed: "2026-12-16"
    references:
      - https://stripe.com/docs/api/idempotent_requests
      - https://microservices.io/patterns/data/transactional-outbox.html
      - https://www.enterpriseintegrationpatterns.com/patterns/messaging/IdempotentReceiver.html
---

# Idempotency and Exactly-Once Effects

## Mission and Scope

Guarantee that an operation's *effect* happens at most once (and, with retries, exactly once from the user's perspective) even though messages and requests arrive multiple times. Covers idempotency keys, deduplication stores, inbox/outbox patterns, natural idempotency, and crash-point analysis.

## When to Use

Use when:

- Any mutating operation can be retried (payments, emails, provisioning, inventory).
- Consuming a queue with at-least-once delivery.
- A timeout leaves the outcome unknown.
- An API accepts client retries across network failures.

When not to use:

- Read-only operations (naturally idempotent, though caching still matters).
- A single-process operation with no retries possible.

## Required Inputs

- The operation and its side effects (which are irreversible? which cost money?).
- Client identity and tenant scope.
- Retry window and storage available for dedupe records.
- Delivery semantics of each transport in the path.

## Semantics: Delivery vs Effect

| Claim | Reality |
| --- | --- |
| At-most-once delivery | Possible: ack first, but may lose work |
| At-least-once delivery | The practical default: may duplicate |
| Exactly-once *delivery* | Not achievable in general across crashes and partitions |
| Exactly-once *effect* | Achievable: at-least-once delivery + idempotent processing (or atomic dedupe with the effect) |

Design for duplicates. The question is never "will it arrive twice?" but "what happens when it does?".

## Workflow

### 1. Identify the effect boundary

Name the irreversible effect (`charge card`, `send email`, `provision VM`, `increment inventory`). Idempotency must cover the effect, not just the protocol.

### 2. Choose the mechanism

| Mechanism | Use when | Notes |
| --- | --- | --- |
| Naturally idempotent op (`SET`, `UPSERT`, `DELETE`, guarded state transition) | State can be expressed as a target | Best: no dedupe store |
| Idempotency key + dedupe record | External API mutations, client retries | Key design matters |
| Inbox table | Consuming messages | Insert key + apply effect in one transaction |
| Outbox | Publishing after a DB commit | Avoids lost/phantom events |
| Unique constraint on a business key | The operation has a natural key (`order_id` once) | Simple and strong |
| Request fingerprint | Detect key reuse with different payload | Reject, do not silently replay |

### 3. Design the idempotency key

Rules:

- **Client-generated** (the retrier knows it) - UUIDv4/ULID or a natural key.
- **Scoped**: include or store tenant + operation; the same key from another tenant must not replay a response.
- **Stored with the request fingerprint** (hash of method + path + body) - the same key with a different payload is a client error, not a replay.
- **TTL** longer than the maximum retry window (24 h is common), then cleaned up.
- **Unguessable** if responses are replayed.
- Never reuse keys across operations.

### 4. Implement with a state machine

```text
(none) --claim--> in_progress --success--> completed (store response)
                         └--failure--> failed (allow retry or store error)
in_progress + duplicate request --> 409 Conflict or wait, never a second effect
completed + duplicate --> replay the stored response
```

SQL sketch (PostgreSQL):

```sql
CREATE TABLE idempotency_keys (
    key           text PRIMARY KEY,
    tenant_id     bigint NOT NULL,
    request_hash  bytea NOT NULL,
    status        text NOT NULL CHECK (status IN ('in_progress', 'completed', 'failed')),
    response_code integer,
    response_body jsonb,
    created_at    timestamptz NOT NULL DEFAULT now(),
    expires_at    timestamptz NOT NULL
);

-- Claim atomically: exactly one request wins.
INSERT INTO idempotency_keys (key, tenant_id, request_hash, status, expires_at)
VALUES ($1, $2, $3, 'in_progress', now() + interval '24 hours')
ON CONFLICT (key) DO NOTHING;
```

If the insert affects 0 rows: load the row, verify `tenant_id` and `request_hash`, then either replay the completed response or return 409/202 for in-progress. On success, update to `completed` with the response **in the same transaction as the effect** where possible.

```sql
BEGIN;
  -- effect
  UPDATE accounts SET balance = balance - 100 WHERE id = $1 AND balance >= 100;
  -- record completion
  UPDATE idempotency_keys SET status = 'completed', response_code = 200, response_body = $2 WHERE key = $3;
COMMIT;
```

If the effect is external (third-party charge), you cannot be atomic with it: store `in_progress` before, and reconcile after (query by reference, provider idempotency key).

### 5. Think in crash points

For each step, ask what happens if the process dies *here*:

```text
A. key claimed, effect not sent        -> retry sends the effect (fine)
B. effect sent, provider processed, response lost -> retry: provider dedupes by key (must supply key)
C. effect done, dedupe not committed   -> retry: duplicate effect unless dedupe is atomic or reconcilable
D. dedupe committed, response lost     -> retry: replay stored response (fine)
```

Point C is why external effects need provider-side idempotency or a reconciliation query; no local database can make a remote charge atomic with your state.

### 6. Exactly-once effects in event pipelines

Transactional outbox + inbox:

```text
Producer tx: [business change] + [INSERT INTO outbox(event_id, payload)] COMMIT
Relay:       read outbox SKIP LOCKED -> publish -> mark sent (or rely on consumer dedupe)
Consumer tx:[INSERT INTO inbox(event_id) ON CONFLICT DO NOTHING] + [apply effect] COMMIT
```

If the inbox insert conflicts, the consumer acks without applying the effect again. Both sides use the same event id.

### 7. Prefer natural idempotency

- `UPDATE ... WHERE status = 'pending'` (guarded transition) - second execution affects 0 rows.
- `INSERT ... ON CONFLICT DO NOTHING` on a business key.
- Absolute writes (`SET status='sent'`) instead of increments (`count = count + 1`).
- Reconciliation jobs for anything that cannot be made idempotent.

### 8. Test it adversarially

- Fire 50 concurrent identical requests; assert one effect and consistent responses.
- Kill the process between effect and dedupe commit; restart; assert reconciliation or provider dedupe.
- Redeliver a queue message after success; assert no duplicate.
- Reuse a key with a different payload; assert rejection.
- Expire a key, retry; document the behaviour.
- Cross-tenant key reuse; assert isolation.

## Decision Guide

| Situation | Mechanism |
| --- | --- |
| Pure state update | Guarded update or UPSERT |
| Third-party API with idempotency support | Send your key, store the response |
| Third-party without support | Store operation id/reference, query status before retry, reconcile |
| Queue consumer | Inbox table + effect in one transaction |
| Publish side effects after DB commit | Outbox |
| Client retries a create | Idempotency-Key header + response replay |
| Money movement | Provider key + local state machine + reconciliation |

## Verification

- Exactly one effect under concurrent duplicates (test).
- Same key + different payload rejected.
- Response replay consistent (status and body).
- Crash-between-effect-and-record reconciled.
- Inbox/outbox rows and effects commit together.
- TTL and cleanup configured.
- Metrics: duplicate hits, conflicts, reconciliation mismatches.

## Common Mistakes

- **Retrying without a key** and hoping.
- **Key only in the client**, not passed to the provider.
- **Dedupe after the effect**, non-atomically (crash point C).
- **Same key, different payload silently replayed** - use a fingerprint.
- **Global (unscoped) keys** - cross-tenant replay.
- **In-memory dedupe only** - lost on restart.
- **Exactly-once claimed from a broker setting** without consumer-side dedupe.
- **Ignoring the in-progress state** - two workers double-process.
- **Unbounded key storage** - no TTL or cleanup.
- **Testing only the retry path**, not the crash between effect and record.
- **Increment semantics** (`count++`) instead of absolute state.

## Security Considerations

- Keys must be unguessable and scoped to the tenant/identity; otherwise a guessed key can replay another principal's response.
- Verify tenant/identity on replay, never trust the stored row alone.
- Stored responses may contain sensitive data - protect the table, limit TTL, and never cache secrets.
- Rate-limit key creation to prevent storage exhaustion (an attacker flooding unique keys).
- The dedupe table is a trust boundary: its rows authorize replays.
- Do not log full payloads or keys that embed credentials.

## Deliverables

- Idempotency design per mutating operation (mechanism, key, scope, TTL).
- Dedupe/inbox schema and state machine.
- Reconciliation procedure for external effects.
- Adversarial tests (concurrency, crash points, redelivery, key reuse).
- Metrics and alerts for duplicates and mismatches.

## Completion Criteria

- [ ] Every retryable mutation has a stated idempotency mechanism.
- [ ] Keys are client-generated, scoped, fingerprinted, expiring.
- [ ] Dedupe committed atomically with the effect, or reconciled.
- [ ] Crash points A-D reasoned through and tested.
- [ ] Queue consumers use inbox/outbox or equivalent.
- [ ] Cross-tenant replay impossible (tested).
- [ ] Natural idempotency preferred where possible.
- [ ] Metrics and cleanup in place.
