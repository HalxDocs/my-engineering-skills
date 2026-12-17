# Contributing to Halx Engineering Skills

Thanks for helping build a library engineers can trust.

## Before You Start

- Read [docs/SKILL_AUTHORING_GUIDE.md](docs/SKILL_AUTHORING_GUIDE.md).
- Search existing skills (`docs/SKILL_CATALOG.md`) to avoid duplication.
- For large additions (a new domain, a playbook system, tooling changes), open an issue describing scope first.
- For security issues, do **not** open a public issue; follow [SECURITY.md](SECURITY.md).

## What Makes a Contribution Acceptable

A skill is accepted when it is:

1. **Technically correct** - claims are accurate for current versions of the language, framework, or system.
2. **Operational** - it tells an agent what to do, in what order, with what inputs, and how to verify the result.
3. **Specific** - it names commands, APIs, failure modes, and trade-offs instead of generic advice.
4. **Honest** - no invented benchmarks, citations, adoption claims, or guarantees.
5. **Portable** - core frontmatter works in any Agent Skills environment; agent-specific metadata is optional.
6. **Self-contained** - supporting material lives next to the skill and is referenced by relative paths.
7. **Validated** - it passes the repository checks.

## Authoring Workflow

1. Create the skill directory under the right domain, e.g. `skills/programming-languages/go/go-concurrency/`.
2. Add `SKILL.md` with frontmatter:

   ```yaml
   ---
   name: go-concurrency
   description: Design, review, and debug concurrent Go with bounded resources.
   license: MIT
   metadata:
     halx:
       category: programming-languages
       subcategory: go
       version: 0.1.0
       maturity: level-2
       language: go
       tags: [go, concurrency, goroutines, channels, context]
   ---
   ```

3. Write the body using the structure in the authoring guide. Required sections are enforced by the validator.
4. Add supporting files only when they add distinct value (`references/`, `examples/`, `checklists/`).
5. Validate:

   ```bash
   python3 scripts/validate.py all
   python3 scripts/build_registry.py --check
   python3 scripts/generate_catalog.py --check
   python3 -m unittest discover -s tests -t .
   ```

6. If you changed skill files, regenerate:

   ```bash
   python3 scripts/build_registry.py
   python3 scripts/generate_catalog.py
   ```

## Content Rules

- **Do not fabricate.** If you cannot verify a claim, remove it or mark it as unverified with a reason. Never invent a citation.
- Prefer primary sources: language documentation, RFCs, OWASP, NIST, CNCF/Kubernetes docs, vendor documentation.
- Label mandatory requirements, recommendations, and context-dependent choices distinctly.
- Never present an insecure example as a production recommendation. If a vulnerability must be shown, label it clearly and show the remediation.
- Do not copy long passages from documentation. Explain in your own words and cite.
- Keep `SKILL.md` focused on execution. Move deep reference material to adjacent files.

## Commit and Pull Request Standards

Use conventional commit messages:

```text
feat: add Go concurrency engineering skill
fix: correct PostgreSQL isolation level guidance
docs: document Hermes installation
test: validate TypeScript example fixtures
security: restrict workflow permissions
chore: update skill metadata schema
```

- One coherent change per commit.
- Do not force-push shared branches. Do not rewrite others' history.
- Never commit secrets, tokens, local machine configuration, or generated files that are meant to be checked by CI.

Pull requests should state: what changed, why, how it was verified, and what remains out of scope.

## Review

Maintainers review for technical accuracy, clarity, safety, and fit with the library. Reviews are not style-only; a well-formatted but inaccurate skill will be rejected.

## License

By contributing you agree that your contribution is licensed under the repository's [MIT License](LICENSE).
