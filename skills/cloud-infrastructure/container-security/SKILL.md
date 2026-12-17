---
name: container-security
description: Build and run containers safely - minimal non-root images, no secrets in layers, dropped capabilities, scanning, and signing.
license: MIT
metadata:
  halx:
    category: cloud-infrastructure
    version: 0.1.0
    maturity: reviewed
    tags: [containers, docker, kubernetes, security, images, non-root, capabilities, supply-chain]
    last_reviewed: "2026-12-16"
    references:
      - https://docs.docker.com/build/building/best-practices/
      - https://kubernetes.io/docs/concepts/security/pod-security-standards/
      - https://cheatsheetseries.owasp.org/cheatsheets/Docker_Security_Cheat_Sheet.html
---

# Container Security

## Mission and Scope

Build container images that contain only what the workload needs, run them with the least privilege the platform allows, and manage their lifecycle (scan, sign, pin, rebuild). Covers Docker/BuildKit image construction and container runtime hardening, with Kubernetes specifics where relevant.

## When to Use

Use when:

- Writing or reviewing a Dockerfile.
- Deploying a service to Kubernetes or any container runtime.
- A scanner reports image CVEs or misconfigurations.
- Setting up image signing/provenance.
- Debugging permission or signal-handling issues in containers.

When not to use:

- VM/bare-metal hardening (different discipline).
- Application-level security (web-application-security).
- Dependency sourcing (supply-chain-security) - complementary.

## Required Inputs

- Runtime platform (Docker, containerd, Kubernetes) and version.
- Workload needs: ports, filesystem writes, user, capabilities, environment.
- Base image policy (approved registries, distroless allowed?).
- Registry and signing infrastructure.
- Compliance constraints (image retention, scanning gates).

## Workflow

### 1. Build a minimal image

```dockerfile
# syntax=docker/dockerfile:1
FROM golang:1.26-alpine@sha256:REPLACE_WITH_DIGEST AS build
WORKDIR /src
COPY go.mod go.sum ./
RUN --mount=type=cache,target=/go/pkg/mod go mod download
COPY . .
RUN --mount=type=cache,target=/go/pkg/mod \
    CGO_ENABLED=0 go build -trimpath -ldflags="-s -w" -o /out/app ./cmd/app

FROM gcr.io/distroless/static-debian12:nonroot@sha256:REPLACE_WITH_DIGEST
COPY --from=build /out/app /app
USER nonroot:nonroot
EXPOSE 8080
ENTRYPOINT ["/app"]
```

Rules:

- Multi-stage: build tools never reach the runtime image.
- Pin base images by digest; use minimal bases (distroless, alpine, scratch for static binaries).
- Copy only the artifact - not `.git`, tests, credentials.
- `.dockerignore` excludes `.env`, `.git`, `node_modules`, dumps.
- Never `ENV SECRET=...` or `ARG SECRET` (args persist in history); use BuildKit secret mounts:

  ```dockerfile
  RUN --mount=type=secret,id=npmrc,target=/root/.npmrc npm ci
  # docker build --secret id=npmrc,src=$HOME/.npmrc .
  ```

- No `apt-get upgrade` in the image; rebuild on a schedule to get patches.
- Label OCI metadata (source, version, revision).
- One process per container where practical; the app must handle SIGTERM (PID 1 problem: use `exec` form, and a tini/dumb-init if the app does not reap children).

### 2. Run with least privilege

Docker:

```bash
docker run --rm \
  --user 65532:65532 \
  --read-only --tmpfs /tmp \
  --cap-drop ALL \
  --security-opt no-new-privileges \
  --pids-limit 256 --memory 512m --cpus 1 \
  --network app-net \
  ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST
```

Never: `--privileged`, mounting `/var/run/docker.sock`, `--pid=host`, `--network=host` for workloads that do not need it.

Kubernetes (Pod Security Standards "restricted"-compatible):

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: api
spec:
  securityContext:
    runAsNonRoot: true
    runAsUser: 65532
    seccompProfile:
      type: RuntimeDefault
  containers:
    - name: api
      image: ghcr.io/org/app@sha256:0000000000000000000000000000000000000000000000000000000000000000
      securityContext:
        allowPrivilegeEscalation: false
        readOnlyRootFilesystem: true
        capabilities:
          drop: ["ALL"]
      resources:
        requests: { cpu: "100m", memory: "128Mi" }
        limits: { cpu: "500m", memory: "256Mi" }
```

Also: NetworkPolicy default-deny, no service account tokens unless needed (`automountServiceAccountToken: false`), RBAC least privilege, secrets via mounted files or external secret stores.

### 3. Handle signals and shutdown

- Use exec-form `ENTRYPOINT` so the app is PID 1 and receives SIGTERM.
- Handle SIGTERM: stop accepting, drain, exit within `terminationGracePeriodSeconds`.
- If the app spawns children, reap them (init process or tini).
- Set `terminationGracePeriodSeconds` > your shutdown deadline.

### 4. Scan and manage lifecycle

```bash
trivy image --severity HIGH,CRITICAL ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST
grype ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST
syft ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST -o cyclonedx-json > sbom.json
cosign sign --yes ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST
cosign verify ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST --certificate-identity-regexp ... --certificate-oidc-issuer ...
```

- Policy: block critical CVEs with a fix available; time-bound exceptions with owners.
- Rebuild regularly (weekly or on base-image updates) - an unchanged image accumulates CVEs.
- Pin by digest in manifests; verify signatures at admission (Kyverno/Connaisseur).
- Registry: private, authenticated, immutable tags, retention policy, audit.

### 5. Verify

- `docker history` / layer inspection shows no secrets or build junk.
- Image runs as non-root (`docker run --rm image id`), read-only filesystem works.
- Scanner clean or triaged; signature verifies.
- SIGTERM drains and exits 0 within the grace period.
- Capabilities empty; seccomp enabled.
- No host mounts beyond needed volumes.

## Decision Guide

| Question | Rule |
| --- | --- |
| Base image? | Distroless/scratch if possible; otherwise minimal and patched. Pin digest. |
| `latest` tag? | Never in deployment. Digest in manifests; semantic tag for humans. |
| Shell in production? | No - use ephemeral debug containers instead. |
| Root required? | Justify explicitly; prefer non-root with a high UID. |
| Read-only FS? | Default yes; mount writable tmpfs for what is needed. |
| Capabilities? | Drop all, add only the specific one needed (e.g. `NET_BIND_SERVICE` for port 80). |
| Secrets? | External secret store / mounted files; never image layers or env dumps. |
| Debug a crash? | Ephemeral debug container or an image variant, not a shell baked into prod. |

## Verification

- Non-root, read-only, no capabilities, seccomp default (inspect the running container).
- Image scanned and signed; verification enforced at deploy.
- SBOM stored with the digest.
- Graceful shutdown tested (SIGTERM under load).
- Network policy denies by default.
- Base image digest pinned and rebuild cadence scheduled.
- No secrets in history (scan layers).

## Common Mistakes

- **`FROM latest`** and unpinned bases.
- **Running as root** (the default for many images).
- **Secrets in `ENV`/`ARG`/COPY** - baked into layers forever.
- **Fat images** with build tools, shells, and package caches.
- **`--privileged`** or the Docker socket mounted "to make it work".
- **No resource limits** - one container starves the node.
- **No SIGTERM handling** - hard kill after grace period, in-flight requests dropped.
- **Copied `.git`/`.env`** into the image.
- **Unbounded tags overwritten** - no reproducibility.
- **Scanner findings ignored** forever.
- **Rebuilding never** - base image CVEs.
- **Dev server in production** (`npm run dev`, debug mode).
- **Healthcheck hitting dependencies** for liveness.

## Security Considerations

Containers share the host kernel: isolation depends on namespaces, cgroups, seccomp, capabilities, and user namespaces. A root container with default capabilities and the Docker socket is effectively host root. Treat images as artifacts to verify (signature, provenance, digest), treat the runtime as hostile-capable, and keep the kernel and runtime patched. Secrets must never enter layers; assume any image you pull may be compromised and verify before running.

## Deliverables

- Minimal Dockerfile with pinned digests and non-root user.
- Runtime security context (Docker/Kubernetes).
- Resource limits and network policy.
- Scan/sign/SBOM pipeline with policy.
- Graceful shutdown implementation.
- Rebuild cadence and exception process.

## Completion Criteria

- [ ] Base images pinned by digest, minimal.
- [ ] Multi-stage build; no build tools or secrets in the final image.
- [ ] Runs as non-root with read-only FS and dropped capabilities.
- [ ] No privileged mode, host namespaces, or socket mounts.
- [ ] Resource limits set; network policy default-deny.
- [ ] SIGTERM handled and tested.
- [ ] Image scanned (policy enforced), signed, SBOM stored.
- [ ] Digest-pinned deployment with signature verification.
- [ ] Rebuild schedule for patches; exceptions time-boxed.
