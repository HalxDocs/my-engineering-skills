# Engineering Maturity Assessment

> A self-assessment tool for teams and organisations. It is **not** a certification, audit, or compliance statement.

## How to Use

For each dimension, choose the highest level where **every** practice is true and you can show evidence. A level you cannot evidence is not achieved. The overall picture is the profile across dimensions, not one number - a team can be Level 4 in delivery and Level 2 in security.

Review with the whole team, not the manager alone. Re-assess every 6-12 months and track movement, not rank.

## Levels

| Level | Name | Character |
| --- | --- | --- |
| 1 | Basic | Ad hoc, hero-dependent, undocumented |
| 2 | Repeatable | Version control, CI, tests, staging, basic monitoring |
| 3 | Standardized | Reviewed, documented, measured basics across teams |
| 4 | Measured | SLOs and error budgets drive decisions; risks are quantified |
| 5 | Optimizing | Continuous improvement is institutional; the system learns |

## Dimensions

### 1. Delivery

| Level | Descriptor |
| --- | --- |
| 1 | Manual deploys, no rollback plan |
| 2 | CI build/test, deploy script, staging |
| 3 | Automated pipeline, reviewed changes, rollback practiced, GitOps desired state |
| 4 | Build-once-promote-by-digest, canary with automated abort, DORA metrics tracked |
| 5 | Change lead time and failure rate continuously improved; deployment is boring and daily |

### 2. Reliability

| Level | Descriptor |
| --- | --- |
| 1 | No SLOs, downtime discovered by users |
| 2 | Basic uptime monitoring, alerts on hosts |
| 3 | SLIs/SLOs, symptom alerts, runbooks, postmortems |
| 4 | Error budgets drive releases; capacity planned; failure injection practiced |
| 5 | Reliability is designed into platforms; game days and chaos engineering are routine |

### 3. Testing and Quality

| Level | Descriptor |
| --- | --- |
| 1 | Manual testing, no automated suite |
| 2 | Unit tests, CI runs them |
| 3 | Integration/contract/negative tests, deterministic suite, coverage reviewed |
| 4 | Fuzzing/property tests on critical code, mutation checks, performance benchmarks with gates |
| 5 | Quality metrics predict escapes; test strategy per risk; defects trend down |

### 4. Security

| Level | Descriptor |
| --- | --- |
| 1 | No process; secrets in code likely |
| 2 | Scanning, password policy, patching best-effort |
| 3 | Threat modelling for risky changes, authz tests, secret management, dependency SLAs |
| 4 | Security champions, red-team exercises, supply-chain provenance, audited access |
| 5 | Security is default-by-design; incident response is rehearsed; risk is quantified and owned |

### 5. Observability

| Level | Descriptor |
| --- | --- |
| 1 | SSH and grep |
| 2 | Logs and host metrics |
| 3 | Structured logs, RED metrics, traces with propagation, dashboards |
| 4 | Cardinality/cost managed, exemplars, SLO dashboards, actionable alerts only |
| 5 | Observability answers new questions without new code; cost and value balanced continuously |

### 6. Data

| Level | Descriptor |
| --- | --- |
| 1 | Unmanaged schemas, no backups verified |
| 2 | Backups exist, migrations ad hoc |
| 3 | Reviewed migrations, tested restores, least-privilege roles, retention policy |
| 4 | Query performance managed, replication/DR tested, data classification enforced |
| 5 | Data contracts, lineage, governance, and automated integrity checks |

### 7. Documentation and Knowledge

| Level | Descriptor |
| --- | --- |
| 1 | Tribal knowledge |
| 2 | READMEs and onboarding notes |
| 3 | ADRs, runbooks, design docs, doc ownership |
| 4 | Docs tested/verified, maintained with code, searchable knowledge base |
| 5 | Knowledge production is systematic; onboarding time measured and improved |

### 8. Incident Response

| Level | Descriptor |
| --- | --- |
| 1 | Ad hoc firefighting |
| 2 | On-call exists, escalation informal |
| 3 | Severity levels, roles, status page, blameless postmortems |
| 4 | Action items tracked to closure, MTTR measured, incident load managed |
| 5 | Rehearsed response, systemic fixes, recurrence near zero |

### 9. Engineering Leadership

| Level | Descriptor |
| --- | --- |
| 1 | Decisions undocumented and unilateral |
| 2 | Some planning and reviews |
| 3 | Roadmaps, ownership, technical debt visible |
| 4 | Strategy tied to outcomes, debt prioritised with data, mentorship structured |
| 5 | Engineering strategy drives the business; leadership develops throughout the org |

## Scoring

```text
Per dimension: Level 1-5 with evidence links.
Overall profile: record each dimension, then identify the constraint (the lowest level
in a dimension that matters for your current goals) - that is where improvement pays first.
Do not average away a Level 1 security dimension with a Level 5 delivery score.
```

## Interpreting Results

- Level 1-2: stabilise the basics (version control, CI, tests, backups, access control).
- Level 3: make it consistent and documented across teams.
- Level 4: let measurement drive priorities (SLOs, DORA, security metrics).
- Level 5: rare and dimension-specific; claim it only with years of evidence.

The useful output is a ranked list of constraints with owners and a review date - not a score.
