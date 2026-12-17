---
name: production-incident-response
description: Run a production incident - declare severity, assign roles, mitigate fast, communicate, preserve evidence, and drive follow-ups.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, incident-response, on-call, severity, communication, postmortem]
    last_reviewed: "2026-12-16"
    references:
      - https://response.pagerduty.com/
      - https://sre.google/sre-book/managing-incidents/
      - https://www.atlassian.com/incident-management
---

# Production Incident Response Playbook

## Purpose

Restore service quickly, communicate honestly, preserve evidence, and convert the incident into durable improvements - without making things worse or burning out responders.

## When to Use

Trigger when any of these is true:

- A paging alert indicates user impact (SLO burn, outage, elevated errors).
- Multiple customers report the same failure.
- Data loss, corruption, or a security-relevant event (switch to `security-incident-response` for the security part).
- A deployment caused unexplained degradation.
- Someone is unsure whether it is an incident - **declare early, downgrade later**. A false alarm costs minutes; a late declaration costs hours.

When not to use:

- A routine bug with no user impact - normal engineering workflow.
- A known, scheduled maintenance window (still monitor, but follow the maintenance plan).
- A purely local development issue.

## Severity Levels (adapt to the organisation, then keep them stable)

| Level | Criteria | Response |
| --- | --- | --- |
| SEV1 | Widespread outage, data loss, security breach, or money movement broken | Page IC + on-call + leadership now; status page; updates every 15-30 min |
| SEV2 | Major feature degraded for many users, workaround limited | Page on-call, IC as needed; updates hourly |
| SEV3 | Minor degradation, workaround exists | Ticket/business-hours response |
| SEV4 | No user impact (internal tooling, near miss) | Normal workflow |

Declare SEV1/2 when uncertain; downgrading is cheap.

## Roles

| Role | Responsibility |
| --- | --- |
| Incident Commander (IC) | Owns the incident: decides severity, assigns roles, approves actions, keeps the timeline. Does not debug by default. |
| Operations lead | Runs diagnostics and changes hands-on keyboard. |
| Communications lead | Status page, stakeholders, customer updates, support sync. |
| Scribe | Timeline, decisions, actions taken (in the channel, timestamped). |
| Subject-matter experts | Domain owners pulled in for specific questions. |

Small teams can combine roles, but the **IC function must exist and be named**. The IC is not necessarily the most senior engineer.

## Required Information

Prepared in advance, available during the incident:

- Escalation directory (who, how, timezone) and paging tool access.
- Service inventory: owners, dashboards, runbooks, dependencies.
- Status page access and communication templates.
- Deploy/rollback commands and feature-flag controls.
- Backup/failover procedures and their last test date.
- Severity definitions and customer-impact criteria.
- Incident channel creation (one channel per incident) and bridge link.
- Data-access and privacy rules for sharing logs.

## Procedure

### 1. Detect and assess (0-5 min)

- Acknowledge the page. Open the dashboard and the runbook.
- Is there user impact? Which service, which users, since when?
- If plausible impact: declare an incident (severity, channel, IC) immediately.
- If it self-healed: still record it (near miss) and check for recurrence.

### 2. Declare and assemble (5 min)

```text
/incident declare SEV2 checkout errors
- Create channel #inc-YYYYMMDD-checkout-errors
- Assign IC (if not you), ops, comms, scribe
- Post initial summary: impact, start time, current theory, links
- Start the status page update if customer-visible
```

### 3. Stabilise and mitigate (priority over root cause)

- Ask "what changed?" first: recent deploys, config, flags, traffic, dependencies, certificates, database.
- Choose the fastest safe mitigation:
  - Rollback the deploy.
  - Disable the feature flag.
  - Fail over / scale out / drain a bad node.
  - Rate-limit or shed non-critical traffic.
  - Restore from backup only with an explicit data-loss assessment.
- **One change at a time**, recorded in the channel by the scribe. Multiple simultaneous changes destroy diagnosis.
- Prefer reversible actions. For any destructive action (data deletion, failover with split-brain risk), require IC approval and a stated rollback.

### 4. Diagnose in parallel (not blocking mitigation)

- Evidence: dashboards, traces, logs, error rates by dependency, DB locks/latency, recent changes.
- Form one hypothesis at a time; test cheaply (see `debugging-mastery`).
- Pull in SMEs; give them a specific question, not "look at this".
- If root cause is unclear but mitigation works, stabilise first, investigate after.

### 5. Communicate

- Status page: investigating -> identified -> monitoring -> resolved, with customer-facing impact language.
- Stakeholders (support, sales, leadership): same facts, less detail.
- Cadence: SEV1 every 15-30 min even if "no change" - silence erodes trust.
- Facts only; no speculation about cause or blame in public updates.

### 6. Resolve

- Confirm user impact is gone (SLI back to normal, error rate, latency), not just one metric.
- Check data integrity: missing writes, duplicates, partial transactions; reconcile.
- Remove temporary mitigations deliberately (or file a ticket to do so), and watch for re-occurrence.
- Close the incident with a final status update.

### 7. Postmortem and follow-up

- Blameless postmortem within 5 business days for SEV1/2 (template in `templates/`).
- Timeline, impact, contributing factors, what went well/poorly/lucky.
- Action items with owner, due date, type (prevent/detect/mitigate), tracked to completion.
- Review whether alerting detected it fast enough; whether the runbook worked.

## Decision Points

| Decision | Rule |
| --- | --- |
| Declare or not? | Declare if uncertain; downgrade later. |
| Rollback or fix forward? | Rollback if the change is likely the cause and the rollback is quick and safe; fix forward if rollback is riskier (irreversible migration) - then document why. |
| Failover? | Only if the standby is known healthy and split-brain is prevented; otherwise you can double the damage. |
| Status page? | Yes for customer-visible impact, early. |
| Notify leadership? | SEV1 immediately; SEV2 if customer/contract impact. |
| Restore backup? | Only after assessing the data-loss window and getting IC + data owner approval. |
| Stop investigating? | When mitigation works and the team is exhausted - hand over, do not push through fatigue. |

## Safety Considerations

- Do not make the situation worse: read-only diagnostics first, one change at a time, reversible actions preferred.
- Preserve evidence before restarting/deleting: logs, heap/goroutine dumps, database snapshots, deploy metadata.
- Never run destructive commands from memory - copy exact commands from runbooks, verify the target (cluster, namespace, database) twice.
- Do not bypass security controls (disable auth, open firewall) as a "quick fix" without IC approval and a time-bound rollback plan.
- Rotate people: long incidents cause mistakes; hand off the IC role explicitly.
- No blame in channels; the postmortem is about systems.

## Escalation

Escalate when: severity rises; the mitigation fails twice; expertise is missing; data loss is suspected; the incident crosses teams/vendors; customer or legal communication is needed; or the on-call has been active > 60-90 min without relief.

Escalation path: on-call -> secondary -> service owner -> engineering manager -> IC/executive for SEV1. Names and contacts must be in the directory, tested.

## Deliverables

- Incident channel with timeline and decisions.
- Status page and stakeholder updates.
- Mitigation and resolution evidence (metrics before/after).
- Data-integrity check result.
- Postmortem document.
- Tracked action items.

## Completion Criteria

- [ ] User impact resolved and verified by SLIs.
- [ ] Data integrity confirmed or reconciled.
- [ ] Temporary mitigations removed or ticketed.
- [ ] Status page and stakeholders informed of resolution.
- [ ] Timeline and decisions captured.
- [ ] Postmortem scheduled (SEV1/2) and action items have owners and dates.
- [ ] Detection/response gaps recorded.

## Follow-Up Actions

- Complete postmortem action items; review them at the next reliability review.
- Update runbooks, alerts, dashboards, and capacity plans.
- If the same class of incident recurs, escalate to a design problem, not another patch.

## Verification

The response is verified when:

- SLIs (error rate, latency, saturation) confirm the user impact ended - not "it seems fine".
- A before/after metric snapshot is attached to the incident record.
- Data integrity was checked explicitly (counts reconciled, no partial writes, no duplicates).
- The timeline is complete: detection, declaration, each change, mitigation, resolution.
- Temporary mitigations are removed or ticketed.
- The postmortem is scheduled and action items have owners and dates.

## Failure Modes and Anti-Patterns

- **No named IC**: everyone debugs, nobody decides.
- **Multiple simultaneous changes**: no one can tell what worked.
- **Declaring late** because it "might not be an incident".
- **Chasing root cause while users are down** instead of mitigating.
- **No communication**: stakeholders escalate through other channels and add noise.
- **Running commands from memory** against production.
- **Ignoring data integrity** after the errors stop.
- **Skipping the postmortem** or leaving action items unowned.
- **Blame** driving people to hide facts.
- **The same IC for hours** without relief.

## Security Considerations

- Incident channels, logs, and dumps may contain secrets or customer data: restrict access and redact before sharing broadly.
- Never disable authentication, authorization, or network controls as a "quick fix" without IC approval, a time limit, and a rollback.
- If compromise is suspected, preserve evidence, keep details in a private channel, and switch to `security-incident-response`.
- Status-page text is public: state impact facts, never speculation about cause or blame.
