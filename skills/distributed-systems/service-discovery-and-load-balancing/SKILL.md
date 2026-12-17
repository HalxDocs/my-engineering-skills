---
name: service-discovery-and-load-balancing
description: Route traffic to healthy instances - DNS, registries, client/server-side balancing, health semantics, zone awareness, and mesh trade-offs.
license: MIT
metadata:
  halx:
    category: distributed-systems
    version: 0.1.0
    maturity: reviewed
    tags: [distributed-systems, service-discovery, load-balancing, dns, kubernetes, service-mesh, health-checks]
    last_reviewed: "2026-12-17"
    references:
      - https://kubernetes.io/docs/concepts/services-networking/
      - https://grpc.io/blog/grpc-load-balancing/
      - https://sre.google/sre-book/load-balancing-frontend/
---

# Service Discovery and Load Balancing

## Mission and Scope

Let callers find instances, know which are healthy, and spread load without hotspots - across DNS, service registries, client-side balancers, proxies, and service meshes - while understanding where retries and health decisions actually happen.

## When to Use

Use when:

- Designing service-to-service calls, especially gRPC/HTTP2 with long-lived connections.
- Debugging uneven load, connection pinning, or traffic to dead pods.
- Choosing between Kubernetes Service, mesh, client-side LB, or an external load balancer.
- Planning zone or region failover.

When not to use:

- A single-instance service.
- The problem is DNS resolution itself (`linux-systems` covers `dig`).

## Required Inputs

- Protocol and connection model (HTTP/1.1 short-lived, HTTP/2 multiplexed, gRPC, TCP).
- Instance lifecycle (pods churn, autoscaling, deploys).
- Zones/regions and failure domains.
- Health semantics available (liveness, readiness, startup).
- Latency and retry budget.

## Mechanisms

| Mechanism | How | Strengths | Weaknesses |
| --- | --- | --- | --- |
| DNS A/SRV records | Multiple A records, resolver caches | Every client supports | TTL caching, stale after failover, no health awareness |
| Kubernetes Service (ClusterIP) | kube-proxy rules | Simple | Per-connection balancing; long-lived HTTP/2 pins to one pod |
| Headless Service | DNS returns pod IPs | Client-side balancing possible | Client must handle discovery |
| Client-side LB (gRPC round_robin/p2c) | Client resolves and picks | Per-request balancing | Library support, complexity |
| Proxy/LB (Envoy, nginx, ELB) | Server-side | Uniform, health checks | Extra hop, config |
| Service mesh | Sidecar/ambient proxy | mTLS, retries, telemetry, policy | Operational complexity, latency, double retries |
| Anycast | Same IP, many locations | Low latency, DDoS spread | Routing control, statefulness issues |

## Algorithms

- Round robin: simple, ignores load.
- Least requests / least connections: adapts to slow instances.
- Power of two choices (P2C): sample two, pick the less loaded - strong default for client-side.
- Consistent hashing: affinity for caches/sessions; rebalancing cost.
- Weighted: canary, heterogeneous capacity.
- Zone-aware: prefer local zone, fail over to others (bounded).

## Workflow

### 1. Decide where balancing happens

```text
Per connection (kube-proxy/ELB) vs per request (Envoy/grpc client-side).
HTTP/2 and gRPC keep connections open: per-connection balancing pins a client
to one backend for the life of the connection. Use client-side LB or a mesh.
```

### 2. Define health semantics

- Liveness: the process is wedged -> restart.
- Readiness: can serve traffic -> remove from endpoints.
- Startup: slow boot.
- Passive health: outlier ejection on 5xx/timeouts at the balancer.
- Connection draining: preStop + termination grace so in-flight requests finish.

### 3. Configure discovery and endpoints

- Kubernetes endpoints follow readiness; verify with `kubectl get endpointslices`.
- External services: registry with TTL/health (Consul, etcd) or DNS with short TTL/health checks at the LB.
- Avoid mixing two discovery sources for the same name.

### 4. Set retry and timeout ownership

Retries at the mesh *and* client *and* app multiply. Pick one owner (usually the caller with semantic knowledge, or the mesh for connection-level failures) and set a budget. Timeouts must shrink as they propagate.

### 5. Zone and region awareness

Prefer local zone, overflow to other zones, and fail over on zone loss. Beware all clients preferring the same "local" zone or retry storms when one zone degrades.

### 6. Observe

Per-endpoint request rate, error rate, latency, active connections; balance skew; endpoint churn; retry counts; DNS resolution latency and TTL. Averages hide a single hot pod - watch max/median.

### 7. Load test failure

Kill one instance, then a zone, under load. Expected: traffic shifts, error rate stays within SLO, latency recovers. Test during a deploy (rolling update) too.

## Decision Guide

| Question | Rule |
| --- | --- |
| HTTP/2 or gRPC internal? | Client-side LB or mesh; plain kube-proxy is not enough.
| Mesh worth it? | When you need uniform mTLS, policy, or observability across many services and have platform capacity; not for a 3-service shop.
| DNS for service discovery? | For external/simple cases with short TTL and health-checked LB; not for fast failover.
| Health check hitting deps? | Readiness yes, liveness no.
| Sticky sessions? | Prefer shared state; if needed, consistent hashing with failover behaviour defined.
| Retries where? | One layer, bounded, idempotent only.
| External LB or in-cluster? | Edge traffic at the cloud LB; internal via service/mesh.

## Verification

- Instance killed under load: no failed user requests beyond SLO, traffic shifts.
- Zone failure: service degrades gracefully or fails over as designed.
- Readiness gates traffic correctly (a starting pod receives no requests).
- Connection draining during deploy: zero dropped requests.
- Retry amplification measured during a dependency outage.
- Load skew: max/median endpoint request rate within reason.
- DNS TTL/failover behaviour tested.
- mTLS identities verified (if mesh).

## Common Mistakes

- Assuming kube-proxy balances per request for gRPC (it does not).
- Health checks that restart healthy pods or keep sending traffic to dead ones.
- No connection draining.
- Double retries (mesh + client + app).
- Stale DNS during failover.
- Client connection pools pinned to one endpoint.
- All traffic to one zone because of a misconfigured topology hint.
- No passive health/outlier detection.
- Long-lived TCP connections without client-side balancing.
- Readiness that depends on a non-critical dependency (removing all pods during a DB blip).

## Security Considerations

The discovery layer is a trust boundary: poisoning the registry or DNS can redirect traffic. Use mTLS or verified tokens for service identity, authenticate registry writes, and treat endpoints as untrusted until authenticated. Mesh sidecars add privileged network components - keep them patched. Health/readiness endpoints can leak internal state - expose minimal detail. Load balancers must not forward client-supplied identity headers (strip `X-Forwarded-*`/auth headers they do not own). Egress and ingress policies still apply.

## Deliverables

- Discovery mechanism per environment.
- Health semantics (liveness/readiness/startup/draining).
- Load-balancing policy and algorithm with rationale.
- Retry/timeout ownership matrix.
- Zone/region failover design.
- Observability and failure tests.

## Completion Criteria

- [ ] Balancing per request where connection reuse demands it.
- [ ] Health semantics correct and independent of critical deps for liveness.
- [ ] Endpoint removal and connection draining verified.
- [ ] One retry owner with a budget.
- [ ] Zone-aware routing with tested failover.
- [ ] Observability per endpoint with skew visibility.
- [ ] Instance/zone failure load-tested.
- [ ] Identity (mTLS/tokens) and header hygiene enforced.
