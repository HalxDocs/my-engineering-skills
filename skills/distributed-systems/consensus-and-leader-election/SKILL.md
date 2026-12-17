---
name: consensus-and-leader-election
description: Use consensus systems safely - quorums, leases, fencing tokens, split-brain, and leader failover that cannot corrupt data.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, consensus, raft, paxos, leader-election, leases, fencing, etcd, zookeeper]
    last_reviewed: "2026-12-16"
    references:
      - https://raft.github.io/
      - https://martin.kleppmann.com/2016/02/08/how-to-do-distributed-locking.html
      - https://etcd.io/docs/
---

# Consensus and Leader Election

## Mission and Scope

Use consensus-backed systems (etcd, Consul, ZooKeeper, Kafka KRaft, Kubernetes leases, Patroni) for what they are good at - small amounts of critical metadata, leader election, configuration, coordination - and use their guarantees correctly: quorums, leases, fencing, and failover handling without split-brain writes.

## When to Use

Use when:

- Electing a single active worker/scheduler.
- Storing cluster configuration or service discovery metadata.
- Implementing distributed locks or leases.
- Understanding why a cluster lost or duplicated work during a failover.
- Choosing between a database primary, a consensus store, or a simple single-writer design.

When not to use:

- Storing application data or high-volume state (use a database).
- The correctness need can be met by a single database primary or partitioning (simpler).
- You are not prepared to operate a quorum system.

## Required Inputs

- What must be decided (one leader? a lock? config?).
- Failure assumptions (crash, pause, partition, clock skew).
- Cluster topology and failure domains.
- Recovery requirements (how fast must failover be?).

## What Consensus Guarantees

A consensus protocol (Raft, Paxos, Zab) lets a set of nodes agree on a sequence of values despite crashes and network partitions, as long as a **majority quorum** can communicate.

Key properties:

- **Agreement**: no two nodes commit different values at the same log index.
- **Durability of committed entries**: a committed entry survives minority failures.
- **Leader-based efficiency**: a leader proposes; a majority must replicate before commit.
- **Terms/epochs**: every leadership period has a monotonically increasing number; stale leaders are rejected by followers.

Limits:

- Requires a majority: a 3-node cluster tolerates 1 failure; 5 tolerates 2. A partition that isolates the leader but leaves a majority on the other side causes the leader to step down (after losing quorum) - after a delay.
- **FLP**: deterministic consensus with liveness is impossible in a fully asynchronous model with one faulty process; real systems use timeouts and randomness, which is why failover takes seconds and leases assume bounded clocks.
- Consensus is expensive: every decision costs a round trip to a majority. Do not put hot data in it.

## Leases, Locks, and Fencing

A lock service granting a lease is **not enough** for correctness:

```text
1. Client A acquires lease (TTL 10 s).
2. A pauses (GC, VM freeze) for 15 s; the lease expires.
3. B acquires the lease and starts work.
4. A wakes up, still believes it holds the lease, and writes.
-> Two writers. Corruption.
```

The fix is **fencing**: every write carries the lease's monotonically increasing token, and the resource rejects stale tokens.

```sql
-- epochs 41 (A, stale) and 42 (B, current)
UPDATE jobs SET status = 'done', result = $2
WHERE id = $1 AND lock_epoch = 42;   -- A's update with epoch 41 affects 0 rows
```

Rules:

- The lock service issues strictly increasing tokens.
- Every side effect (DB write, file write, external call) is fenced or idempotent under the token.
- External APIs without fencing need idempotency keys tied to the token or a single-writer design.
- Never treat "I hold the lock" as proof without fencing at the resource.

Redis-based locks (including Redlock) are a contested foundation for correctness: Martin Kleppmann's critique is that a client pause can violate mutual exclusion, and fencing is still needed. Use them for efficiency, not safety, unless you understand the failure model.

## Workflow

### 1. Decide whether you need consensus at all

| Need | Simpler option |
| --- | --- |
| One writer for data | Single database primary / partition ownership |
| Exclusive work per item | `UPDATE ... WHERE status='pending' RETURNING` (SKIP LOCKED) |
| Config distribution | Deploy-time config or a database table |
| Leader for periodic jobs | Kubernetes Lease / managed scheduler |
| Cross-cluster coordination | Consensus store, managed |

Only reach for a quorum system when you need agreement on a small critical fact across failures.

### 2. Choose the system

| System | Use for | Notes |
| --- | --- | --- |
| etcd | Kubernetes metadata, config, leases | Small values (default limit ~1.5 MB), linearizable reads on leader |
| ZooKeeper | Legacy coordination, Kafka (older) | Sessions, ephemeral nodes, znodes |
| Consul | Service discovery, KV, health | Raft-backed |
| Kubernetes Lease | In-cluster leader election | Built in, watch-based |
| Kafka KRaft | Kafka metadata | Internal |
| Patroni/etcd | PostgreSQL failover | Understand the fencing of the DB promote |
| Database advisory locks | Single-DB coordination | The DB is the arbiter; no cross-system guarantees |

### 3. Size and place the cluster

- Odd number: 3 minimum for production, 5 for more failure tolerance.
- Spread across failure domains (zones), not all in one rack.
- Quorum latency matters: cross-region quorum adds write latency; do not split a 3-node cluster across two regions with asymmetric latency.
- Backups of the consensus state matter (it holds your cluster config).

### 4. Write the leader protocol

```text
- Acquire lease with TTL 15 s, renewal every 5 s.
- On acquisition, read the current epoch; every write uses epoch.
- On renewal failure: stop work immediately, do not perform new side effects.
- In-flight work: fenced by epoch at the resource.
- On shutdown: release lease after draining.
```

Never keep doing work "while the lease is probably still valid".

### 5. Handle reads correctly

- Linearizable read: through the leader (or a read index protocol).
- Follower reads: may be stale - acceptable only for non-critical data.
- After a leader change, clients must re-resolve the leader and retry idempotently.
- Watch for changes instead of polling; handle watch reconnect and missed events (reconcile on reconnect).

### 6. Test the failure modes

- Kill the leader: a new one is elected; no double side effects (check fenced writes).
- Partition the leader from the majority: it must stop acting as leader; the majority elects a new one.
- **Pause** the leader (`SIGSTOP`) past the lease: the paused process must not be able to corrupt data when resumed.
- Clock jump/skew on a node: leases must not permit split brain.
- Minority partition: no progress, no corruption.
- Slow disk on the leader: elections and timeouts behave as documented.

Assert invariants (single active writer, no lost update), not just "the cluster recovered".

### 7. Observe

Leader changes, election duration, lease acquisition failures, proposal latency, WAL/fsync latency, member health, quorum availability. Alert on no-leader for too long and frequent elections (flapping).

## Decision Guide

| Question | Rule |
| --- | --- |
| Need a lock or a lease? | Lease with TTL and fencing token. |
| Need mutual exclusion for a database write? | Use the database's own conditional update/row lock, not an external lock. |
| Need leader election? | Use the platform primitive (K8s Lease) or a consensus store; do not invent it. |
| 2-node cluster? | No - it tolerates no failures and adds latency. Use 3. |
| Multi-region quorum? | Only with an explicit latency budget; consider a single-primary region plus async replicas. |
| etcd as app database? | No - small metadata only. |
| Redis lock for money? | No, unless fenced at the resource and you accept the failure model. |

## Verification

- Failover test: leader killed -> new leader -> no duplicate effects (fenced).
- Pause test: frozen leader cannot write after lease expiry (epoch check rejects).
- Partition test: minority makes no progress; majority continues.
- Linearizable read after write when required.
- Watches reconcile missed events.
- No application data stored in the consensus layer.
- Clock-skew assumptions documented.

## Common Mistakes

- **Lock without fencing** - the classic split-brain corruption.
- **Assuming the lease cannot expire while you work** (GC pauses, VM migration).
- **Using wall clocks for lease safety without bounded drift**.
- **2-node "high availability" cluster**.
- **Even-numbered clusters** believing they add tolerance.
- **Cross-region quorum without latency analysis**.
- **etcd as a general-purpose database** (size limits, hot keys, cost).
- **Follower reads treated as fresh**.
- **Not re-resolving the leader after failover** - clients pinned to an old leader.
- **Leader performing unfenced external side effects** (sending emails, charging cards).
- **Ignoring watch disconnects** - stale config forever.
- **Testing only "cluster recovers"**, not "no corruption".

## Security Considerations

- An unauthenticated etcd/ZooKeeper is a cluster takeover - enforce mTLS and client auth.
- Least privilege per namespace/key prefix; the lock namespace may be as sensitive as the data.
- Secrets stored in the consensus store require encryption at rest and tight access (etcd supports encryption providers).
- Leases can be hijacked by anyone who can write to the key - authenticate identities.
- Do not log tokens or full config values from the store.
- Backup and protect the consensus snapshot: it contains cluster credentials and configuration.
- A compromised leader can corrupt metadata - audit changes and keep snapshots.

## Deliverables

- Justification for consensus (or a simpler alternative).
- Cluster topology and sizing.
- Leader/lease protocol with fencing.
- Read path (linearizable vs stale) per use case.
- Failure-injection test results (kill, pause, partition, clock).
- Monitoring and alerting.

## Completion Criteria

- [ ] Consensus justified; simpler alternatives considered.
- [ ] Odd cluster across failure domains; quorum math documented.
- [ ] Lease protocol with TTL, renewal, epoch/fencing at every resource.
- [ ] Reads classified (linearizable vs stale).
- [ ] Leader-change handling in clients (re-resolve, idempotent retry).
- [ ] Kill/pause/partition/clock tests demonstrate no split-brain corruption.
- [ ] Only small critical metadata stored.
- [ ] Authn/authz/encryption for the consensus store.
- [ ] Metrics and alerts for elections and quorum loss.
