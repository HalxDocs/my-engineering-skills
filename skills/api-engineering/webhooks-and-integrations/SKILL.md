---
name: webhooks-and-integrations
description: Design and consume webhooks safely - signed payloads, retries, idempotency, replay, dead letters, and consumer verification.
license: MIT
metadata:
  halx:
    category: api-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [api, webhooks, integrations, hmac, idempotency, retries, events]
    last_reviewed: "2026-12-16"
    references:
      - https://docs.github.com/en/webhooks/using-webhooks/validating-webhook-deliveries
      - https://stripe.com/docs/webhooks
      - https://www.standardwebhooks.com/
---

# Webhooks and Integrations

## Mission and Scope

Send and receive event callbacks that are authenticated, retry-safe, observable, and recoverable. A webhook is an at-least-once HTTP push to a party you do not control - design both sides accordingly.

Covers producer (sender) and consumer (receiver) responsibilities. REST design is in `rest-api-design`; queue-based messaging in `messaging-patterns`.

## When to Use

Use when:

- Building a webhook feature for customers or partners.
- Consuming a third-party webhook (payments, source control, email, CI).
- Debugging duplicate, missing, or out-of-order webhook events.
- Designing an integration with an external system that pushes events.

When not to use:

- Internal pub/sub where you control both sides (use messaging patterns).
- Polling integrations (different retry semantics, still needs idempotency).

## Required Inputs

- Event catalogue and payload schemas, with versioning.
- Delivery guarantee you need (at-least-once is the practical default).
- Subscriber capabilities: endpoint availability, signature support.
- Security requirements: secret management, rotation.
- Volume and retry budget.

## Workflow

1. Define the event catalogue, payload schema, and versioning rules.
2. If you produce webhooks: sign the raw body, set retry/backoff limits, dead-letter, and expose delivery logs and replay.
3. If you consume webhooks: verify the signature over raw bytes with timestamp tolerance, persist the event quickly, acknowledge, then process asynchronously.
4. Make processing idempotent and reconcile against the provider when events are missed.
5. Operate: alerts for signature failures and backlog, retention for replay, authorized replay, and secret rotation.
6. Test tampering, duplicates, retries, ordering, and replay before launch.

## Producer Design (you send)

```text
Event occurs -> outbox row -> relay delivers over HTTPS:
  POST <subscriber endpoint>
  Content-Type: application/json
  X-Event-Id: evt_...
  X-Event-Type: payment.succeeded
  X-Timestamp: 1766000000
  X-Signature: v1=<hex HMAC-SHA256(secret, timestamp + "." + raw_body)>
  body: {"id": "...", "type": "...", "version": 2, "created_at": "...", "data": {...}}
```

Requirements:

- **Event id**: stable and unique; retries reuse the same id.
- **Signed raw body + timestamp** with a per-endpoint secret; rotate with a dual-secret window.
- **Retries**: at least 3-5 with exponential backoff and jitter over hours (e.g. 1 min, 5 min, 30 min, 2 h), then move to a dead-letter store with a replay API.
- **At-least-once**: document it; consumers must dedupe.
- **Ordering**: no global order; if order matters, include a sequence number per entity and let the consumer reorder or fetch latest state.
- **Timeouts**: short (e.g. 10 s), no redirects, TLS verification on.
- **Circuit breaking per endpoint**: a broken subscriber must not consume all delivery capacity.
- **Thin vs fat payloads**: include enough to act, plus an API to fetch the full resource.
- **Delivery log + dashboard**: subscribers can see attempts, responses, and replay.
- **Endpoint verification**: an initial challenge (echo a token) before enabling delivery.
- **Rate limiting** per subscriber and a fair scheduler.
- **No secrets/PII in payloads** beyond what the event needs.

## Consumer Design (you receive)

### 1. Verify before parsing

- Read the **raw body** (signature is over raw bytes; JSON re-serialization breaks it).
- Verify HMAC in constant time, with a timestamp tolerance window.
- Reject unknown event types or version mismatches safely (log, quarantine, do not crash).

Verified example (compiles with `go vet` in the repository's validation):

```go
package webhook

import (
	"crypto/hmac"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"strconv"
	"time"
)

var ErrSignature = errors.New("invalid webhook signature")

// Verify checks an HMAC-SHA256 signature over "<timestamp>.<body>" and rejects
// stale timestamps to limit replay. Compare with hmac.Equal (constant time).
func Verify(secret, body []byte, timestamp, signature string, tolerance time.Duration, now time.Time) error {
	ts, err := strconv.ParseInt(timestamp, 10, 64)
	if err != nil {
		return ErrSignature
	}
	if delta := now.Sub(time.Unix(ts, 0)); delta > tolerance || delta < -tolerance {
		return ErrSignature
	}
	mac := hmac.New(sha256.New, secret)
	mac.Write([]byte(timestamp))
	mac.Write([]byte("."))
	mac.Write(body)
	expected := hex.EncodeToString(mac.Sum(nil))
	if !hmac.Equal([]byte(expected), []byte(signature)) {
		return ErrSignature
	}
	return nil
}
```

Notes: a timestamp check limits replay only within the window - also store event ids to dedupe. Signature format (`v1=` prefix, multiple signatures during rotation) is vendor-specific; parse accordingly.

### 2. Respond fast, process asynchronously

- Acknowledge with 2xx after persisting the event (e.g. to a queue/inbox table), then process.
- If processing is synchronous, keep it under the sender's timeout or you will get retries and duplicates.
- Return 4xx only for permanent problems (bad signature -> 401, malformed -> 400); the sender may stop retrying.

### 3. Make processing idempotent

```sql
INSERT INTO webhook_inbox (event_id, received_at) VALUES ($1, now())
ON CONFLICT (event_id) DO NOTHING;
-- 0 rows inserted => already handled: ack and return
```

Or an idempotent state transition. Retries and duplicates are guaranteed, not hypothetical.

### 4. Handle disorder and gaps

- Events may arrive out of order or late: include timestamps/sequence and either ignore older events (`WHERE version < $new`) or fetch current state from the API.
- Missing events: reconcile periodically (list resources changed since last sync) rather than trusting the stream alone.

### 5. Operate

- Alert on signature failures (configuration error or attack), processing backlog, dead letters.
- Keep the raw event (with retention and PII policy) for replay.
- Test with the provider's CLI/fixtures (e.g. Stripe CLI) and a local tunnel in development, never production endpoints.

## Decision Points

| Question | Rule |
| --- | --- |
| At-least-once or at-most-once? | At-least-once + consumer idempotency. |
| Signature scheme? | HMAC-SHA256 over timestamp + raw body, per-endpoint secret, rotation window. |
| Retry count? | Enough for hours of subscriber outage, bounded by cost; then dead letter + replay. |
| Sync or async processing? | Async after fast ack for anything non-trivial. |
| Order guarantees? | None globally; sequence per entity if needed. |
| Payload size? | Small; full resource via API with auth. |
| Replay? | Manual API with authorization and audit for the dead-letter set. |

## Verification

- A tampered body/signature is rejected (test).
- An old timestamp is rejected (test).
- Duplicate delivery produces one effect (test).
- Sender retries on 5xx/timeout and stops on 4xx (test with a fake endpoint).
- Dead-letter + replay works (test).
- Endpoint verification challenge works.
- Delivery log shows attempts and response codes.
- Secret rotation works with dual secrets.
- Consumer handles unknown event types without crashing.
- No secrets logged.

## Common Mistakes

- Signing the parsed JSON instead of the raw body.
- Comparing signatures with `==` (timing) or without hex decoding.
- No timestamp/replay protection.
- Assuming exactly-once delivery.
- Processing synchronously and exceeding the timeout -> retries -> duplicates.
- No idempotency.
- Retrying forever, or not at all.
- No dead letter or replay.
- No endpoint verification (typo sends data to the wrong host).
- Trusting payload fields as authoritative without API verification (a forged-but-validly-signed event from a compromised subscriber secret).
- Global ordering assumptions.
- Using production endpoints in dev tests.
- No delivery observability.
- Logging full payloads with PII.

## Security Considerations

Webhooks are unauthenticated input unless verified. Verify signatures over raw bytes with constant time comparison, enforce timestamp tolerance plus dedupe, use HTTPS with valid certificates (no redirects), and scope secrets per endpoint. Treat payload content as untrusted: validate schema, authorize the action based on your own data, and never execute commands or fetch URLs from payload fields without controls (SSRF). Protect the webhook secret like a password; rotate on suspicion. The receiver endpoint is public - rate limit, bound body size, and log minimally. On the sender side, do not leak data to an unverified endpoint, and redact logs.

## Deliverables

- Event catalogue with versioned schemas.
- Signed delivery with retries, backoff, dead letter, replay.
- Consumer verification + idempotent processing + async pipeline.
- Delivery logs/dashboard and alerts.
- Secret management and rotation procedure.
- Tests for tampering, duplicates, retries, and replay.

## Completion Criteria

- [ ] Events versioned with stable ids.
- [ ] Raw-body HMAC with timestamp and constant-time compare.
- [ ] At-least-once semantics documented; consumers idempotent.
- [ ] Retry policy with jitter, timeout, circuit breaking, dead letter, replay.
- [ ] Endpoint verification.
- [ ] Delivery observability for both sides.
- [ ] Secrets per endpoint, rotatable.
- [ ] Reconciliation for missed events.
- [ ] Replay requires authorization and is audited.
- [ ] No PII/secrets in logs.
