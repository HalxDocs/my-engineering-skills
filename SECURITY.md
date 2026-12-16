# Security Policy

## Supported Versions

The project is pre-1.0. Security fixes are applied to the latest release and `main`.

| Version | Supported |
| --- | --- |
| 0.x (latest) | Yes |
| Older 0.x releases | Best effort |

## Reporting a Vulnerability

Please **do not** open a public issue for a suspected vulnerability.

Use GitHub's private vulnerability reporting on this repository (Security tab → "Report a vulnerability"). If that is unavailable, contact the maintainers privately through GitHub.

Include:

- What is affected (skill name, script, workflow, or installer).
- Steps to reproduce or a minimal proof of concept.
- Impact assessment (what an attacker could do).
- Any suggested fix.

## What to Expect

- Acknowledgement of the report as soon as practical.
- An assessment of validity and severity.
- A fix, mitigation, or documented decision, coordinated with you on disclosure timing.
- Credit in the release notes if you want it.

No bug bounty is offered, and no response SLA is guaranteed beyond good-faith effort.

## Security Scope

In scope:

- `scripts/` (validator, generators, installer) including path handling, overwrite protection, and uninstall safety.
- `.github/workflows/` permissions and supply-chain usage.
- Skills that recommend insecure configurations, teach unsafe operations without warnings, or create prompt-injection risk for agents.
- Secrets accidentally committed to the repository.

Out of scope:

- Vulnerabilities in third-party tools that skills merely mention (report them upstream).
- Risks inherent in an agent having tool access (see `docs/SECURITY_MODEL.md` for boundaries and guidance).

## Treating Skills as Code

Skills are instructions an AI agent may follow with real tool access. Review third-party skills before installing them, prefer pinned versions, and run agents with least-privilege tools. The installer in this repository records what it installs so it can be audited and removed.
