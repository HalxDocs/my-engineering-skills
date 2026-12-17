# Coding Standard

> Default for teams adopting Halx Engineering Skills. Adapt deliberately; record deviations.

## Principles

1. Optimize for the reader: clear names, small units, explicit control flow.
2. Prefer boring, well-understood constructs over clever ones.
3. Make invalid states unrepresentable where the language allows.
4. Errors are values with context, not strings swallowed silently.
5. Leave the codebase more consistent than you found it - match local conventions.
6. Complexity is a cost paid by every future change; justify it.

## Required

- Formatter and linter enforced by tooling in CI (no style debates in review).
- Static analysis clean (type checker, vet-level checks, project linter) or findings triaged in the PR.
- Every exported/public API has a doc comment stating purpose, inputs, outputs, errors.
- No commented-out code, debug prints, or dead code in merged changes.
- No secrets, credentials, or personal data in code or tests.
- Dependencies justified in the PR and audited (see Security Standard).
- Errors handled at the boundary and logged once; no log-and-return duplication.
- Public behaviour changes documented (README/CHANGELOG/API reference).

## Conventions

- Naming: domain language, no abbreviations except established ones (`id`, `ctx`, `cfg`).
- Functions: one job; extract when a reader needs a comment to understand a block.
- Comments explain *why*, not *what*; delete comments that restate code.
- Configuration via the composition root, not globals read deep in libraries.
- Time, randomness, and I/O injected at seams that need to be testable.
- Prefer standard library and platform primitives over new dependencies.

## Language Notes

- **Go:** `gofmt`, `go vet`, `staticcheck`; accept interfaces, return structs; context first parameter; no goroutine without an owner.
- **TypeScript:** `strict: true`; no `any` at boundaries (use `unknown` + validation); runtime validation for external input.
- **Python:** type hints on public APIs; `ruff`/`mypy` per project; explicit exceptions, no bare `except`.
- **Java/Kotlin:** project formatter; nullability explicit (`Optional`/Kotlin types); exceptions documented.

## Review

A reviewer should be able to answer: what does it do, why, how is it tested, what could break? If not, the PR is not ready.

## Exceptions

Temporary deviations require a tracked issue, an owner, and a removal date - not a permanent `//nolint`.
