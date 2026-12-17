---
name: engineering-onboarding
description: Ramp a new engineer in weeks - verified environment setup, shipped first change, 30/60/90 milestones, buddy system, and feedback loops.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, onboarding, ramp-up, mentorship, developer-experience, documentation]
    last_reviewed: "2026-12-16"
    references:
      - https://www.recurse.com/manual
      - https://handbook.gitlab.com/handbook/engineering/onboarding/
---

# Engineering Onboarding Playbook

## Purpose

Get a new engineer from arrival to independent contribution with predictable milestones, real tasks, an accountable buddy, and a verified development environment - while fixing the onboarding friction they discover.

## When to Use

Use for:

- New hires (junior through staff).
- Internal transfers, contractors, interns.
- Re-onboarding after a long leave or team change.

When not to use:

- A short consulting engagement with a defined deliverable.
- Pairing sessions on a specific topic (use a task brief).

## Roles

| Role | Responsibility |
| --- | --- |
| Manager | Plan, milestones, feedback, access, wellbeing |
| Onboarding buddy | Day-to-day questions, pairing, code review, social integration |
| Mentor | Longer-term growth and technical direction (may be the same person) |
| Team | Reviews, pairing, inclusion, documentation fixes |

## Required Information

```text
- Access checklist: code host, issue tracker, CI, cloud (read-only first),
  pager (later), chat, docs, VPN, secret manager (scoped), staging
- Hardware and accounts before day 1
- Architecture overview and where the docs live
- Conventions: commit style, review process, branch model, testing commands
- On-call policy and when it starts
- 30/60/90 plan and first three tasks
```

## Procedure

### 1. Before day 1

- Accounts, laptop, access requests filed (they take days - start early).
- Buddy assigned and briefed.
- First-week calendar: intro meetings, setup time, no overload.
- Welcome message with where to find things and who to ask.

### 2. Week 1: get in, ship something

- [ ] Follow the README to set up the environment **verbatim** - the new engineer's first contribution is fixing what is wrong or missing.
- [ ] Run the test suite, the app locally, and one deploy to staging.
- [ ] Architecture walkthrough (1-2 h) with a diagram and a real request traced end to end.
- [ ] Meet the team, the on-call, and the adjacent teams.
- [ ] Ship a small, real change (docs fix, small bug, test improvement) reviewed by the buddy - completing a full cycle (branch, test, review, merge, deploy) matters more than the size.
- [ ] Read: contributing guide, code of conduct, security policy, incident process.

End of week 1 check-in: blockers, confusion, access gaps.

### 3. Days 8-30: understand the system

- Trace two critical paths; write short notes (they become documentation).
- Fix a small bug end-to-end including production verification.
- Pair with the buddy on a real feature.
- Shadow a postmortem review and read the last three postmortems.
- Read-only on-call shadowing is optional and only if the policy allows.
- 30-day feedback both ways: what is missing, what is working.

### 4. Days 31-60: own something

- Own a small component or a well-scoped feature from design to deploy.
- Review others' code (with a buddy reviewing the reviews).
- Start participating in on-call preparation (shadow shifts) if applicable.
- Write or fix a runbook/design doc.
- 60-day check: independence assessment against the milestones.

### 5. Days 61-90: independent

- Lead a feature or investigation; handle an incident with backup.
- Full on-call participation only when readiness criteria are met (`on-call-onboarding`).
- 90-day review: milestones, growth goals, and honest feedback both ways.
- Update the onboarding docs with everything that was wrong.

### 6. Milestones (adjust by level)

| Level | By 30 days | By 90 days |
| --- | --- | --- |
| Junior | Environment, small fixes, tests understood | Independent small features, asks good questions |
| Mid | Ships a feature, reviews small PRs | Owns a component, participates in on-call |
| Senior | Leads a change, improves docs/process | Owns a service area, leads incidents, mentors |
| Staff | Maps the domain, identifies a high-leverage problem | Drives a cross-team initiative with an ADR |

## Decision Points

| Decision | Rule |
| --- | --- |
| Access level? | Least privilege first; production write after trust is established, with audit. |
| On-call timing? | Only after readiness criteria (`on-call-onboarding`), never in the first weeks. |
| Task assignment? | Real work with a clear owner, not busywork; increase scope gradually. |
| Buddy change? | If the relationship or availability is not working, change early and kindly. |
| Extend onboarding? | If milestones are missed, diagnose (context, skills, access, life) and adjust - do not silently mark complete. |
| Feedback direction? | Both ways at 30/60/90; the new engineer's experience is data. |

## Safety Considerations

- Psychological safety: questions are expected; "it's obvious" is banned.
- Workload ramp: full delivery expectations only after the milestone plan.
- Inclusive scheduling across time zones; remember remote engineers in social context.
- Personal circumstances (relocation, family) affect ramp - the manager should check in, not assume.
- First tasks should be low-risk but real; deleting a newcomer's work or giving throwaway tasks demoralizes.

## Escalation

Escalate to the manager if access is missing for days, if the buddy is unavailable, if the engineer reports a hostile or confusing environment, or if milestones are far off (adjust the plan or the role expectations).

## Deliverables

- Access checklist verified.
- Onboarding plan with 30/60/90 milestones.
- First shipped change in week 1.
- Buddy pairing log / feedback notes.
- Updated onboarding documentation (from the newcomer's friction).
- 30/60/90 reviews.

## Completion Criteria

- [ ] Access working before day 1 (or day 1 fixed).
- [ ] Environment setup verified by the newcomer following the docs.
- [ ] First change shipped in week 1.
- [ ] Two critical paths understood and documented.
- [ ] Ownership of a component by day 60-90.
- [ ] On-call readiness assessed separately.
- [ ] 30/60/90 feedback exchanged both ways.
- [ ] Onboarding docs improved with real findings.

## Failure Modes and Anti-Patterns

- **"Here is the repo, good luck."**
- **No tasks or only busywork** for weeks.
- **Access arriving late** with nobody following up.
- **A buddy who is too busy** and never available.
- **Info overload** in week 1 (twenty meetings, no hands-on time).
- **No feedback loop** - the newcomer's friction is never fixed.
- **Throwing someone into on-call too early.**
- **Assuming seniority removes the need for onboarding** - staff engineers need context most.
- **Ignoring remote/timezone inclusion.**
- **Setting someone up to fail with an ambiguous "own this"** without support.

## Security Considerations

Provision least-privilege access deliberately, and deprovision on exit/transfer (access reviews). Secrets must never be shared between people; each engineer uses their own identity. Train on data handling, secure coding, incident reporting, and the code of conduct before granting broad production access. Onboarding docs must not contain real credentials - only references to the secret manager. Background checks and compliance training are company policy, not engineering process.

## Verification

- Access checklist items were used successfully by the newcomer.
- The README setup was followed verbatim, and gaps were fixed in the docs.
- A real change was shipped in week 1 and a feature owned by day 60-90.
- 30/60/90 reviews happened with two-way feedback.
- On-call readiness was assessed separately before any on-call duty.
- Onboarding documentation is measurably better than when the newcomer started (diff exists).
