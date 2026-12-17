---
name: on-call-onboarding
description: Bring an engineer onto on-call safely - access checklist, shadowing, reverse shadow, readiness assessment, and sustainable rotation.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, on-call, onboarding, pager, incident-response, mentorship, burnout]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/workbook/on-call/
      - https://response.pagerduty.com/oncall/being_oncall/
---

# On-Call Onboarding Playbook

## Purpose

Take a new responder from "no access, no context" to "can be primary on-call" safely - with verified access, supervised practice, an explicit readiness decision, and a rotation that does not burn people out.

## When to Use

Use for:

- A new engineer joining a rotation.
- An engineer returning after a long absence or moving to a new service.
- Standing up a new rotation from scratch.
- Improving a rotation where juniors are thrown in alone.

When not to use:

- Routine paging policy changes (alerting skill).
- Hiring or performance processes.

## Roles

| Role | Responsibility |
| --- | --- |
| On-call lead | Owns the rotation, readiness decisions, and load budget |
| Shadow buddy | Accompanies the trainee, answers questions, reviews actions |
| Service owner | Provides context, runbooks, and architecture walkthrough |
| Engineering manager | Time, compensation, and burnout oversight |

## Required Information and Access

Prepared **before** the first shift:

```text
- Pager account + tested notification (phone, secondary device)
- VPN/SSO, cloud access sufficient to diagnose and mitigate
- Deploy/rollback permissions (or a documented break-glass path)
- Dashboards, logs, traces, database read access
- Runbooks for every page-worthy alert, with owners
- Escalation directory (secondary, service owners, manager, vendors)
- Incident process doc and channel conventions
- Service architecture map and the top 10 failure modes
- Recent postmortems (last 6 months)
```

Access gaps are a launch blocker for on-call: an on-call who cannot roll back is a spectator.

## Procedure

### 1. Prerequisites (week 0)

- Manager and on-call lead agree on the timeline and time allocation.
- Access checklist completed and verified by actually using each item (open the dashboard, run a read-only query, do a staging rollback).
- Read: architecture doc, incident process, runbooks, the last three postmortems.
- Meet the service owners; know who to wake up and why.

### 2. Shadow shifts (2-4 shifts)

Trainee observes while the buddy is primary:

- Watch triage, diagnosis, mitigation, and communication.
- Take notes in the incident channel; ask "why" afterwards, not during mitigation.
- After each shift: review what happened, what was confusing, and which runbook was wrong.

### 3. Reverse shadow (2+ shifts)

Trainee drives; buddy shadows and can veto:

- Trainee acknowledges pages, triages, mitigates, communicates.
- Buddy intervenes only for safety or when stuck.
- Debrief each shift: what went well, what would have gone badly.

### 4. Readiness assessment

Sign-off by the buddy and on-call lead against explicit criteria:

- [ ] Can triage: severity, impact, who is affected, which dashboard to trust
- [ ] Can mitigate: rollback, flag off, failover (with conditions), scale
- [ ] Knows when to escalate and whom to wake
- [ ] Communicates status clearly
- [ ] Knows the safety rules (no destructive commands from memory, one change at a time)
- [ ] Has used every access item at least once
- [ ] Handled (with backup) at least one real or simulated incident

If not ready, extend shadowing - not "try it and see".

### 5. First primary shifts

- Secondary is briefed and available.
- Prefer low-risk periods; avoid the first shift alone on a holiday.
- Feedback after each shift (survey or 15-minute debrief).
- 30-day review: page volume, stress, questions asked, runbook gaps.

### 6. Sustain the rotation

- Paging load budget (e.g. <= 2 pages per 12-hour shift) with monthly review.
- Follow-the-sun or compensated rotations where possible.
- Handoff notes at every shift change.
- Rotation length that allows recovery (a week, not a month).
- No hero culture: escalation is normal.
- Track training for new services; every runbook has an owner.

## Decision Points

| Decision | Rule |
| --- | --- |
| Ready for primary? | All readiness criteria + two reverse shadows. |
| Extend shadowing? | If any criterion is missing - yes. |
| Page or not? | Follow the alert contract; when unsure, investigate then decide. |
| Wake someone? | Escalate on the documented triggers; do not sit on a SEV1. |
| Change on-call schedule? | If load exceeds budget or a person is at risk of burnout - address immediately. |
| Access still missing? | Block the shift; escalate to the manager. |

## Safety Considerations

- A new responder must never be alone on a SEV1 without a reachable secondary.
- No 24/7 single-person rotations.
- Fatigue is a safety issue: hand off rather than push through.
- Explicit permission to escalate without judgment is part of training.
- Compensation/time-off policy is a manager/company responsibility - flag it, do not assume.

## Escalation

Escalate to the on-call lead for readiness disputes, to the manager for access or workload, to the IC during incidents, and to HR/leadership for schedule or compensation concerns.

## Deliverables

- Access checklist with verification evidence.
- Shadow and reverse-shadow log with debriefs.
- Signed readiness assessment.
- Rotation schedule and load report.
- Runbook/architecture feedback from the trainee.

## Completion Criteria

- [ ] Access verified by use, not by a list.
- [ ] Architecture, process, and postmortems studied.
- [ ] Shadow and reverse shadow completed with debriefs.
- [ ] Readiness criteria explicitly signed off.
- [ ] First primary shifts with secondary support.
- [ ] 30-day review completed.
- [ ] Page-load budget monitored.
- [ ] Runbook gaps fixed.

## Failure Modes and Anti-Patterns

- **Sink-or-swim**: new person paged alone on day one.
- **Access on paper only** - cannot actually mitigate.
- **Shadowing as sitting silently in a corner** with no debrief.
- **Ready by calendar** instead of criteria.
- **Permanent 24/7 rotation** and burnout.
- **No runbooks, or stale ones.**
- **Punishing escalation** ("why did you wake me?").
- **No feedback loop** from the trainee.
- **On-call without deploy/rollback ability.**
- **Ignoring page volume growth.**

## Security Considerations

- On-call access is privileged: grant the least needed, review regularly, revoke on rotation exit.
- Use break-glass access with audit for destructive operations.
- Do not share credentials; each responder uses their own identity.
- Incident channels may contain sensitive data - follow handling rules.
- Test pager/phone security (MFA) - a compromised pager account is a response outage.

## Verification

- Every access item was used successfully at least once (dashboard opened, staging rollback executed, read-only query run).
- Shadow and reverse-shadow debriefs are recorded.
- Readiness criteria are signed by the buddy and on-call lead.
- The first primary shifts had a reachable secondary.
- The 30-day review shows page volume within budget and no unresolved stress signals.
- Runbook gaps found during shadowing are fixed or ticketed.
