# Postmortem: <incident title>

- **Incident:** INC-YYYYMMDD-NN
- **Severity:**
- **Date:**
- **Authors:**
- **Reviewers:**
- **Status:** draft | final

## Summary

What happened, for how long, who was affected, and the business impact - in plain language, 3-5 sentences.

## Impact

| Dimension | Value |
| --- | --- |
| Users affected | |
| Duration | |
| Requests failed | |
| Money | |
| Data loss/corruption | |
| Security/privacy | |
| SLA/SLO budget consumed | |

## Root Cause

The technical chain of causation. Distinguish **trigger** (the deploy, the traffic spike) from **root cause** (the missing guard, the unsafe design). "Human error" is not a root cause - what made the error easy and the consequence large?

## Contributing Factors

Plural, by default:

- Technical:
- Process:
- Detection:
- Organisational:

## Timeline (UTC)

Include detection lag and mitigation lag, with sources (logs, chat, deploys).

## What Went Well

- ...

## What Went Poorly

- ...

## Where We Got Lucky

- ...

## Action Items

| Action | Type | Owner | Due | Ticket | Status |
| --- | --- | --- | --- | --- | --- |
| Add canary analysis to checkout deploys | prevent | | | | |

Keep 3-7 meaningful items; vague items ("improve monitoring") are rejected.

## Lessons for the Wider Organisation

What other teams should know or adopt.

## Appendix

Links to incident report, dashboards, logs (redacted), diffs.
