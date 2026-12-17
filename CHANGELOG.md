# Changelog

All notable changes to this project are documented here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project aims to follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

## [0.2.0] - 2026-12-17

First public milestone: the skill library, its tooling, and the adoption layer.

### Added

- **117 validated skills** across engineering foundations, Go, TypeScript, JavaScript, Python, Rust, Java, SQL, distributed systems, backend, API engineering, databases (PostgreSQL, MySQL, SQLite, Redis, MongoDB, DynamoDB), cloud infrastructure (Kubernetes, GitOps, containers, AWS, Terraform), DevOps/SRE, observability, security engineering, AI/ML engineering, agent engineering, mobile (offline-first, Flutter/Dart), data engineering, technical writing, engineering research, and engineering leadership.
- **Operational playbooks**, including production and security incident response, production readiness, architecture review, database migration, disaster recovery, performance investigation, deployment and rollback, on-call onboarding, post-incident review, API security review, cloud infrastructure review, dependency vulnerability response, major version upgrade, data deletion and retention, service launch and decommissioning, technical debt review, engineering onboarding, and third-party integration review.
- **Adoption layer**: 10 document templates, 7 engineering standards, and 4 assessments (engineering maturity, production readiness, team adoption, skill validation).
- **Validation tooling**: a validator covering structure, metadata, content, links, examples, duplicates, quality heuristics and security scanning; generated skill registry and catalogue with drift detection.
- **Installer** for OpenCode, Hermes Agent, and portable Agent Skills directories, with dry-run, selective install, overwrite protection, and manifest-tracked uninstall.
- **Tests**: a standard-library test suite for the tooling and installer.
- **CI**: validation, external link checking, security scanning (including CodeQL), and release workflows with least-privilege permissions and SHA-pinned actions.
- **Documentation**: architecture, skill authoring guide, quality model, security model, versioning, installation, OpenCode and Hermes setup, FAQ, and a validation report.

### Fixed

- Validator path handling when the skills root is outside the repository.
- Installer ownership manifest being emptied by an idempotent re-install.
- Invalid shell placeholders and JSON examples in skill snippets, caught by the validation pipeline.

[Unreleased]: https://github.com/HalxDocs/my-engineering-skills/compare/v0.2.0...main
[0.2.0]: https://github.com/HalxDocs/my-engineering-skills/releases/tag/v0.2.0
