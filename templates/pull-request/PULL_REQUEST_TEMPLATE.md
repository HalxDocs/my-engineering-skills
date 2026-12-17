## What this changes and why

<!-- Link the issue/design. State the user-visible outcome. -->

## How it was verified

```text
# Commands run and their results (paste real output, or say what was manual)
go test ./... -race
npm test
```

- [ ] Tests added/updated that fail without this change
- [ ] Existing suite passes
- [ ] Docs/changelog/registry regenerated if needed

## Risk and rollback

- Blast radius:
- Reversible? How:
- Migration/deploy notes:

## Security checklist (when applicable)

- [ ] No secrets in code, tests, logs, or fixtures
- [ ] Authorization checked for every affected object operation
- [ ] Untrusted input validated/bounded at the boundary
- [ ] Dependencies reviewed and audited

## Screenshots / links

<!-- UI changes, traces, dashboards -->

## Checklist

- [ ] Scope is one coherent change
- [ ] Conventional commit message(s)
- [ ] No debug leftovers, TODOs, or commented-out code
- [ ] Reviewer context included (what to look at first)
