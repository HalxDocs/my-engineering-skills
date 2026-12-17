---
name: technical-writing
description: Write docs engineers actually use - know the reader's task, structure by doc type, verify commands, and maintain accuracy.
license: MIT
metadata:
  halx:
    category: technical-writing
    version: 0.1.0
    maturity: reviewed
    tags: [writing, documentation, readme, how-to, adr, runbook, style, editing]
    last_reviewed: "2026-12-16"
    references:
      - https://diataxis.fr/
      - https://developers.google.com/style
      - https://www.writethedocs.org/guide/
---

# Technical Writing

## Mission and Scope

Produce engineering prose that a specific reader can act on: READMEs, how-tos, references, explanations, ADRs, runbooks, RFCs, postmortems, and agent-facing instructions. Optimize for the reader's task, correctness, and maintainability over word count.

For documentation *systems* (ownership, standards), see `technical-documentation`; this skill is the craft.

## When to Use

Use when:

- Writing or editing any engineering document.
- Turning a Slack answer or a design discussion into durable documentation.
- Reviewing a doc for accuracy or clarity.
- Writing instructions that an AI agent or a new engineer will follow.

When not to use:

- Code comments that explain a single line - just write the comment.
- Marketing copy.
- When the doc already exists and is accurate - link to it instead.

## Required Inputs

- The reader: role, knowledge, and the task they need to complete.
- The goal of the doc (learn, do, look up, understand, decide).
- Verified facts: commands run, current versions, links checked.
- Where it will live and who owns it.

## Workflow

### 1. Define the reader and the outcome

```text
"After reading, <reader> can <outcome>."
Example: "After reading, an on-call engineer can identify and mitigate
the checkout latency alert without waking anyone else."
```

If you cannot fill in the blank, you are not ready to write.

### 2. Choose the doc type

| Reader's need | Type | Shape |
| --- | --- | --- |
| Learning | Tutorial | Guided, complete, reproducible |
| Doing | How-to | Prerequisites, numbered steps, result |
| Looking up | Reference | Exhaustive, structured, terse |
| Understanding | Explanation | Concepts, trade-offs, why |

Do not mix all four in one page; a README links to each.

### 3. Outline

Write the headings first: what the reader needs, in the order they need it. If the outline has 12 top-level sections, it is probably two documents.

### 4. Draft

- Lead with the outcome or the answer, then the detail.
- One idea per paragraph; short paragraphs.
- Active voice, second person ("you"), present tense.
- Concrete examples and exact commands over adjectives.
- Tables for options, limits, error codes.
- Define jargon on first use, or link to the definition.
- Show expected output where it helps the reader know they are on track.
- Prefer deleting to hedging: "may", "should perhaps", "it is important to note" usually signal fluff.

### 5. Verify

- Run every command yourself, from a clean state.
- Check every link.
- Check version-sensitive claims against the current docs; add the version and date.
- Have someone else (or an agent) follow the doc literally; fix where they stumble.

### 6. Review

Reviewer checklist: Is the audience clear? Can the task be completed? Are prerequisites listed? Is anything asserted without verification? Is the structure scannable? Is anything marketing rather than engineering? Are secrets/PII absent?

### 7. Maintain

- Owner and "last verified" date on operational docs.
- Update in the same change as behaviour.
- Delete or archive stale docs rather than leaving them.
- Link from code/README so it can be found.

## Style Rules

| Do | Don't |
| --- | --- |
| "Run `make test`." | "You might want to run the tests." |
| "The API returns 429 when the limit is exceeded." | "The API may return an error sometimes." |
| "This is unsafe in production." | "It is important to note that this could potentially be an issue." |
| Short sentences, one idea. | A 60-word sentence with three clauses. |
| Exact version: "PostgreSQL 16". | "The latest database". |
| Tables for options. | Prose enumerating ten flags. |
| Imperative steps. | Passive narration of history. |

Terminology: pick one term per concept ("service", not service/microservice/application interchangeably) and use it consistently.

## Writing for AI Agents

When the reader is an agent (skills, AGENTS.md, runbooks it executes):

- Imperative, unambiguous instructions: "Run X. If Y, do Z."
- Exact commands with placeholders in angle brackets.
- Decision rules explicit; stop conditions and escalation defined.
- Required output format.
- No idioms or cultural references that can be misread.
- Security rules stated as prohibitions, not suggestions.
- Keep the operational path first; move long reference material adjacent.

See `docs/SKILL_AUTHORING_GUIDE.md` for the skill-specific format.

## Decision Guide

| Question | Rule |
| --- | --- |
| README or separate doc? | README: what/why/quick start. Deep material: separate and linked. |
| Tutorial or how-to? | Tutorial teaches (complete, safe); how-to solves a task (assumes competence). |
| ADR or design doc? | ADR: one decision. Design doc: the whole design. |
| Runbook or postmortem? | Runbook: future action. Postmortem: past analysis. |
| Diagram? | When structure matters more than prose; keep it text-sourceable (Mermaid/ASCII). |
| Delete or archive? | If it can mislead, delete or mark superseded with a link. |
| Length? | As long as needed to complete the task, then shorter. |

## Verification

- The stated reader completed the task using only the doc.
- Every command executed successfully at least once.
- All links resolve.
- Version-sensitive statements dated.
- No secrets/PII/internal-only data in a public doc.
- Terminology consistent.
- Doc has an owner if operational.

## Common Mistakes

- Writing for the author's understanding, not the reader's task.
- Missing prerequisites and expected errors.
- Unverified commands copied from an old doc.
- Mixing tutorial, reference, and rationale.
- Screenshots that rot where text would work.
- Undefined acronyms and internal jargon.
- Wall of text with no headings.
- Passive voice hiding who does what.
- Claims without sources ("much faster" - by how much, measured how?).
- No owner, never updated.
- Duplicating content that lives elsewhere instead of linking.

## Security Considerations

Documentation often leaks: never include real credentials, tokens, customer data, internal IPs, or unpatched weaknesses in public docs. Use placeholders and point to the secret manager. Warn before destructive commands and show the safe dry-run first. Agent-facing docs can be prompt-injection carriers if they embed untrusted content - keep untrusted excerpts clearly labelled and out of instruction sections. Runbooks with production access details belong in an access-controlled place.

## Deliverables

- The document in the right location and mode.
- Verified commands and links.
- Owner and review date for operational docs.
- Cross-links from README/code.
- A diff of any doc fixes discovered while verifying.

## Completion Criteria

- [ ] Reader and outcome defined.
- [ ] Doc type chosen and structure follows it.
- [ ] Facts verified; commands run; links checked.
- [ ] Followed successfully by someone other than the author.
- [ ] Reviewed for style and accuracy.
- [ ] No sensitive data.
- [ ] Owner/date recorded if operational.
- [ ] Related docs updated or removed.
