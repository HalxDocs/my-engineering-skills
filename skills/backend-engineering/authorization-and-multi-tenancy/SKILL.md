---
name: authorization-and-multi-tenancy
description: Enforce what an identity may do - RBAC/ABAC/ReBAC, object-level checks, tenant isolation, and admin access with audit.
license: MIT
metadata:
  halx:
    category: backend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [backend, authorization, multi-tenancy, rbac, abac, rebac, tenant-isolation, idor, audit]
    last_reviewed: "2026-12-16"
    references:
      - https://owasp.org/API-Security/editions/2023/en/0x11-t10/
      - https://research.google/pubs/pub48190/
      - https://openid.net/specs/openid-connect-core-1_0.html
---

# Authorization and Multi-Tenancy

## Mission and Scope

Decide what an authenticated identity may do to a specific resource, enforce it in one auditable place, and keep tenants isolated. Covers permission models (RBAC/ABAC/ReBAC/policy engines), object-level checks, multi-tenant data models, admin/break-glass access, and testing.

Authentication (who you are) is `authentication-and-sessions`. This skill is what happens after.

## When to Use

Use when:

- Adding a resource, endpoint, or tenant to a system.
- Designing roles/permissions or a sharing model.
- Reviewing for IDOR/BOLA or cross-tenant leaks.
- Adding admin/support tooling.
- Choosing between row-level security and application checks.

When not to use:

- Login/session/token mechanics - use the authentication skill.
- Cloud IAM policy design - use cloud security skills.

## Required Inputs

- Identity claims (user, service, tenant memberships, roles).
- Resource hierarchy and ownership relationships.
- Sharing/collaboration requirements.
- Tenant model and data residency.
- Admin/support workflows and audit requirements.

## Permission Models

| Model | Expresses | Use when | Costs |
| --- | --- | --- | --- |
| Ownership / ACL | Per-resource allowlists | Files, docs, small teams | Hard to reason at scale |
| RBAC | Roles -> permissions | Enterprise apps, admin consoles | Role explosion, coarse granularity |
| ABAC | Attributes (department, clearance, resource status) | Context-dependent policy | Policy complexity, attribute freshness |
| ReBAC | Relationships (Zanzibar/OpenFGA) | Sharing graphs (documents, orgs, folders) | Extra service, consistency of tuples |
| Policy engine (OPA, Cedar) | Declarative rules | Central policy, compliance evidence | Latency, operational complexity |

Rules:

- Permissions (abilities) are stable; roles are bundles. Never check a role name in code when you mean a permission.
- Tenant-scoped roles: `admin` in tenant A means nothing in tenant B.
- Model the smallest decision you can test: `can(user, "invoice:read", invoice)`.
- Default deny.

## The One Rule That Matters Most

**Authorize the object, not just the route.**

```text
GET /v1/invoices/{id}  with a valid session
-> MUST check: does this identity have access to THIS invoice?
   (tenant match AND role/permission AND any sharing rule)

IDOR/BOLA is the #1 API security risk: the route is authorized, the object is not.
```

Check the parent chain too: `/tenants/{t}/projects/{p}/items/{i}` must verify `i` belongs to `p` and `p` to `t`, not just that `i` exists.

## Workflow

### 1. Define terminology and the resource model

```text
Tenant -> Workspace -> Project -> Resource
Roles: owner, admin, member, viewer (per workspace)
Permission: resource:action (invoice:read, invoice:approve)
```

Write the access matrix:

```markdown
| Action | viewer | member | admin | owner |
| invoice:read | yes | yes | yes | yes |
| invoice:approve | - | yes | yes | yes |
| member:invite | - | - | yes | yes |
| workspace:delete | - | - | - | yes |
```

### 2. Choose the tenant model

| Model | Isolation | Cost | Use when |
| --- | --- | --- | --- |
| Shared DB, `tenant_id` column + RLS | Logical (must be enforced everywhere) | Lowest | Standard SaaS |
| Schema per tenant | Stronger at DB level | Migrations x tenants | Mid-size, regulated |
| Database/cell per tenant | Strongest, blast-radius isolation | Highest | Enterprise/regulated, huge tenants |
| Cell-based (shard of tenants) | Bounded blast radius | Operational complexity | Large scale |

Whatever the model: **tenant is derived from the authenticated identity, never from a request parameter alone.**

```text
BAD:  GET /invoices?tenant_id=7   (user picks the tenant)
GOOD: identity -> membership -> active tenant (validated) -> query scoped to it
```

### 3. Enforce in layers

```text
Edge/gateway     : authenticated? coarse route permission? rate limit
Service/domain   : object-level decision: can(subject, action, resource)
Data layer       : tenant filter / row-level security as defense in depth
```

- Application check: explicit, testable, gives good errors.
- Database RLS: `SET LOCAL app.tenant_id = ...` + `CREATE POLICY ... USING (tenant_id = current_setting('app.tenant_id')::bigint)`. It catches missing WHERE clauses - but only if every connection sets the context and the app user cannot bypass it (no BYPASSRLS, no table owner in production).

Belt and suspenders: do both for high-risk data.

### 4. Place the decision

- One authorization function/module per service, called by every handler or by a framework hook that cannot be forgotten.
- Decision returns allow/deny with a reason and is logged for denies (without sensitive details).
- Deny responses: `403` when the caller may know the resource exists, `404` otherwise (existence hiding).
- Never authorize in the UI only; never trust client-supplied roles.

### 5. Sharing and delegation (if applicable)

- Invitations with expiring tokens, explicit role, acceptance by the right identity (email verification).
- Revocation is immediate and tested.
- Public links: unguessable tokens, scoped permissions, expiry, revocation, audit, optional password.
- Delegated access (support impersonation): explicit consent or policy, visible banner, full audit, time-boxed.

### 6. Admin and break-glass access

- Separate role, strong MFA, just-in-time elevation with reason and expiry.
- Every action audited (who, what, which tenant, why, when).
- Impersonation must be visible to the target tenant where policy requires and never usable to exfiltrate silently.
- No standing superuser in application code paths.

### 7. Cache decisions carefully

- Cache per (subject, action, resource) with short TTL.
- Invalidate on permission change/revocation - or fail closed until re-evaluated.
- Never cache across tenants or identities.
- A cached allow after revocation is a security bug.

### 8. Test adversarially

The matrix: for each endpoint - anonymous, member of tenant A, member of tenant B, admin A, admin B, disabled user, expired session, shared resource via link. Assert cross-tenant access is denied for reads *and* writes and for nested resources.

Add property tests: "any request with tenant B's identity never touches tenant A's rows" (e.g. assert the SQL always contains a tenant predicate, or run against a database seeded with both tenants).

### 9. Audit

Log authorization-relevant events: grant/revoke, role change, admin access, denied high-risk attempts, sharing changes. Include actor, target, tenant, action, result. Retention per policy.

## Decision Guide

| Question | Rule |
| --- | --- |
| Where to check? | Service layer with a single helper; DB RLS as backup for tenant data. |
| RBAC or ReBAC? | Flat org roles -> RBAC. Hierarchical sharing -> ReBAC. |
| 403 or 404? | 404 if existence itself is sensitive; 403 if the caller is entitled to know. |
| Deny or allow by default? | Deny; explicit grants only. |
| Role in JWT? | Fine as a hint, but re-check server-side for sensitive actions (revocation lag). |
| Per-request policy engine? | Only if policy complexity justifies latency/ops; cache carefully. |
| Tenant from header? | Only after validating membership; never trust it alone. |

## Verification

- Access matrix implemented as tests for every endpoint x role x tenant.
- Cross-tenant read/write/nested-resource tests fail closed.
- IDOR test: resource IDs from another tenant return 404/403, not data.
- RLS enabled (if used) and tested with a connection that forgot the tenant filter.
- Revocation is immediate (role removed -> next request denied).
- Sharing link expiry/revocation tested.
- Admin actions audited; impersonation visible and logged.
- Cached decisions invalidated on change.
- No client-supplied role/tenant trusted (code review + tests).

## Common Mistakes

- **Authorizing the route, not the object** (IDOR).
- **Trusting `tenant_id` from the request body/query/header.**
- **Checking the child but not its parents** in nested routes.
- **UI-only checks.**
- **Role checks instead of permission checks**; hard-coded role names.
- **Global roles across tenants.**
- **RLS enabled but the app connects as table owner/superuser** - bypassed.
- **Cached allow after revocation.**
- **Admin endpoints on the same authorization helper as users** with a "skip" flag.
- **Impersonation without audit.**
- **Permissions in a JWT that lives for hours** with no revocation.
- **Tests only with the happy-path tenant.**
- **403 that reveals the existence of other tenants' resources** when it matters.
- **Missing authorization on WebSocket/background/queue paths.**

## Security Considerations

- Default deny; least privilege; separation of duties for destructive actions.
- Tenant isolation is a correctness and legal property (data residency, confidentiality) - test it like money.
- Mass assignment: bind only known fields; never let a request set `tenant_id` or `role`.
- Insecure direct object references: use unguessable IDs only as defense in depth, not as the control.
- Background jobs, webhooks, and admin tools need the same checks as HTTP handlers.
- Audit logs are security evidence: append-only, access controlled, tamper-evident.
- Avoid leaking existence via timing or error differences.
- Service-to-service calls must carry identity and be authorized - internal network is not trust.

## Deliverables

- Access matrix and permission vocabulary.
- Tenant model with enforcement points (service + data layer).
- Central authorization helper with tests.
- Sharing/admin/break-glass policies with audit.
- Cross-tenant test suite.
- Cache invalidation strategy.

## Completion Criteria

- [ ] Permissions, roles, and resources defined; access matrix documented.
- [ ] Every endpoint authorizes the specific object (and parents).
- [ ] Tenant from authenticated identity; client values validated, never trusted.
- [ ] Defense in depth: service check + data-layer scoping for tenant data.
- [ ] Default deny; 403/404 policy consistent.
- [ ] Revocation immediate; caches invalidated.
- [ ] Admin/impersonation time-boxed, MFA, audited.
- [ ] Cross-tenant matrix tests pass for reads, writes, and nested resources.
- [ ] Background and async paths enforce the same rules.
- [ ] Audit trail for grants, changes, and denials.
