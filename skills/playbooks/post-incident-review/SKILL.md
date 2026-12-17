---
name: post-incident-review
description: Turn an incident into verified improvements - evidence-based timeline, contributing factors, owned actions, review meeting, and closure.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, postmortem, incident-review, blameless, action-items, learning]
    last_reviewed: "2026-12-16"
    references:
      - https://sre.google/sre-book/postmortem-culture/
      - https://www.etsy.com/codeascraft/blameless-postmortems/
---

# Post-Incident Review Playbook

## Purpose

Convert an incident into durable improvements: reconstruct what happened from evidence, identify contributing factors, agree on a small number of owned and measurable actions, and verify they are completed.

## When to Use

Use for:

- Every SEV1 and SEV2.
- A near miss or an incident that resolved itself.
- A recurring class of SEV3.
- A security incident (technical review after the security process concludes).

When not to use:

- Trivial issues with no impact and an obvious fix (just fix it).
- During the incident - respond first.
- As a blame exercise - that is not this process.

## Roles

| Role | Responsibility |
| --- | --- |
| Facilitator | Runs the review meeting, not the incident's author or IC (if possible) |
| Author | Writes the document from evidence |
| Action owners | Own and execute the fixes |
| Engineering manager | Ensures capacity and follow-through |
| Participants | IC, responders, SME, comms, product |

## Required Information

```text
- Incident report/channel with the raw timeline
- Deploy, config, and flag history for the window
- Metrics/traces/logs before, during, after
- Customer/support impact evidence
- Communications record
```

## Procedure

### 1. Schedule quickly

Within 48 hours for the meeting, document within 5 business days. Memory decays; evidence stays, but context ("why did you run that command?") does not.

### 2. Reconstruct the timeline from evidence

Sources: logs, deploy history, chat, pager events, dashboards, git. Not recollection. Mark times in UTC and note the uncertainty.

```text
10:02 alert fired
10:04 acknowledged
10:07 declared SEV2, IC assigned
10:09 first hypothesis (wrong)
10:12 rollback approved
10:15 rollback started
10:21 errors back to baseline
```

Include detection lag and mitigation lag explicitly.

### 3. Ask what made it possible (contributing factors)

Reject a single "root cause" reflex. Use categories:

| Category | Questions |
| --- | --- |
| Technical | Missing guard, unsafe default, test gap, data assumption |
| Detection | Why did it take so long? Which alert was missing? |
| Response | What slowed mitigation? Tooling, access, runbook, uncertainty? |
| Process | Review missed it, no canary, untested rollback |
| Organisational | Ownership unclear, capacity, competing priorities |

Replace "human error" with "what made that error easy and the consequence large?"

### 4. Identify what mitigated it

Rollback worked, a flag existed, a backup was good, someone noticed. Protect those things.

### 5. Generate a small number of action items

Each must be:

```text
Specific  ("add canary analysis on checkout deploys", not "improve monitoring")
Owned     one person
Dated     a due date
Measurable  how will we know it's done?
Categorized prevent | detect | mitigate | process
```

3-7 items. More is usually avoidance. If an item is too large, split it into a first step.

### 6. Run the review meeting (30-60 min)

- Author presents the timeline and factors (5-10 min).
- Participants challenge, add missing evidence, refine factors.
- Agree on actions and owners (do not leave the room without owners).
- No blame, no "you should have"; use "the system allowed..." language.

### 7. Publish and track

- Commit the postmortem (template: `templates/postmortem/POSTMORTEM.md`), share broadly (redacted where needed).
- Create tickets for every action; track at a reliability review until closed.
- Re-check 30 days later: completed? Did the failure class recur?

### 8. Close the loop

An action item that was "done" but the incident recurs means the fix was wrong - reopen the analysis, not just the ticket.

## Decision Points

| Decision | Rule |
| --- | --- |
| Blameless or accountability? | Blameless for learning; performance accountability is a separate, private process. |
| Action item priority | Security/data-loss first, then detection, then prevention, then process. |
| Recurring incident? | Escalate to a design review - the same class twice is a design problem. |
| Customer disclosure? | Product/legal decide, using the impact facts. |
| Postmortem too big? | Focus on the 3 factors with the most leverage. |
| Action can't be scheduled? | Escalate to the manager with explicit risk acceptance. |

## Safety Considerations

- The review must be safe for the responders: no blame, no interruption, no performance consequences for honest reporting.
- Redact customer data, secrets, and attacker details before broad sharing.
- Do not turn the postmortem into a performance review.
- Do not overfit to the last incident while ignoring systemic patterns.
- Avoid hindsight bias: evaluate decisions with the information available at the time.

## Escalation

Escalate to the engineering manager when actions cannot be staffed, to the architecture review when a design change is implied, to counsel/product for customer communication, and to security for anything attack-related.

## Deliverables

- Postmortem document with evidence-based timeline and contributing factors.
- Action items with owners, dates, and tickets.
- Shared lessons summary.
- Follow-up review date.

## Completion Criteria

- [ ] Meeting within 48 h; document within 5 business days.
- [ ] Timeline reconstructed from evidence, with detection/mitigation lag.
- [ ] Contributing factors by category, no "human error".
- [ ] Mitigating factors recorded.
- [ ] 3-7 specific, owned, dated action items.
- [ ] Document committed and shared appropriately.
- [ ] Tickets created and tracked.
- [ ] 30-day check: actions complete; recurrence assessed.

## Failure Modes and Anti-Patterns

- **Blame** ("X forgot to...") instead of system analysis.
- **Single root cause** that stops inquiry.
- **Vague actions** ("be more careful", "add monitoring").
- **No owners or dates** - actions evaporate.
- **Twenty actions** that are never done.
- **Postmortem as paperwork** filed and forgotten.
- **Hindsight bias** ("they should have known").
- **Skipping because the team is busy** - the next incident costs more.
- **Ignoring detection and response lag**, focusing only on the trigger.
- **No follow-up review.**

## Security Considerations

The document may contain sensitive architecture, customer impact, and attacker details: share a redacted version broadly, keep the detailed one with the incident team. For security incidents, the security-incident-response report is the primary record; this review covers the technical/operational lessons. Never include credentials, exploit details, or unpatched weaknesses in public postmortems.

## Verification

- The postmortem exists for every SEV1/2 within the deadline.
- The timeline is sourced from logs/deploys/chat, not memory.
- Action items are specific, owned, dated, and ticketed.
- A 30-day follow-up confirmed completion or re-opened the analysis.
- No customer data or secrets in the shared version.
