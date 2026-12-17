# Team Adoption Guide

> How a team or company adopts Halx Engineering Skills without boiling the ocean. Self-guided; no certification implied.

## Stages

| Stage | Goal | Exit criteria |
| --- | --- | --- |
| 1. Explore | Understand the library | One engineer browses the catalogue, runs the validator, reads 3 skills |
| 2. Pilot | Prove value on real work | One team uses 2-3 skills for 4-6 weeks; measured outcome |
| 3. Adopt | Make it routine | Skills installed in the agent path; referenced in onboarding and review checklists |
| 4. Standardize | Reasonable org-wide defaults | Curated subset mandated; local standards integrated; exceptions documented |
| 5. Sustain | Keep it truthful and current | Quarterly review, contribution path, version pinning, owner |

Do not skip from Explore to Standardize.

## Recommended First Skills

Start with the ones that pay off immediately and are low-risk:

1. `engineering-workflow` - the operating loop for every task.
2. `code-review` - improves every change.
3. `debugging-mastery` - hardest problems, fastest payoff.
4. `testing-strategy` - prevents regression debt.
5. Then a language-specific skill for your main language (e.g. `go-concurrency`).

Reserve security, incident, and readiness playbooks for when the team has the corresponding process or is building it.

## 30/60/90 Plan

```text
Days 0-30: install for the team's agent(s), pick 3 skills, run a lunch-and-learn,
           and record a baseline (what is slow/risky today?).
Days 31-60: apply to real tasks, collect examples of useful vs useless guidance,
            customize (fork or overlay) where your context differs.
Days 61-90: decide - adopt subset officially, integrate into onboarding/review,
            assign an owner, pin a version, schedule quarterly review.
```

## Roles

- **Champion**: one engineer who installs, trains, and collects feedback.
- **Owner**: accountable for the adopted subset and its version.
- **Reviewers**: senior engineers who judge skill content in reviews.
- **Security liaison**: reviews security-boundary skills before adoption.

## Customization

- Prefer a pinned upstream version plus a local overlay (your own skills or edited copies in a separate directory) over forking everything.
- Record local deviations (standards, commands, environment paths) in your own `ADOPTION.md`.
- Never edit installed copies in place - updates will overwrite them; keep changes in a tracked fork.

## Measuring Adoption (not vanity)

Useful: number of teams with skills installed and configured, PRs whose review cites a skill, onboarding time, repeat questions reduced, incident response time, defects caught in review.

Not useful: stars, downloads, number of skills installed.

## Failure Modes

- Mandating 50 skills at once - people ignore all of them.
- No training: skills are installed but never loaded.
- No owner: the installed version drifts for years.
- Treating skills as policy without human judgment - they are guidance, and the engineer is accountable.
- Ignoring agent differences: validate in your actual agent (`skill-validation`).
- Not integrating with existing process, so the skill dies as a separate ritual.

## Sustainability

Pin a version, subscribe to releases, review quarterly, contribute fixes upstream, and retire skills that no longer match your practice. An adopted library that is not maintained becomes misleading documentation.
