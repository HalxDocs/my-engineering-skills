---
name: web-accessibility
description: Build accessible web UIs - semantic HTML, keyboard and focus, forms and errors, contrast, ARIA discipline, and testing.
license: MIT
metadata:
  halx:
    category: frontend-engineering
    version: 0.1.0
    maturity: reviewed
    tags: [frontend, accessibility, a11y, wcag, aria, keyboard, screen-reader]
    last_reviewed: "2026-12-17"
    references:
      - https://www.w3.org/WAI/WCAG22/quickref/
      - https://www.w3.org/WAI/ARIA/apg/
      - https://developer.mozilla.org/en-US/docs/Learn_web_development/Core/Accessibility
---

# Web Accessibility

## Mission and Scope

Make web interfaces usable by people with disabilities - keyboard-only users, screen reader users, low-vision, motor, cognitive, and vestibular users - by building on semantic HTML and testing with real assistive technology, not just linters.

WCAG 2.2 AA is the baseline for most products; some sectors require more.

## When to Use

Use when:

- Building or reviewing any UI component or page.
- Adding forms, modals, menus, tabs, tables, or dynamic content.
- Choosing colors, typography, or interaction patterns.
- An accessibility audit or customer requirement arrives.

When not to use:

- Pure backend/API work.
- Documents that are not rendered to users.

## Required Inputs

- Target standard (WCAG 2.2 AA default) and any legal requirement.
- Supported browsers and assistive technologies (NVDA+Firefox/Chrome, JAWS, VoiceOver+Safari, TalkBack).
- Design system and existing patterns.
- Automated test setup (axe, Playwright).

## Workflow

### 1. Semantic HTML first

Use the element with the built-in behaviour: `button` for actions, `a` for navigation, `label` for inputs, `nav/main/h1-h6/ul/table`. Native elements come with keyboard handling, focus, and roles for free.

The first rule of ARIA: do not use ARIA if a native element exists. Bad ARIA is worse than none.

### 2. Keyboard operability

- Everything interactive reachable by Tab in a logical order.
- Visible focus indicator (never `outline: none` without a replacement).
- Tab moves through controls, arrow keys within composite widgets (tabs, menus, radio groups) per the ARIA Authoring Practices Guide.
- No keyboard traps; Escape closes overlays.
- Skip link to main content.
- Custom widgets (`div` with onClick) are a bug - use a button, or implement role + tabindex + key handling + ARIA exactly.

### 3. Focus management

- Modal dialog: focus moves in, is trapped, and returns to the trigger on close.
- After navigation or dynamic update, focus goes somewhere meaningful.
- Route changes announce the page (title change + focus).
- Do not steal focus unexpectedly.

### 4. Forms

- Every input has a visible (or programmatically associated) label - placeholders are not labels.
- Errors: text message (not color alone), associated via `aria-describedby`, announced via `aria-live` or focus movement, and specific.
- Required fields marked in both text and semantics.
- Group related controls with `fieldset`/`legend`.
- Autocomplete attributes help everyone.

### 5. Visual design

- Contrast: 4.5:1 normal text, 3:1 large text and UI components.
- Do not convey information by color alone (error red + icon + text).
- Support 200% zoom and reflow at 320 px width; no horizontal scroll for text.
- Minimum target size (24x24 CSS px, WCAG 2.2) with adequate spacing.
- Respect `prefers-reduced-motion`; no autoplay without pause.
- Readable line length and spacing.

### 6. Media and images

- Meaningful images: `alt` describing purpose; decorative: `alt=""`.
- Video captions, transcripts; audio transcripts.
- Complex images (charts): text alternative with the data.

### 7. Dynamic content

- Live regions (`aria-live="polite"` for status, `assertive` sparingly) for asynchronous updates - but do not announce everything.
- Loading states announced; errors announced.
- Virtualized lists and infinite scroll have keyboard and screen-reader alternatives.

### 8. Testing (layered)

```bash
npx axe --exit https://localhost:3000       # automated: catches ~30-40%
npx playwright test --grep a11y            # axe in CI on key pages
```

Manual, required:

- Keyboard-only walkthrough of each flow (Tab/Shift+Tab/Enter/Space/Escape/arrows).
- Zoom 200% and 400%, narrow viewport.
- Screen reader spot check (VoiceOver/NVDA) for the main journey.
- Reduced motion and high contrast modes.
- Forms with errors.

Automated tools do not replace a human test - they only catch what is mechanical.

### 9. Review checklist per component

| Component | Must have |
| --- | --- |
| Button | Native `button`, accessible name, keyboard, visible focus |
| Link | `a href`, meaningful text (no "click here") |
| Input | Label, error association, correct `type`/`autocomplete` |
| Modal | `role="dialog"`, `aria-modal`, labelled, focus trap/return, Escape |
| Tabs | `tablist/tab/tabpanel`, roving tabindex, arrow keys |
| Menu | `menu/menuitem`, keyboard, escape, focus management |
| Table | `th` with scope, caption, sortable announced |
| Icon button | `aria-label` or visually hidden text |
| Toast | `aria-live`, dismissible, not auto-hiding before reading |
| Image | Correct alt (or empty for decorative) |

## Decision Guide

| Question | Rule |
| --- | --- |
| Native or ARIA widget? | Native. ARIA only when no element exists, following APG exactly. |
| Placeholder as label? | Never. |
| Hide outline? | Only with an equally visible focus style. |
| `aria-label` or visible text? | Visible text preferred; aria-label for icon-only. |
| How to hide content? | `display:none` (removed from a11y tree) vs visually-hidden class (kept for screen readers) - choose deliberately. |
| Overlay or modal? | Modal with focus management; overlay widgets are usually inaccessible. |
| Accessibility overlay vendor? | No - they do not fix underlying markup and can harm AT users. |

## Verification

- axe (or equivalent) reports zero serious/critical on key pages in CI.
- Keyboard-only journey works for every core flow.
- Focus visible and managed across modals/route changes.
- Form errors are announced and specific.
- Contrast checked with a tool (4.5:1 text).
- Zoom/reflow at 200%/320 px.
- Screen reader spot check recorded.
- No color-only information.
- Reduced motion respected.

## Common Mistakes

- `div`/`span` with `onClick` as buttons.
- Placeholder used as label.
- Focus outline removed.
- Color-only errors.
- `aria-hidden` on focusable content.
- Wrong roles / redundant ARIA on native elements.
- Modals without focus trap or return.
- Auto-playing carousels/videos.
- Tiny touch targets.
- Alt text "image.png" or missing for meaningful images.
- Testing only with automated tools.
- Accessibility checked at the end, not per component.
- Caps lock ALL CAPS text and low contrast together.

## Security Considerations

Accessibility tooling and overlays are third-party scripts with DOM access - vet them; the same XSS/supply-chain rules apply. Helper text and `aria-label` may expose data that is visually hidden - do not hide sensitive values in the accessibility tree while thinking they are concealed. Screen-reader-only content is still content. Testing tools should run in CI without production credentials.

## Deliverables

- Semantic component implementation.
- Keyboard/focus behaviour for composites.
- Accessible forms and error handling.
- Contrast-audited design tokens.
- Automated axe checks in CI plus a manual test record.
- Accessibility statement / known issues for the product.

## Completion Criteria

- [ ] Native semantics and correct names/roles.
- [ ] Fully keyboard operable with visible focus.
- [ ] Focus managed for modals, menus, and route changes.
- [ ] Labels and errors associated and announced.
- [ ] Contrast and target size meet WCAG 2.2 AA.
- [ ] Zoom/reflow, reduced motion supported.
- [ ] Automated checks in CI and a recorded manual/AT test.
- [ ] Known issues tracked with owners.
