---
name: security-incident-response
description: Handle a security incident - contain without destroying evidence, scope the breach, eradicate, recover, notify with counsel, and learn.
license: MIT
metadata:
  halx:
    category: playbooks
    version: 0.1.0
    maturity: reviewed
    tags: [playbook, security, incident-response, forensics, breach, credentials, notification]
    last_reviewed: "2026-12-16"
    references:
      - https://www.nist.gov/privacy-framework
      - https://csrc.nist.gov/pubs/sp/800/61/r2/final
      - https://www.sans.org/white-papers/33901/
---

# Security Incident Response Playbook

## Purpose

Contain a suspected compromise, preserve evidence, determine scope and impact, eradicate the intrusion, recover safely, and coordinate notification and disclosure with legal counsel - without tipping off an adversary or destroying the evidence you will need.

## When to Use

Trigger on any credible signal:

- A leaked secret (committed key, public token, suspicious use).
- Anomalous access: impossible travel, new admin grants, unusual data egress, unexpected cloud spend.
- Exploitation evidence: WAF/IDS hits that succeeded, web shell, unexpected process, modified binary.
- Phishing that reached a user who clicked.
- Lost/stolen device with credentials.
- A dependency or vendor compromise advisory affecting you.
- A researcher report or bug bounty finding.
- Customer data exposure (misconfigured bucket, IDOR report).

When in doubt, treat it as an incident and invoke the process - a short investigation that closes it is cheap; a missed breach is not.

When not to use:

- A vulnerability with no evidence of exploitation - that is normal remediation, though high-severity findings may warrant this process.
- A production outage with no security dimension - use `production-incident-response`.

## Severity

| Level | Criteria | Response |
| --- | --- | --- |
| SEC1 | Confirmed breach, active attacker, regulated/customer data exposed, production credentials compromised | Assemble immediately, exec + legal, 24/7 |
| SEC2 | Strong suspicion, limited scope, one credential/account | Security on-call now, legal informed |
| SEC3 | Low-risk exposure (revoked key, contained phishing) | Business-hours handling |
| SEC4 | No evidence of compromise (scanner noise) | Ticket |

Do not delay containment for perfect classification.

## Roles

| Role | Responsibility |
| --- | --- |
| Security IC | Owns decisions and the timeline; coordinates containment and investigation |
| Forensic investigator | Preserves evidence, analyzes artifacts, determines scope |
| Engineering liaison | Provides system access, applies fixes, knows the architecture |
| Legal/privacy counsel | Decides notification obligations and wording (do not decide this yourself) |
| Communications | Internal/exec updates; external statements with counsel |
| Executive sponsor | Authority for major containment (shutting down services, paying ransom decisions) |
| Scribe | Timestamped record of every action and finding |

## Required Information

- Security contact tree and after-hours access.
- Asset inventory and data classification (what data lives where).
- Access to audit logs, cloud trails, IdP logs, endpoint/EDR, source control, CI.
- Credential inventory and rotation procedures.
- Legal hold and evidence-preservation procedure, plus retention.
- Breach-notification requirements summary prepared by counsel.
- Backups and clean-build capability.

## Procedure

### 1. Triage and declare (0-30 min)

- Verify the signal (do not dismiss, do not panic).
- Declare severity, open a **private** channel (not the public incident channel if an attacker may see it), assign IC.
- Start the timeline immediately.

### 2. Preserve evidence before changing anything

```text
- Export logs (cloud trail, auth, app, network) for the relevant window to a protected location.
- Snapshot affected disks/containers/DB where feasible.
- Record hashes and who collected what, when, from where (chain of custody).
- Do not run untrusted binaries; analyze copies.
```

The urge to "clean up" is the biggest evidence risk. Read-only first.

### 3. Contain

Goals: stop the spread and the exfiltration, without alerting the attacker if that would cost evidence.

Options: revoke/rotate credentials and tokens, isolate hosts (network quarantine, not wipe), block IPs/domains, disable compromised accounts/sessions, scale down or fail over, rotate CI/CD secrets, revoke signing keys.

Decisions:

- **Contain immediately** for active destruction/exfiltration.
- **Monitor briefly** if containment would tip off an attacker and you need scope first - only with IC and legal approval.
- Rotating credentials is usually safe to do immediately; wiping a host is not (evidence).
- Keep a list of every containment action and its timestamp.

### 4. Scope and assess impact

- How did they get in (initial access), what did they touch (lateral movement), how long were they there, what did they take?
- Correlate: IdP, cloud, endpoint, code, CI, database audit, network egress.
- Check persistence: new keys, OAuth grants, cron, web shells, modified CI workflows, new admin users, backdoored dependencies.
- Identify data classes involved -> feeds notification decisions.
- Assume compromise extends further than the first evidence suggests until proven otherwise.

### 5. Eradicate

- Remove persistence, rebuild from clean infrastructure rather than cleaning in place where feasible.
- Patch the initial access vector (vulnerability, phishing, leaked key).
- Rotate **all** credentials touched by the environment; invalidate sessions; rotate CI tokens and signing keys.
- Rebuild images/artifacts from clean source.

### 6. Recover

- Restore from known-clean backups (verify they pre-date the compromise).
- Increase monitoring for recurrence before returning to normal.
- Validate integrity (hashes, application behaviour, no unexpected admin accounts).

### 7. Notify and communicate (counsel-led)

- Legal counsel determines obligations (regulatory, contractual, customer) and deadlines. Engineering supplies facts: what data, how many records, when, what evidence.
- Avoid speculative external statements; use the approved wording.
- Coordinate with law enforcement if counsel advises.
- Regulators, customers, partners, and insurers may all have different clocks (some very short).

### 8. Write the report and improve

- Detailed incident report (not just a blameless postmortem: include technical findings, IOCs, timeline, root cause, data impact).
- Action items: prevent (fix the vector), detect (new alerts), contain (faster response), with owners and dates.
- Update threat model, tests, and controls.

## Decision Points

| Decision | Rule |
| --- | --- |
| Contain now or watch? | Contain if destruction/exfiltration is ongoing; watching requires IC + legal sign-off. |
| Shut down a service? | Exec/IC decision weighing availability vs breach; document it. |
| Pay ransom? | Legal/exec decision; assume no guarantee; consult counsel and insurer.
| Notify customers? | Counsel decides; engineering provides accurate scope fast.
| Call law enforcement? | Counsel's recommendation.
| Public disclosure? | Counsel-led, coordinated.
| Wipe the host? | After snapshot and with IC approval - never as the first move.
| Which credentials? | Assume everything in the affected environment; rotate broadly.

## Safety Considerations

- Do not destroy evidence (reboot, wipe, delete logs, "clean" the host).
- Do not communicate in channels the attacker may monitor; do not discuss specifics with unverified parties.
- Verify you are not being phished by "researchers" asking for details.
- Use out-of-band communication if the corporate network is suspect.
- Chain of custody for anything that may go to law enforcement or court.
- Do not attribute publicly without strong evidence.
- Rotate credentials from a clean machine.
- Keep the circle of knowledge tight but include legal early.

## Escalation

Escalate to legal and executive immediately for suspected customer/regulated data, active attacker, ransomware, or insider involvement. Escalate to the vendor for third-party compromises. Escalate to the board/insurer as counsel directs. If the team is overwhelmed, bring in external incident-response specialists early - time matters.

## Deliverables

- Private incident channel with a timestamped timeline.
- Evidence inventory with chain of custody.
- Containment and eradication record.
- Scope and impact assessment (systems, data, users, duration).
- Notification record (who was told what, when, by whom, decided by whom).
- Technical incident report and postmortem.
- Tracked remediation actions.

## Completion Criteria

- [ ] Evidence preserved before remediation.
- [ ] Attacker access and persistence removed.
- [ ] All affected credentials/sessions rotated.
- [ ] Clean rebuild/restore validated.
- [ ] Scope and data impact documented.
- [ ] Notification obligations decided by counsel and executed.
- [ ] Monitoring for recurrence in place.
- [ ] Report and action items completed.

## Follow-Up Actions

- Verify action items and re-test detection (can we catch the same thing earlier?).
- Update threat model, secret scanning, dependency policy, and training.
- Review insurance and contract implications.
- Retain the report per legal-hold policy.

## Verification

- Evidence was preserved with hashes and chain of custody before remediation.
- Persistence mechanisms were enumerated and removed; a second pass found nothing new.
- Every credential and session in the affected scope was rotated and the old ones confirmed invalid.
- The rebuilt/restored environment passed integrity checks.
- Scope and data impact are documented with evidence, not estimates alone.
- Counsel recorded the notification decision.
- Recurrence monitoring is in place.

## Failure Modes and Anti-Patterns

- **Wiping or rebooting** before snapshotting - evidence gone.
- **Tipping off the attacker** by locking accounts noisily before you can contain.
- **Rotating only the one known key** while others remain valid.
- **Treating it as a normal outage** and just restoring service.
- **Forgetting OAuth grants, refresh tokens, CI tokens, and signing keys**.
- **Public speculation** before scope is known.
- **No chain of custody** for evidence.
- **Assuming the first alert is the full scope.**
- **Not involving counsel early** on a possible data breach.
- **Doing forensic analysis on the live host** with attacker tools present.

## Security Considerations

- Communicate out of band (assume corporate channels may be monitored).
- Use a private channel and a need-to-know circle; do not paste attacker payloads into public tools.
- Preserve legal hold; do not delete logs even when they are noisy.
- Analyze copies of binaries, never execute attacker-supplied code.
- Notification is counsel-led; engineering provides facts and timestamps.
- Rotate credentials from a clean machine.
