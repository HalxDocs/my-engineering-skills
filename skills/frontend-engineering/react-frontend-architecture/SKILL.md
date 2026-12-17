---
name: react-frontend-architecture
description: Architect React apps - component boundaries, state taxonomy, data fetching, effects, rendering performance, accessibility, and security.
license: MIT
metadata:
  halx:
    category: frontend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [frontend, react, typescript, state-management, accessibility, performance, xss]
    last_reviewed: "2026-12-16"
    references:
      - https://react.dev/learn
      - https://react.dev/reference/rules
      - https://www.w3.org/WAI/ARIA/apg/
---

# React Frontend Architecture

## Mission and Scope

Structure React applications so they are easy to change, correct under async and error states, fast where it matters, accessible, and secure: component boundaries, state placement, data fetching, effect discipline, rendering performance, testing.

## When to Use

Use when:

- Starting or restructuring a React app.
- Reviewing components, hooks, or state management.
- A page is slow, buggy with stale data, or inaccessible.
- Choosing state or data-fetching libraries.

When not to use:

- Server-side rendering/infrastructure questions (still relevant, but pair with platform skills).
- Non-React frameworks - the principles on state and effects transfer, the APIs do not.

## Required Inputs

- Rendering model: SPA, SSR, SSG, RSC/server components.
- Router and data-fetching approach.
- State sources (server data, form, URL, UI, global).
- Target browsers, performance budget, accessibility requirements.
- Design system.

## Workflow

### 1. Organise by feature, not by type

```text
src/
├── features/orders/        # components, hooks, api, types, tests together
├── features/billing/
├── components/ui/          # generic design-system primitives
├── lib/                    # framework-agnostic helpers
└── app/                    # routes, providers, layout
```

A feature folder that can be deleted without breaking others is a good boundary.

### 2. Design components by responsibility

- Presentational: props in, UI out, no data access.
- Container/route: fetching, routing, error boundaries.
- Hooks: reusable stateful logic (`useOrders`), testable separately.
- Composition over configuration: `children` and slots beat twenty boolean props.
- Keep components small enough that their name describes them.

### 3. Place state correctly (the most common architectural error)

| State | Where | Tool |
| --- | --- | --- |
| Server data | Cache layer | TanStack Query, SWR, RSC loader |
| URL state (filters, tabs, pagination) | URL | Router search params |
| Form state | Form | Local state or react-hook-form + schema |
| Local UI state | Nearest component | `useState`/`useReducer` |
| Shared app state (theme, session, sidebar) | Context/store | Context, Zustand/Redux |
| Derived values | Computed during render | Plain expression |

Rules: **do not copy server data into global state**; let the cache own it. Do not put everything in Context (every consumer re-renders). Lift state only as high as needed.

### 4. Fetch data with a real model

```text
- loading / error / empty / success are all designed states
- abort on unmount or param change (AbortController)
- avoid race conditions (latest request wins, or key the cache)
- retries with backoff for transient failures
- mutations: optimistic update + rollback on error, or refetch
- cache invalidation after mutation is explicit
```

Prefer a data library over hand-rolled `useEffect` fetching. In server-component frameworks, fetch on the server where possible.

### 5. Effects are for synchronization, not logic

`useEffect` is for connecting to external systems (DOM APIs, subscriptions, timers). It is not for:

- Deriving state from props/state - compute during render.
- Fetching on every render without keys/abort - use a data library or event-driven loader.
- Handling user events - use handlers.

Every effect needs a cleanup if it subscribes, opens, or schedules. Dependency arrays must be honest (`exhaustive-deps`), not silenced.

### 6. Performance only after measuring

- React DevTools Profiler first: which component re-renders, why, how long.
- Fix by structure (move state down, split components, children as props) before `memo`.
- `useMemo`/`useCallback` only for measured expensive computations or referential stability required by a memoized child/library.
- Stable keys from data ids - never array index for reorderable lists.
- Virtualize long lists; code-split routes; lazy-load heavy widgets; measure with Lighthouse/Web Vitals.
- Avoid waterfalls: parallelize independent requests, prefetch on navigation.

### 7. Accessibility is part of correctness

- Semantic HTML first (`button`, `label`, `nav`, headings), ARIA only when needed.
- Every input has a label; errors are associated (`aria-describedby`) and announced.
- Keyboard: focus visible, logical order, no traps, dialogs manage focus.
- Color is not the only signal; contrast meets WCAG AA.
- Test with keyboard and a screen reader spot-check; automated axe checks catch a subset.

### 8. Security

- Never `dangerouslySetInnerHTML` with untrusted content; sanitize with a maintained library if rich text is essential.
- No secrets in the bundle (everything shipped is public); auth tokens in HttpOnly cookies where possible.
- Treat URLs, query params, and API data as untrusted - validate on the server too.
- Set a CSP; avoid inline scripts; keep dependencies audited.
- Authorization is enforced on the backend - hidden UI is not access control.
- Log nothing sensitive; beware error reporting capturing form data.

### 9. Testing

```text
- Behaviour tests with React Testing Library (query by role/label, not implementation)
- Network mocked with MSW at the boundary
- Error/loading/empty states tested
- Accessibility assertions (jest-axe) + keyboard test
- E2E (Playwright) for critical journeys only
- Visual regression for design systems (carefully, reviewed)
- Performance budget check in CI
```

## Decision Guide

| Question | Rule |
| --- | --- |
| Local or global state? | Local by default; global only for genuinely cross-tree state. |
| Context or store? | Context for stable low-frequency values; store for frequently changing slices with selectors. |
| useEffect or event handler? | Handler for events; effect only to synchronize with external systems. |
| Memoize? | Only with a profile showing the cost. |
| Client or server fetch? | Server (RSC/SSR) when data is not user-interactive; client when it changes with interaction. |
| Component library? | Design system for consistency - but understand the markup it emits for a11y. |
| Form library? | When validation/arrays/dynamic fields justify it; otherwise plain state. |

## Verification

- Behaviour tests pass for success/loading/error/empty states.
- No act warnings or unhandled promise rejections in tests.
- Abort on unmount verified (no state update after unmount, race test).
- Profiler shows no unnecessary re-renders on key interactions; Web Vitals within budget.
- axe clean on key pages; keyboard navigation works.
- No untrusted `innerHTML`; no secrets in the bundle (scan).
- Bundle size within budget.

## Common Mistakes

- Derived state in `useEffect` (`setFullName(first + last)`).
- Copying fetched data into `useState`/global store.
- Missing cleanup/abort - stale responses overwrite fresh ones.
- Index keys for reorderable lists.
- Context for everything, causing global re-renders.
- Premature `memo`/`useMemo` everywhere.
- Prop drilling panic when composition (`children`) would do.
- `useEffect` dependency suppression.
- Controlled/uncontrolled input mixing.
- Giant components with ten responsibilities.
- Fetching in a waterfall of components.
- Ignoring loading/error/empty states.
- `dangerouslySetInnerHTML` with user data.
- Storing tokens in `localStorage` without accepting the XSS risk.
- Testing implementation details (class names, internal state).

## Security Considerations

Client-side code and data are public: never ship secrets, private endpoints, or other users' data. XSS is the dominant client risk - avoid raw HTML, sanitize, use a CSP. Authentication state must be verified by the server on every request; UI hiding is not authorization. Protect against open redirects and unsafe URL handling. Third-party scripts are code execution - minimize, pin, and consider SRI. Error reporting and analytics must not capture PII/tokens.

## Deliverables

- Feature-based structure with clear boundaries.
- State placement documented per feature.
- Data-fetching layer with loading/error/empty handling.
- Effect discipline and cleanup.
- Performance measurements and budgets.
- Accessibility checks.
- Test suite across states and critical journeys.

## Completion Criteria

- [ ] State placed by type, server data owned by a cache.
- [ ] Async states designed and aborted correctly.
- [ ] Effects only for synchronization with cleanup.
- [ ] Performance measured before optimization; budgets met.
- [ ] Accessible by keyboard and semantics; axe clean.
- [ ] No XSS vectors from untrusted content; no secrets in bundle.
- [ ] Tests cover states and critical journeys.
- [ ] `tsc --noEmit` and lint clean.
