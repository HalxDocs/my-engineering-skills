# Documentation Standard

## Required Documents

| Artifact | When | Owner | Review |
| --- | --- | --- | --- |
| README | Every repository | Maintainer | On major change |
| ADR | Architecture-significant decisions | Decision author | Architecture reviewer |
| Design doc | New service or cross-team change | Author | Peers + SRE/security as relevant |
| Runbook | Every page-worthy alert/service | Service owner | Tested by a non-author |
| API reference | Every public API | API owner | Contract test keeps it honest |
| Postmortem | SEV1/SEV2 | IC | Reviewed with actions tracked |
| CHANGELOG entry | User-visible change | Author | Release |

## Rules

- Docs are code: reviewed in PRs, versioned in git, updated in the same change as behaviour.
- Every operational doc has an owner and a "last verified" date.
- Prefer task-oriented how-tos over essays; link depth instead of inlining.
- Commands must be copy-pasteable and executed at least once by the author.
- No fabricated claims, benchmarks, or references. Cite primary sources.
- Never include real credentials, customer data, internal IPs, or unpatched weaknesses in public docs.
- Stale docs are a defect: archive or delete rather than leave misleading content.
- Structure by Diátaxis mode (tutorial / how-to / reference / explanation) - not all in one page.

## README Minimum

Name and purpose, who it is for, quick start with prerequisites, common usage, configuration table, how to develop and test, where to get deeper docs, license.

## Style

Active voice, second person, short paragraphs, descriptive headings, fenced code with language tags, tables for options and limits. Define jargon on first use. UTC timestamps with time zone.
