---
name: supply-chain-security
description: Trust what you build and ship - dependency review, lockfiles, SBOM, provenance, signing, CI hardening, and compromise response.
license: MIT
metadata:
  halx:
    category: security-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [security, supply-chain, dependencies, sbom, slsa, sigstore, ci-cd, lockfiles]
    last_reviewed: "2026-12-16"
    references:
      - https://slsa.dev/
      - https://openssf.org/
      - https://docs.sigstore.dev/
      - https://cheatsheetseries.owasp.org/cheatsheets/Software_Supply_Chain_Security_Cheat_Sheet.html
---

# Supply-Chain Security

## Mission and Scope

Reduce the risk that a dependency, build system, CI pipeline, or artifact registry is used to inject code into what you ship: know your dependencies, pin and verify them, generate SBOMs and provenance, sign artifacts, verify before deploy, and be able to respond when something upstream is compromised.

## When to Use

Use when:

- Adding a dependency or build tool.
- Setting up or reviewing CI/CD and release artifacts.
- Building container images or binaries that get deployed.
- A dependency advisory or compromise is announced.
- Preparing for enterprise/security review.

When not to use:

- Application-level input security (use web-application-security).
- Runtime container hardening (container-and-docker-security) - complementary.

## Required Inputs

- Dependency manifests and lockfiles for every ecosystem.
- Build and release pipeline (CI, artifact registry, deployment).
- Registry trust and private scopes.
- SBOM/provenance tooling availability.
- Incident process for compromised components.

## Threat Model

| Threat | Example | Control |
| --- | --- | --- |
| Typosquatting | `lodahs` instead of `lodash` | Review before adding, registry allowlists |
| Dependency confusion | Internal package name pulled from public registry | Private scopes, registry pinning, lockfile review |
| Compromised maintainer/account | Popular package publishes malware | Pin + lockfile + update review + provenance |
| Malicious install scripts | `postinstall` exfiltrates env | Install with scripts disabled; allowlist where needed |
| Transitive surprise | New transitive dep appears in lockfile diff | Lockfile diff review in PR |
| Build system compromise | CI or build tool tampered | Hermetic builds, pinned actions, least-privilege tokens, provenance |
| Artifact substitution | Registry tag overwritten | Digest pinning, signatures, immutable tags |
| Leaked CI secrets | Fork PR or logs | Scoped short-lived OIDC tokens, no secrets on PRs, masking |
| Update channel poisoning | Auto-update downloads unsigned | Signature verification before deploy |

## Workflow

### 1. Inventory

Generate a dependency list and SBOM per build (`syft`, `cyclonedx-gomod`, `npm sbom`, `cyclonedx-py`). Know direct and transitive dependencies and their licenses.

### 2. Minimize and justify

- Standard library first; every dependency is maintenance, attack surface, and legal review.
- Prefer well-maintained, widely reviewed, minimal-permission libraries.
- Record why a dependency exists (PR description) - "it was convenient" ages badly.

### 3. Add dependencies deliberately

Before adding:

- Check the package name exactly (typosquatting), publisher, repository, download source.
- Check maintenance (recent releases, issue responsiveness), license, and transitive weight.
- Check install hooks and native binaries.
- Check advisory history.

After adding: commit the lockfile, review the diff (a new transitive tree is visible there), and run the audit tooling.

### 4. Pin and lock

- Commit lockfiles (`go.sum`, `package-lock.json`/`pnpm-lock.yaml`, `poetry.lock`/`uv.lock`, `Gemfile.lock`).
- CI installs from the lockfile (`npm ci`, `go mod download` with `GOFLAGS=-mod=readonly`, `pip install --require-hashes` where possible).
- Container base images by digest, not `latest`.
- GitHub Actions by commit SHA (with a comment for the version).
- Disable install scripts where possible (`npm ci --ignore-scripts`; Go has no install scripts; pip prefer wheels/`--only-binary`).

### 5. Scan and triage

```bash
go vet ./... && govulncheck ./...
npm audit --omit=dev
pip-audit -r requirements.txt
trivy fs --scanners vuln,secret,misconfig .
grype sbom:./sbom.json
osv-scanner --lockfile=...
```

Triage by: reachability (is the vulnerable function used?), severity (CVSS but also exploitability in your context), and exposure (internet-facing? privileged?). Decide: patch, mitigate, accept (with owner and date), or upgrade. An unbounded "npm audit fix" is not triage.

### 6. Automate updates

Renovate/Dependabot with: grouped minor updates, tests required, lockfile committed, security updates prioritized. Review major upgrades manually. Keep a patch SLA for critical advisories (e.g. 7 days).

### 7. Harden the build

- CI workflows: least privilege (`permissions: contents: read`), no secrets in fork PRs, pinned actions, `persist-credentials: false`.
- Hermetic/reproducible builds where feasible; build once, promote the same artifact digest through environments.
- OIDC to cloud instead of static credentials.
- Release from protected branches/tags with required review.
- Separate build and deploy permissions.

### 8. Generate provenance and sign

- SLSA provenance (build platform, source commit, builder identity) attached to artifacts.
- Sign artifacts and images (Sigstore/cosign keyless or KMS-backed).
- Verify signatures and provenance in the deployment pipeline (admission controllers like Kyverno policy for images).
- Consumers can verify: document how.

```bash
cosign sign --yes ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST
cosign verify ghcr.io/org/app@sha256:REPLACE_WITH_DIGEST \
  --certificate-identity-regexp 'https://github.com/org/repo/.github/workflows/release.yml@refs/tags/v' \
  --certificate-oidc-issuer https://token.actions.githubusercontent.com
```

### 9. Respond to a compromise

```text
1. Identify affected versions and whether you use them (SBOM + lockfiles).
2. Remove/pin to a safe version, rebuild from a clean environment.
3. Rotate every secret the compromised code could have touched (CI tokens, cloud creds, npm/pypi tokens).
4. Check outbound network logs and artifact registries for tampering.
5. Notify per policy; publish a patched release.
6. Postmortem: which control failed, and how is it prevented?
```

## Decision Guide

| Question | Rule |
| --- | --- |
| Add a dependency? | Only if the standard library/framework does not cover it and the dependency is justified and maintained. |
| Auto-merge updates? | Patch/minor with tests for non-critical deps; never major or security-sensitive without review. |
| Vendor dependencies? | For reproducibility/availability when the upstream is at risk; accept patch burden. |
| Sign or just checksum? | Sign (keyless) where infrastructure supports; checksums minimum. |
| SBOM format? | CycloneDX or SPDX - pick one and keep it per release artifact. |
| Private packages? | Scoped names + registry config + lockfile verification. |
| Scanner finding? | Reachability + exposure first; patch/accept with owner. |

## Verification

- Lockfiles committed and CI enforces them.
- SBOM generated per release and stored with the artifact.
- Provenance and signature verified at deploy (test a tampered image is rejected).
- No install scripts run in CI (or an explicit allowlist documented).
- Actions pinned by SHA; CI permissions minimal.
- Vulnerability scanning in CI with a triage policy.
- Dependency review happens on PRs (lockfile diff visible).
- Secrets rotated after any suspected compromise.
- Reproducible/consistent build from the same commit.

## Common Mistakes

- **`latest` everywhere** - unreproducible and silently changing.
- **No lockfile** or `npm install` in CI instead of `npm ci`.
- **Blind `npm audit fix`** that breaks or upgrades unsafely.
- **Adding dependencies without review** - typosquats and bloat.
- **Ignoring transitive diff** in the lockfile.
- **Unpinned GitHub Actions** (`@main`).
- **CI with write-all permissions or secrets on pull_request from forks.**
- **Unsigned artifacts, mutable tags.**
- **No SBOM** - cannot answer "are we affected?" in a compromise.
- **Trusting the registry tag** in deployment.
- **Scanners as theater** - findings never triaged.
- **Not rotating secrets after a supply-chain scare.**

## Security Considerations

The build pipeline is production: whoever can change it can ship anything. Treat CI tokens as production credentials, enforce review on workflow changes, and verify what you deploy rather than trusting what you built. Keep a written compromise runbook with secret-rotation contacts. Verify third-party actions' sources before pinning them.

## Deliverables

- Dependency inventory + SBOM per release.
- Lockfiles enforced in CI.
- Pinning policy (images by digest, actions by SHA).
- Vulnerability scanning and triage process.
- Automated update policy with SLA.
- Hardened CI with minimal permissions.
- Signed artifacts with verifiable provenance.
- Compromise-response runbook.

## Completion Criteria

- [ ] Lockfiles committed and enforced.
- [ ] SBOM generated and stored per release.
- [ ] Dependencies reviewed on addition; unnecessary ones removed.
- [ ] Install scripts disabled or allowlisted.
- [ ] Scanning in CI with documented triage.
- [ ] Update automation with tests and SLA.
- [ ] CI least-privilege, actions pinned, no fork-PR secrets.
- [ ] Artifacts signed; verification enforced before deploy.
- [ ] Base images pinned by digest and rebuilt for patches.
- [ ] Compromise response runbook tested.
