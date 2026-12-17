---
name: kubernetes-production
description: Run workloads reliably on Kubernetes - probes, resources, autoscaling, PDBs, rollout, networking, RBAC, and triage.
license: MIT
metadata:
  halx:
    category: cloud-infrastructure
    version: 0.1.0
    maturity: reviewed
    tags: [kubernetes, production, deployments, probes, autoscaling, pdb, rbac, network-policy, operations]
    last_reviewed: "2026-12-16"
    references:
      - https://kubernetes.io/docs/concepts/
      - https://kubernetes.io/docs/tasks/run-application/configure-pdb/
      - https://kubernetes.io/docs/concepts/security/pod-security-standards/
---

# Kubernetes Production

## Mission and Scope

Run workloads on Kubernetes with correct resource requests, meaningful probes, safe rollouts, disruption budgets, autoscaling that works, network and RBAC isolation, observability, and a triage method for the standard failure states.

## When to Use

Use when:

- Deploying a service to Kubernetes or reviewing manifests.
- Debugging CrashLoopBackOff, OOMKilled, Pending, image pull errors, or flapping.
- Setting up autoscaling, PDBs, or multi-zone spread.
- Designing namespaces, RBAC, and network policies for multi-tenant clusters.

When not to use:

- A single VM would do - Kubernetes is an operations multiplier, not a default.
- Local development clusters (kind/minikube) beyond basics.
- Image building/runtime security (container-security) - complementary.

## Required Inputs

- Cluster version, node pools, zones, CNI, ingress controller, storage classes.
- Service SLOs and expected traffic shape.
- Team boundaries and namespace ownership.
- Managed vs self-managed control plane.
- Security/compliance requirements.

## Workflow

### 1. Model the workload

| Workload | Use |
| --- | --- |
| Deployment | Stateless services |
| StatefulSet | Identity/stable storage (databases, brokers - only with operators and experience) |
| DaemonSet | Node agents |
| Job / CronJob | Batch and scheduled tasks |
| Argo Rollouts / Flagger | Canary/blue-green (with GitOps) |

```yaml
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    rollingUpdate: { maxUnavailable: 0, maxSurge: 1 }
  template:
    spec:
      terminationGracePeriodSeconds: 30
      topologySpreadConstraints:
        - maxSkew: 1
          topologyKey: topology.kubernetes.io/zone
          whenUnsatisfiable: ScheduleAnyway
          labelSelector: { matchLabels: { app: api } }
```

Rules: `maxUnavailable: 0` for zero-downtime; replicas >= 3 across zones for HA; set `terminationGracePeriodSeconds` greater than the shutdown deadline.

### 2. Resources and QoS

```yaml
resources:
  requests: { cpu: 100m, memory: 128Mi }   # scheduling + HPA basis
  limits:   { memory: 256Mi }              # OOM protection
```

- Memory limit too low: OOMKilled. Set from measured working set + headroom.
- CPU limit causes throttling (CFS quota); many teams set requests only. Decide deliberately and measure.
- QoS classes: Guaranteed (requests = limits) > Burstable > BestEffort. Critical services should not be BestEffort.
- Use LimitRange and ResourceQuota per namespace so nothing is deployed unbounded.

### 3. Probes with correct semantics

```yaml
startupProbe:   { httpGet: { path: /healthz, port: 8080 }, failureThreshold: 30, periodSeconds: 2 }
readinessProbe: { httpGet: { path: /readyz,  port: 8080 }, periodSeconds: 5, failureThreshold: 2 }
livenessProbe:  { httpGet: { path: /healthz, port: 8080 }, periodSeconds: 10, failureThreshold: 3 }
```

- Liveness: is the process wedged? Never check dependencies - a DB outage must not restart every pod.
- Readiness: can this pod serve traffic now? May check critical dependencies, remove from endpoints when not ready.
- Startup: for slow boots, protects liveness during initialization.
- Failure thresholds must exceed normal latency variance, or you create restart loops.
- `preStop` sleep + graceful shutdown to let endpoints drain:

  ```yaml
  lifecycle:
    preStop:
      exec: { command: ["sh", "-c", "sleep 5"] }
  ```

### 4. Config and secrets

- ConfigMap for non-sensitive config; Secret for sensitive (encrypted at rest, external secret operator preferred).
- Immutable ConfigMaps/Secrets + a checksum annotation on the pod template to trigger rollout on change.
- Mount secret files rather than env where feasible; never print env in logs.
- Validate config at startup (fail fast).

### 5. Networking

- Service (ClusterIP) + Ingress/Gateway API at the edge; headless for StatefulSets.
- NetworkPolicy default-deny per namespace, allow explicit ingress/egress (including DNS):

  ```yaml
  apiVersion: networking.k8s.io/v1
  kind: NetworkPolicy
  metadata: { name: default-deny, namespace: api }
  spec:
    podSelector: {}
    policyTypes: [Ingress, Egress]
  ```

- Know the CNI: policies are enforced only if the CNI supports them.
- TLS at ingress; mTLS/service mesh only if justified.
- Avoid `hostNetwork`, `hostPath` unless required and reviewed.

### 6. Availability and disruption

- PodDisruptionBudgets for every multi-replica service:

  ```yaml
  apiVersion: policy/v1
  kind: PodDisruptionBudget
  metadata: { name: api }
  spec:
    minAvailable: 2
    selector: { matchLabels: { app: api } }
  ```

- PriorityClass for critical services; topology spread across zones; anti-affinity where appropriate.
- Node drains must respect PDBs - test `kubectl drain --dry-run=server`.
- Cluster autoscaling (Karpenter/CA) with requests set correctly, or pods stay Pending.

### 7. Autoscaling

- HPA on CPU/memory or custom metrics (RPS, queue depth) with sensible `behavior` (stabilization windows) to avoid flapping.
- Requires requests set and metrics-server/custom metrics adapter installed.
- VPA in recommendation mode first; auto mode conflicts with HPA on the same resource.
- Cluster autoscaler reacts to Pending pods - verify scale-down does not kill in-flight work.

### 8. Rollout and rollback

```bash
kubectl rollout status deploy/api --timeout=120s
kubectl rollout undo deploy/api
```

Prefer GitOps for the source of truth (see `gitops-and-cicd`): rollback = revert the commit. Check `kubectl rollout history`, `--to-revision`.

### 9. Namespaces, RBAC, multi-tenancy

- One namespace per team/environment; labels for ownership and PSA (`pod-security.kubernetes.io/enforce: restricted`).
- ServiceAccounts per workload; RBAC grants specific verbs/resources, no `cluster-admin` for apps.
- `automountServiceAccountToken: false` unless the app needs the API.
- ResourceQuota + LimitRange per namespace.
- Admission policy (Kyverno/OPA) for required labels, limits, signed images.

### 10. Observability and triage

Install: metrics-server, kube-state-metrics, node-exporter, log aggregation, tracing, and alerting on desired vs ready replicas, restart rate, Pending pods, and node pressure.

| Symptom | First commands | Common cause |
| --- | --- | --- |
| CrashLoopBackOff | `kubectl logs pod --previous`, `kubectl describe pod` | App error, bad config, missing secret, failing liveness |
| OOMKilled | `kubectl describe pod` (Last State), `kubectl top pod` | Memory limit too low or leak |
| Pending | `kubectl describe pod` (Events) | Insufficient resources, taints, unbound PVC, unschedulable |
| ImagePullBackOff | `kubectl describe pod` | Wrong tag/digest, registry auth (imagePullSecret) |
| Readiness failing | `kubectl exec ... curl localhost:port/readyz` | Dependency down, probe path wrong |
| Evictions | `kubectl get events`, node pressure | Memory pressure, no requests/limits |
| Service 503 | endpoints, readiness, selector | Label mismatch, no ready endpoints |

## Decision Guide

| Question | Rule |
| --- | --- |
| Kubernetes at all? | Multiple services, teams, HA needs, or an existing platform team. Otherwise a VM/PaaS may be better. |
| CPU limits? | Start with requests only for latency-sensitive services; measure throttling. |
| HPA or VPA? | HPA for horizontal scale, VPA recommendations for sizing; avoid both on the same metric. |
| Database on K8s? | Only with a mature operator, backups verified, and a team that can run it. Otherwise managed. |
| Ingress or Gateway API? | Gateway API for new work where supported; Ingress for compatibility. |
| Multi-tenant cluster? | Namespaces + quotas + network policy + PSA + RBAC; stronger isolation for hostile tenants. |

## Verification

- Rollout with zero failed requests under load (probe + preStop + graceful shutdown correct).
- Probes tested (kill dependency -> not ready but not restarted).
- PDB respected during node drain.
- HPA scales under load and stabilizes.
- Pods spread across zones.
- NetworkPolicy blocks unexpected traffic (test from another namespace).
- RBAC: `kubectl auth can-i --list` for the workload SA is minimal.
- OOMKilled absent under soak; resource usage vs requests reviewed.
- Cost reviewed (requests vs actual usage).

## Common Mistakes

- No resource requests (BestEffort, noisy neighbor, HPA cannot work).
- Liveness probe checking the database -> cascading restarts.
- Readiness missing -> traffic to starting pods.
- `latest` image tags / mutable tags.
- Memory limits far below the working set -> OOM loops.
- No PDB, no topology spread -> single-zone outage.
- Secrets in plain YAML committed to git.
- Cluster-admin for apps; default SA token mounted.
- No NetworkPolicy.
- Rolling update `maxUnavailable` default taking the service down.
- HPA without requests / with flapping.
- Non-graceful shutdown: dropped in-flight requests.
- `kubectl edit` in production with no record.
- Ignoring node pressure and evictions.
- Resource quotas absent - one team exhausts the cluster.

## Security Considerations

Apply the container-security skill: restricted Pod Security, non-root, read-only FS, dropped capabilities, digest-pinned signed images. On top of that: least-privilege RBAC and service accounts, network policies, encrypted secrets at rest plus an external secret store, admission policies enforcing standards, audited API access, and separate clusters/namespaces by trust level. The control plane is production - protect kubeconfigs and cloud identities that can assume cluster-admin.

## Deliverables

- Manifests (Helm/Kustomize) with requests/limits, probes, PDB, spread, security context.
- Namespace/RBAC/quota/network policy design.
- HPA/VPA and cluster autoscaling configuration.
- Rollout/rollback procedure (GitOps).
- Observability and triage runbook.
- Cost review.

## Completion Criteria

- [ ] Requests set from measurement; limits deliberate.
- [ ] Liveness/readiness/startup probes semantically correct and tested.
- [ ] Zero-downtime rollout verified under load.
- [ ] PDB, multi-zone spread, priority classes.
- [ ] Autoscaling tested with stabilization.
- [ ] NetworkPolicy default-deny enforced by the CNI.
- [ ] RBAC least privilege; no unnecessary SA tokens.
- [ ] Secrets externalized and encrypted.
- [ ] Observability and failure-state triage documented.
- [ ] Cost reviewed and right-sized.
