---
name: service-decommissioning
description: Retire a service safely - find every consumer, migrate or redirect, honor retention and contracts, revoke credentials, remove infra, and prevent DNS takeover.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, decommissioning, deprecation, data-retention, dns, cleanup, cost]
    last_reviewed: "2026-12-16"
    references:
      - https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Status/410
      - https://owasp.org/www-community/attacks/Subdomain_takeover
---

# Service Decommissioning Playbook

## Purpose

Retire a service without breaking hidden consumers, violating data-retention or contractual obligations, or leaving security liabilities (dangling DNS, live credentials, orphaned data, forgotten vendor contracts).

## When to Use

Use when:

- A service is replaced or no longer needed.
- A migration is complete and the old path must die.
- Offboarding a tenant/product/region.
- Cleaning up an abandoned internal tool.

When not to use:

- Temporary shutdown for maintenance (use a maintenance plan).
- Deleting one feature (still useful, but the consumer-finding part applies).
- During an incident (contain vs decommission are different).

## Roles

| Role | Responsibility |
| --- | --- |
| Service owner | Owns the plan and execution |
| Product owner | Communicates customer impact and approves retirement |
| Data owner / counsel | Retention, deletion, legal holds, contracts |
| Security | Credential revocation, DNS, exposure |
| Support | Customer migration and questions |
| Finance | Vendor cancellation and cost recovery |

## Required Information

```text
- Consumer inventory: who calls it (API logs, gateway metrics, code search across
  the org, dependency graph, support tickets, external customers)
- Data inventory: what it stores, where, retention requirements, legal holds
- Contracts/commitments: customers, vendors, SLAs, notice periods
- DNS, domains, certificates, webhooks registered elsewhere
- Credentials, API keys, service accounts, signing keys
- Infrastructure: IaC modules, databases, buckets, queues, secrets
- Monitoring/alerting that will page nobody or page wrongly
- Cost to keep vs remove
```

Finding consumers is the hard part: a service can be used by a script nobody remembers. Instrument before deleting - enable access logging and wait for a quiet period.

## Procedure

### 1. Decide and record

- Product owner confirms retirement and target date.
- Risks: customers depending on it, data retention, contracts. Record the decision (ADR).

### 2. Deprecation announcement

- Notify consumers with a timeline and migration path (internal wiki, email, changelog, API headers).
- Mark the API deprecated (`Deprecation`, `Sunset` headers), docs banner.
- Provide a replacement and migration guide.
- Set a hard date with a buffer.

### 3. Migrate consumers

- Work through the consumer inventory with owners.
- Provide support and track migration status.
- For unknown consumers: add per-consumer logging, wait, then contact.

### 4. Stop new work, keep read-only

- Freeze feature work.
- Serve read-only (or return `410 Gone` for retired endpoints) while data is exported.
- Keep a window for late migration.

### 5. Export data

- Per retention policy and customer contracts: export in a documented format.
- Verify exports (row counts, checksums, sample restore).
- Deliver to owners with secure transfer and expiry.

### 6. Delete data

- Confirm no legal hold or retention obligation (counsel/data owner).
- Delete across every copy: primary, replicas, caches, search, warehouse, backups per policy (`data-deletion-and-retention`).
- Record what was deleted, where, by whom, and verification evidence.

### 7. Revoke access and remove infrastructure

- Revoke API keys, service accounts, OAuth apps, signing keys, webhook secrets, database users.
- Remove from secret managers; rotate any shared secrets.
- Remove IaC resources (or mark the module deprecated then delete), delete databases/buckets/queues after data deletion, delete container images.
- Cancel vendor subscriptions and check the next invoice.
- Update documentation, catalogues, and the service registry.

### 8. Remove DNS carefully (subdomain takeover)

Dangling DNS records are a classic vulnerability: an attacker claims the cloud resource and serves content on your domain.

Order: remove the service -> remove DNS record -> verify no record points to a released resource. If a DNS name must stay, point it to a controlled, owned resource. Check all records (A, AAAA, CNAME, TXT, MX) and certificates.

### 9. Final verification

- No traffic to the service for a sustained window (after announcement).
- No DNS records pointing at released resources.
- No credentials valid (test one? better: list all and confirm revoked).
- Data deletion verified.
- Cost gone from the next billing period.
- Monitoring removed or repointed (no orphan pages).
- Docs removed/archived with a note about the replacement.

### 10. Archive knowledge

- Keep the final documentation, ADR, data disposition record, and lessons.
- Postmortem-style note: why it was retired, what would have been reused.

## Decision Points

| Decision | Rule |
| --- | --- |
| Retire or keep? | If nobody uses it and it costs money or risk - retire. |
| How long read-only? | Long enough for late consumers; documented. |
| Delete or archive data? | Per retention/legal; archive cold if a future legal need exists. |
| Hard cutover or gradual? | Gradual with `410` after the window. |
| Keep DNS? | Only pointing to a controlled resource. |
| Notify customers? | Per contract and impact; product/counsel decide. |
| Vendor contract? | Check notice period early - it can be the longest lead time. |

## Safety Considerations

- Never delete data before retention review and verified exports.
- Keep read-only service until consumers migrate - abrupt shutdown hides the problem.
- Do not remove DNS before the service is fully down, but never leave it dangling after.
- Coordinate the date; avoid Friday/holiday cutovers.
- Keep the IaC state consistent - deleting resources by hand makes future plans dangerous.
- Backups may restore deleted data accidentally: document the backup expiry.

## Escalation

Escalate to counsel for data retention/contracts, to the security team for exposed credentials or DNS, to product for customer communication, and to finance for vendor commitments.

## Deliverables

- Decommissioning plan with date, consumers, data disposition.
- Deprecation announcement and migration guide.
- Consumer migration tracking.
- Data export and deletion record.
- Credential and infrastructure removal evidence.
- DNS cleanup evidence.
- Cost confirmation.
- Archived documentation.

## Completion Criteria

- [ ] Consumers inventoried and migrated (or served `410` after notice).
- [ ] Announcement and timeline communicated.
- [ ] Data exported and verified per policy.
- [ ] Data deleted or archived per retention/counsel decision, with evidence.
- [ ] Credentials, keys, and vendor contracts revoked/cancelled.
- [ ] Infrastructure and images removed; IaC state consistent.
- [ ] DNS records removed or repointed safely; no dangling targets.
- [ ] Monitoring/documentation cleaned up.
- [ ] Cost confirmed gone.
- [ ] Decommission record archived.

## Failure Modes and Anti-Patterns

- **Hidden consumers** discovered after deletion (scripts, partners, cron jobs).
- **Data deleted before export or retention review.**
- **Credentials left valid** after shutdown.
- **Dangling DNS** -> subdomain takeover.
- **Vendor contract auto-renewed** because nobody checked the notice period.
- **IaC state drift** after manual deletion.
- **Orphaned alerts** paging the on-call for a dead service.
- **Cost lingering** from snapshots, IPs, load balancers, log storage.
- **Docs still advertising the retired service.**
- **Abrupt shutdown** with no `410`/grace period.
- **Backups restored later**, resurrecting deleted data.

## Security Considerations

Decommissioning is a security opportunity: every leftover credential, DNS record, OAuth grant, and data copy is an attack surface. Revoke broadly (assume secrets were copied), remove DNS safely, delete data per policy, and audit for anything still reachable. Record evidence for compliance (deletion, revocation, contract termination). Coordinate with the security team before announcing anything that reveals a weakness.
