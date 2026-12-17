---
name: flutter-dart-mobile
description: Build Flutter apps with Dart 3 - feature-first architecture, state choices, validated models, accessibility, widget tests, and performance.
license: MIT
metadata:
  halx:
    category: mobile-engineering
    subcategory: flutter
    version: 0.1.0
    maturity: reviewed
    language: dart
    tags: [flutter, dart, mobile, widgets, state-management, riverpod, bloc, testing, accessibility]
    last_reviewed: "2026-12-17"
    references:
      - https://docs.flutter.dev/
      - https://dart.dev/language
      - https://docs.flutter.dev/testing
---

# Flutter / Dart Mobile

## Mission and Scope

Build Flutter applications with a clean structure, deliberate state management, validated data models, accessible UI, and tests that run in CI - using modern Dart 3 features (null safety, records, patterns, sealed classes).

## When to Use

Use when:

- Building a Flutter app or feature.
- Choosing state management or project structure.
- Widget tests, golden tests, or integration tests.
- Debugging rebuilds or jank.
- Reviewing Flutter code.

When not to use:

- Native iOS/Android specifics (platform channels are covered here briefly).
- Offline sync design - see `offline-first-mobile`.

## Required Inputs

- Flutter/Dart SDK version (pinned) and target platforms.
- State management preference or existing codebase convention.
- Design system / Material 3 configuration.
- Backend API and auth model.
- Store submission constraints (signing, flavors).

## Workflow

### 1. Project setup

```bash
flutter create --org com.example --platforms=android,ios app
flutter pub get
flutter analyze
flutter test
```

Pin the SDK in `pubspec.yaml` (`environment: sdk: ^3.x`), commit `pubspec.lock` for apps, enable `flutter_lints` (or stricter `very_good_analysis`), and run `dart format`. Never rely on the latest SDK by accident - CI uses the same version.

### 2. Structure by feature

```text
lib/
├── features/orders/
│   ├── data/        # repository impl, DTOs, local store
│   ├── domain/      # entities, repository interfaces, use cases
│   └── presentation/# widgets, controllers/providers
├── shared/          # design system, utilities
└── app/             # router, theme, dependency wiring
```

Widgets stay small and UI-only; business logic lives in domain/controllers.

### 3. Use Dart 3 properly

- Sound null safety: `String?` only where absence is real; avoid `!`.
- Sealed classes + pattern matching for state machines (verified conceptually - no Dart toolchain in this repo's validation):

```dart
sealed class OrderState {
  const OrderState();
}
class Pending extends OrderState { const Pending(); }
class Paid extends OrderState {
  final String paymentId;
  const Paid(this.paymentId);
}

String describe(OrderState state) => switch (state) {
  Pending() => 'awaiting payment',
  Paid(:final paymentId) => 'paid via $paymentId',
};
```

- `record` for tuples with meaning, `extension` for helpers, `Future`/`Stream` with `async*`.
- No `dynamic` at boundaries - parse JSON into typed models with validation (`fromJson` that checks types, or `json_serializable` + explicit validation).
- `Result`-style sealed types or exceptions - pick a convention per layer.

### 4. Choose state management deliberately

| State | Tool |
| --- | --- |
| Ephemeral widget state | `setState`, `ValueNotifier` |
| Shared app state | Riverpod, Bloc, or Provider (pick one per project) |
| Server data | Repository + AsyncValue/ApiClient cache, or a data layer |
| Forms | `Form` + validators or a form package |
| Navigation | `go_router` (deep links, typed routes) |

Rules: one approach per codebase; keep state as low as possible; no business logic in widgets; dispose controllers; selectors to limit rebuilds.

### 5. Data and persistence

- Repository interfaces in domain, implementations in data.
- Local: `drift`/`sqflite` (SQL), `hive`/`shared_preferences` (simple), `flutter_secure_storage` for tokens.
- Offline behaviour follows `offline-first-mobile`.
- API client with timeouts, retries for idempotent calls, and error mapping to domain types.

### 6. UI quality

- Material 3 theming with `ColorScheme.fromSeed`; consistent spacing/typography tokens.
- Responsive: `LayoutBuilder`, `MediaQuery.sizeOf`, breakpoints; safe areas.
- Accessibility: `Semantics` labels for icon buttons, contrast, text scaling (test with large font), focus order, tappable targets >= 48dp.
- Loading/error/empty states for every async screen.
- Images cached and sized; avoid huge assets.

### 7. Performance

- `const` constructors, `ListView.builder` for long lists, keys for reorderable lists.
- Measure rebuilds with DevTools (widget rebuild stats) before adding selectors/`RepaintBoundary`.
- Profile mode on a real device (`flutter run --profile`), check jank and startup time.
- Defer heavy work off the UI isolate (`compute`, isolates).
- Trim assets, use deferred loading, tree-shake icons.

### 8. Platform integration

- Permissions requested at the right time with rationale; handle denial gracefully.
- Platform channels / plugins reviewed for maintenance and permissions.
- Flavors + `--dart-define` for environment config (but remember: values compiled into the app are public).
- Signing keys in CI secret storage, not the repo.

### 9. Testing

- Unit: domain logic, parsing, controllers (`dart test` / `flutter test`).
- Widget: `pumpWidget` + `find.bySemanticsLabel`/`byKey`, assert behaviour and semantics.
- Golden: useful for design-system components, reviewed deliberately.
- Integration: `integration_test` for critical journeys on a device/emulator.
- Fake repositories; `mocktail` for boundaries.
- Error/empty states tested.

### 10. CI

`flutter analyze`, `dart format --set-exit-if-changed`, `flutter test`, and a debug build per platform. Release builds need signing infrastructure - document what CI cannot do.

## Decision Guide

| Question | Rule |
| --- | --- |
| Riverpod, Bloc, or setState? | setState for local; Riverpod for dependency injection + reactive state; Bloc for explicit event/state workflows. One per project. |
| json_serializable or manual? | Generated for many models; manual for small ones - always validate types at boundaries. |
| SQL or key-value local? | SQL (drift/sqflite) for queries/relations; key-value for settings.
| Navigator 1 or go_router? | go_router for deep links and declarative routing.
| Golden tests? | Design-system widgets only, reviewed.
| Isolate? | CPU-heavy parsing/crypto to keep the UI thread responsive.

## Verification

- `flutter analyze` clean; format check passes.
- Tests: unit + widget for states (success/error/empty) + one integration journey.
- App builds for each target platform in CI.
- Text scaling, contrast, and screen-reader semantics checked on a device.
- Rebuild counts profiled for the main screens.
- No secrets in `--dart-define` or assets.
- Tokens in secure storage, verified.

## Common Mistakes

- Business logic in widgets.
- `setState` for app-wide state, or three state solutions in one app.
- `dynamic` JSON models without validation.
- `!` on nullable values.
- Async gaps without `mounted` checks.
- Heavy JSON/decryption on the UI isolate.
- Missing loading/error states.
- Unbounded `ListView` with shrinkWrap.
- Images without cacheWidth.
- Ignoring text scaling and contrast.
- Secrets in dart-define (they are extractable from the binary).
- Unpinned SDK/plugins; abandoned plugins.
- No widget tests.

## Security Considerations

Client apps are untrusted: never embed API secrets, admin keys, or private logic you rely on enforcing (authorize on the backend). Use secure storage for tokens, TLS with valid certificates, and validate deep links/browser intents (they can carry attacker data). Treat plugin dependencies as supply chain; pin and audit them. Screen overlays and clipboard can leak sensitive data - flag secure screens. Obfuscation is not secrecy. Permissions should be minimal and requested with context. Logs must not contain PII/tokens.

## Deliverables

- Feature-first project structure.
- Domain models with validated parsing.
- Chosen state management with documented rules.
- Repository abstractions and persistence.
- Accessible, responsive UI with async states.
- Test suite (unit, widget, integration).
- CI configuration.
- Platform/signing notes.

## Completion Criteria

- [ ] SDK and lints pinned; format and analyze clean.
- [ ] Feature structure with UI-only widgets.
- [ ] Sealed states and validated models.
- [ ] One documented state approach.
- [ ] Async screens handle loading/error/empty.
- [ ] Accessible (semantics, scaling, contrast, targets).
- [ ] Performance measured in profile mode.
- [ ] Unit + widget + integration tests pass in CI.
- [ ] No secrets in the app; tokens secured.
- [ ] Offline behaviour coordinated with `offline-first-mobile` where needed.
