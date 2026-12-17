---
name: design-systems
description: Build a shared UI system - semantic tokens, component APIs, docs, accessibility, versioning, adoption, and governance.
license: MIT
metadata:
  halx:
    category: frontend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [frontend, design-system, design-tokens, components, accessibility, versioning, governance]
    last_reviewed: "2026-12-17"
    references:
      - https://www.designsystemscollective.com/
      - https://atomicdesign.bradfrost.com/
      - https://www.w3.org/WAI/ARIA/apg/
---

# Design Systems

## Mission and Scope

Create one source of truth for UI: semantic design tokens, accessible components with clear APIs, usable documentation, predictable versioning, and a governance model that keeps it adopted instead of abandoned.

A design system is a product for internal consumers, not a component folder.

## When to Use

Use when:

- Multiple teams/products need consistent UI.
- Duplicated components with divergent behaviour.
- Rebranding, theming, or multi-platform (web/iOS/Android) consistency.
- An accessibility audit finds systemic component failures.
- Onboarding new frontend engineers.

When not to use:

- A single small app with a handful of screens - local components are fine.
- The team has no capacity to maintain it (a half-maintained system is worse than none).
- You only need a color palette - start with tokens.

## Required Inputs

- Consumers and their needs (product teams, mobile, marketing).
- Brand and visual language.
- Platforms and tech stack.
- Accessibility requirements.
- Contribution and governance appetite.

## Workflow

### 1. Audit before building

Inventory existing components and their variants, find duplicates and inconsistencies, count usage. Build what is actually shared and painful - not a 200-component catalogue.

### 2. Define tokens with semantic layers

```text
primitive:  blue-500 #3b82f6
semantic:   color-action-bg, color-text-on-action, color-danger-fg
component:  button-primary-bg (references semantic)
```

Never hardcode hex in components; semantic names survive rebrands and dark mode. Support light/dark/high-contrast by swapping semantic values. Keep tokens in one format (e.g. JSON) and generate platform outputs.

### 3. Component API design

```ts
// Composition over configuration
<Dialog>
  <Dialog.Title>Archive order?</Dialog.Title>
  <Dialog.Actions>
    <Button variant="danger">Archive</Button>
  </Dialog.Actions>
</Dialog>
```

Rules: small, composable APIs; variants for visual choices (`primary|secondary|danger`, `sm|md|lg`); escape hatches deliberate (className/ref) but not the default; controlled and uncontrolled modes where relevant; forward refs/attributes; no business logic; accessible by default (correct semantics, focus management, keyboard).

### 4. Document with live examples

Every component doc: purpose, when to use / not, live examples for each variant, do/don't pairs, accessibility notes (keyboard, screen reader), props table, and code. Documentation is part of the component's definition of done.

### 5. Test at three levels

- Unit/behaviour (React Testing Library).
- Accessibility (axe per component, keyboard tests).
- Visual regression (screenshots reviewed on change) - carefully, to avoid rubber-stamping.
- Integration in a real app.

### 6. Version and release

SemVer: major = breaking API/visual change (or token rename), minor = new component/variant, patch = fix. Changelog with migration notes and codemods for majors. Support the last major for a deprecation window.

### 7. Adopt

- Publish a package in the registry used by teams.
- Migration guide and codemods.
- Office hours, Slack channel, and a visible roadmap.
- Track adoption (percentage of products using the package, deprecated component usage).
- Make the right thing the easy thing: starter templates use the system.

### 8. Govern

- Contribution model: RFC for new components, owner approval, quality bar.
- One owner (team or person) with decision authority.
- Deprecation policy.
- Review: quarterly, based on adoption and gaps.

## Decision Guide

| Question | Rule |
| --- | --- |
| Build or buy? | Buy for table/virtualized/complex widgets if maintainable; build for brand-critical primitives. |
| One component or product-specific? | Shared only if used by 2+ products or core brand identity; otherwise app-local. |
| Tokens or components first? | Tokens: they are useful immediately and unlock themes. |
| CSS framework or own CSS? | Whichever the team can maintain; tokens make it swappable. |
| Breaking change? | Major version + codemod + deprecation window. |
| Storybook or docs site? | Whichever stays up to date; examples must be executable. |

## Verification

- Accessibility tests pass for every component (axe + keyboard).
- Visual regression diffs reviewed.
- Token usage enforced (lint rule: no raw hex in app code).
- Package versioned and consumable from a clean install.
- Docs examples run.
- Adoption measured across products.
- Deprecated components tracked.

## Common Mistakes

- Building 100 components before anyone uses them.
- Tokens without semantics (`blue-500` everywhere).
- Inconsistent APIs across components.
- Docs with screenshots instead of live examples.
- Accessibility retrofitted.
- No governance - everyone forks.
- Breaking changes in patches.
- No migration support.
- Visual regression tests accepted blindly.
- Design system disconnected from product roadmaps.
- Over-engineering the tooling instead of shipping components.

## Security Considerations

The design system package is a supply-chain dependency for every product: sign releases, pin versions, audit dependencies, and protect publish credentials. Components that render untrusted content (rich text, links, media) must encode/sanitize by default and never introduce XSS. Avoid shipping analytics or third-party scripts inside the system. Design tokens can carry brand secrets? (No - they are public.) Documentation sites and preview deployments must not expose internal data.

## Deliverables

- Token source with semantic layers and platform outputs.
- Component library with accessible APIs and tests.
- Documentation with live examples.
- Versioning, changelog, migration guides.
- Governance and contribution process.
- Adoption metrics.

## Completion Criteria

- [ ] Scope driven by an audit, not ambition.
- [ ] Semantic tokens with light/dark support.
- [ ] Components accessible by default with tests.
- [ ] Clean, documented APIs.
- [ ] Live examples and do/don't guidance.
- [ ] SemVer releases with migration notes.
- [ ] Adoption tracked and supported.
- [ ] Owner and contribution model defined.
- [ ] Supply chain protected.
