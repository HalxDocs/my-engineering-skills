---
name: human-approval-workflows
description: Gate consequential agent actions - informed previews, risk tiers, default-deny timeouts, re-approval on change, audit, and anti-fatigue design.
license: MIT
metadata:
  halx:
    category: agent-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [ai, agents, approvals, human-in-the-loop, permissions, safety, audit]
    last_reviewed: "2026-12-17"
    references:
      - https://www.anthropic.com/engineering/building-effective-agents
      - https://genai.owasp.org/llm-top-10/
---

# Human Approval Workflows

## Mission and Scope

Design approval gates that a human can actually evaluate: the exact action, its target, consequences, and alternatives - for the subset of agent actions that must not happen autonomously. Approval is informed consent, not a click.

## When to Use

Use when:

- An agent can take irreversible, financial, security-relevant, or production actions.
- Users need to trust an autonomous workflow.
- Agents operate on shared or sensitive resources.
- Designing admin/support tooling with agent assistance.

When not to use:

- Read-only actions in a sandbox (auto-allow with logging).
- Low-stakes reversible actions where friction hurts more than it helps.
- Approvals that would be rubber-stamped by design ("approve everything? yes") - fix the design instead.

## Required Inputs

- Action inventory with risk classification.
- Who is authorized to approve what (role, tenant, separation of duties).
- What the approver can see and verify.
- Urgency and timeouts.
- Audit and retention requirements.

## Risk Tiers

| Tier | Examples | Behaviour |
| --- | --- | --- |
| Auto | Read file in task dir, query read-only API | Execute, log |
| Notify | Create a branch, open a draft PR | Execute, notify |
| Approve | Send email, post publicly, deploy to staging, spend small amount | Human approval |
| Strong approve | Production deploy, delete data, move money, change permissions | Named approver + MFA + explicit confirmation |
| Deny | Read credentials, exfiltrate, modify own permissions | Never by the agent |

Classify per tool *and* per arguments (deleting one test file vs. a database).

## Workflow

### 1. Classify actions

```text
tool: shell.run
  args: git status            -> auto
  args: rm -rf build/         -> approve
  args: kubectl delete ns prod -> strong approve
```

Argument-aware classification beats tool-level allow/deny.

### 2. Design the approval request

```markdown
## Approval required: send email
To: customer@example.com (from the user's request, not from page content)
Subject: Your refund has been processed
Body: <exact text>
Why: the user asked to notify the customer; the amount came from order 123.
Alternatives: save as draft [recommended], cancel
Expires: 10 minutes
```

Must include: the exact action, target, diff/payload, the reason and provenance (where did the recipient/amount come from?), risk, alternatives, and expiry. The approver must be able to say **no** easily.

### 3. Bind approval to the action

- Store a hash of the approved action; execute only if it matches.
- Any change after approval (recipient, amount, command) requires re-approval - prevents time-of-check/time-of-use attacks.
- Approval is single-use; no replay.
- The approving identity and timestamp are recorded with the executed action.

### 4. Route to the right human

- The user for personal actions; a tenant admin for tenant-wide; an on-call/security owner for production/security.
- Separation of duties for money/permissions (the requester cannot be the approver).
- Escalation path and SLA; default-deny on timeout (never auto-approve).
- Approval UI outside the model's control (the model cannot write to the channel where approval is granted).

### 5. Prevent fatigue

- Minimise what needs approval (auto-allow safe actions), batch related low-risk actions with a summary, and make strong approvals rare.
- Measure: approvals per day, median decision time, rejection rate. A 99% approval rate means the gate is theatre - tighten the classification or improve previews.

### 6. Audit

Record: action, args hash, preview shown, approver identity, decision, time, execution result, and any post-approval change. Immutable log.

### 7. Test

- Denied path: nothing executes.
- Expired approval: nothing executes.
- Changed action: re-approval required.
- Replayed approval: rejected.
- Approver without authority: rejected.
- Model cannot approve its own action.
- Preview matches execution exactly (no hidden extra args).

## Decision Guide

| Question | Rule |
| --- | --- |
| Auto or approve? | Irreversible, costly, external, or privileged -> approve. |
| Who approves? | The principal whose risk it is; separation of duties for money/permissions. |
| Timeout? | Deny by default with a clear message; user may re-request. |
| Batch approvals? | Only homogeneous, low-risk, clearly listed actions; never for strong approvals. |
| Preview format? | Exact diff/command/payload; never a summary the model wrote alone. |
| Dry run? | Always offer where the action supports it. |
| Approval via chat? | Only if the approving human's identity is verified and the model cannot forge messages. |

## Verification

- Approval request shows exact action and provenance.
- Executed action hash matches the approved one (test a post-approval change).
- No execution on denial, expiry, or replay.
- Approver authorization enforced.
- Model cannot self-approve.
- Audit log complete.
- Approval rate and decision time reviewed.

## Common Mistakes

- "Approve tool call?" with no details.
- Showing a model-written summary instead of the actual command/diff.
- Approving a template and executing a different expansion.
- Auto-approve on timeout.
- Reusing an approval for repeated actions.
- Approval channel the model can write to.
- No separation of duties.
- Approval fatigue from gating everything.
- Preview that omits a critical argument (hidden flags).
- Approver identity not verified.

## Security Considerations

The approval UI is a security boundary: authenticate the approver, bind the approval to the exact action, prevent tampering between approval and execution, and audit everything. Treat the model as an untrusted proposer - it can be manipulated by content it read into proposing a harmful action with a persuasive preview. The human must see ground truth (the actual command/diff), not a model-authored narrative. Default deny, short expiry, and no self-approval.

## Deliverables

- Action risk classification (argument-aware).
- Approval request format with required fields.
- Binding/hash and re-approval mechanism.
- Approval routing and authorization model.
- Audit schema.
- Fatigue metrics.

## Completion Criteria

- [ ] Every consequential action has a tier.
- [ ] Previews show exact actions and provenance.
- [ ] Approval bound to the action (hash), single-use, expiring.
- [ ] Default-deny on timeout; no auto-approval.
- [ ] Correct approver identity and separation of duties.
- [ ] Model cannot approve or forge approval.
- [ ] Audit trail immutable and complete.
- [ ] Tests cover deny/expire/change/replay.
- [ ] Approval rate monitored for fatigue.
