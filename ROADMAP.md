# Roadmap

This roadmap is organised by dependency and quality gates, not by file count. A phase is complete only when its acceptance criteria are met.

## Status Legend

- ✅ Complete
- 🚧 In progress
- ⬜ Planned

## Phases

| Phase | Scope | Status |
| --- | --- | --- |
| 0 | Repository audit (`docs/PROJECT_AUDIT.md`) | ✅ |
| 1 | Foundation: conventions, schemas, registry, validation, CI, installer | 🚧 |
| 2 | Engineering foundation skills (workflow, investigation, design, debugging, review, testing, docs, context) | 🚧 |
| 3 | Go engineering curriculum | 🚧 |
| 4 | Distributed systems | ⬜ |
| 5 | Backend, API, and database engineering | ⬜ |
| 6 | TypeScript and JavaScript | ⬜ |
| 7 | Infrastructure, cloud, DevOps, SRE, observability | ⬜ |
| 8 | Security engineering | ⬜ |
| 9 | AI and agent engineering | ⬜ |
| 10 | Frontend, mobile, data, performance, engineering leadership | ⬜ |
| 11 | Enterprise adoption: playbooks, templates, standards, assessments | ⬜ |
| 12 | Release engineering: release notes, compatibility, installation tests, security review, quality report | ⬜ |

## Near-Term Priorities

1. Finish the validation and installation foundation.
2. Complete the ten engineering foundation skills to the quality bar.
3. Build the Go curriculum from fundamentals through production operations.
4. Add distributed systems, since backend and database skills depend on it.

## Explicit Non-Goals

- Chasing a skill count or commit count as a quality metric.
- Claiming certifications, benchmarks, or adoption that were not independently verified.
- Agent lock-in: skills remain portable even when integration guides target specific agents.

## Long-Term Ambition: 1,000+ Meaningful Improvements

The project targets a long engineering history of 1,000+ **meaningful** commits. This is an
outcome of sustained work, not a metric to game:

- Every commit must be an independently useful change: a skill, a verified example, a test,
  a documented fix, a playbook, a template, or tooling.
- Empty commits, whitespace churn, artificially split changes, rewritten dates, or automated
  noise are prohibited.
- Progress is judged by the quality gates (validator, tests, link check, review), not by the
  commit count. A thousand commits of low quality would be a failure, not an achievement.

## How Items Are Added

Open an issue with the engineering problem, the intended audience (agent, engineer, team), and evidence for why the skill is needed.
